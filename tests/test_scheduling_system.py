import pytest
import datetime
import concurrent.futures
from fastapi.testclient import TestClient
from app.main import app
from app.db.database import SessionLocal
from app.db.models import WorkerModel, SiteVisitBookingModel, WorkerTimeOffModel, AdminUserModel
from app.scheduling.validation import validate_appointment_date_and_time
from app.scheduling.availability import is_worker_available, get_available_workers, get_available_slots_for_date
from app.scheduling.assignment import assign_worker
from app.scheduling.scheduler import SchedulingService
from app.api.auth import create_access_token

client = TestClient(app)

FUTURE_DATE = "2026-12-15"
PAST_DATE = "2025-01-01"


# --------------------------------------------------------------------------
# 1. Appointment at 08:00 is rejected
# --------------------------------------------------------------------------
def test_01_appointment_at_0800_rejected():
    is_valid, err, _, _, _ = validate_appointment_date_and_time(FUTURE_DATE, "08:00")
    assert is_valid is False
    assert "before 09:00 AM" in err


# --------------------------------------------------------------------------
# 2. Appointment at 09:00 is accepted when available
# --------------------------------------------------------------------------
def test_02_appointment_at_0900_accepted():
    is_valid, err, norm_date, s_time, e_time = validate_appointment_date_and_time(FUTURE_DATE, "09:00")
    assert is_valid is True
    assert s_time == "09:00"
    assert e_time == "10:00"


# --------------------------------------------------------------------------
# 3. Appointment at 18:00 is accepted when available
# --------------------------------------------------------------------------
def test_03_appointment_at_1800_accepted():
    is_valid, err, norm_date, s_time, e_time = validate_appointment_date_and_time(FUTURE_DATE, "18:00")
    assert is_valid is True
    assert s_time == "18:00"
    assert e_time == "19:00"


# --------------------------------------------------------------------------
# 4. Appointment at 19:00 is rejected
# --------------------------------------------------------------------------
def test_04_appointment_at_1900_rejected():
    is_valid, err, _, _, _ = validate_appointment_date_and_time(FUTURE_DATE, "19:00")
    assert is_valid is False
    assert "beyond 07:00 PM" in err or "at or beyond 07:00 PM" in err


# --------------------------------------------------------------------------
# 5. Appointment at 18:30 is rejected
# --------------------------------------------------------------------------
def test_05_appointment_at_1830_rejected():
    is_valid, err, _, _, _ = validate_appointment_date_and_time(FUTURE_DATE, "18:30")
    assert is_valid is False
    assert "fixed 60-minute hourly slots" in err


# --------------------------------------------------------------------------
# 6. Past appointments are rejected
# --------------------------------------------------------------------------
def test_06_past_appointment_rejected():
    is_valid, err, _, _, _ = validate_appointment_date_and_time(PAST_DATE, "11:00", check_past=True)
    assert is_valid is False
    assert "in the past" in err


# --------------------------------------------------------------------------
# 7. Two customers cannot book the same worker for overlapping appointments
# --------------------------------------------------------------------------
def test_07_no_overlapping_for_same_worker():
    db = SessionLocal()
    try:
        worker = db.query(WorkerModel).filter(WorkerModel.name == "Garry").first()
        assert worker is not None

        # Check worker availability when already booked
        test_date = "2026-12-25"
        # Create a mock booking for Garry
        b = SiteVisitBookingModel(
            booking_id="NS-SV-TEST-OVLP",
            worker_id=worker.id,
            session_id="test-ovlp-session",
            customer_name="Test Client 1",
            phone="9111111111",
            visit_date=test_date,
            visit_time="11:00",
            start_time="11:00",
            end_time="12:00",
            booking_token="NS-TK-TEST-OVLP",
            status="confirmed"
        )
        db.add(b)
        db.commit()

        # Garry must NOT be available for 11:00 - 12:00 on test_date
        avail = is_worker_available(worker.id, test_date, "11:00", "12:00", db)
        assert avail is False

        # Clean up
        db.delete(b)
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 8. Two different workers can receive appointments at the same time
# --------------------------------------------------------------------------
def test_08_two_different_workers_same_time():
    test_date = "2026-12-26"
    res1 = SchedulingService.book_site_visit(
        session_id="sess-worker-1",
        name="Client A",
        email="clientA@test.com",
        phone="9222222221",
        visit_date=test_date,
        visit_time="10:00"
    )
    res2 = SchedulingService.book_site_visit(
        session_id="sess-worker-2",
        name="Client B",
        email="clientB@test.com",
        phone="9222222222",
        visit_date=test_date,
        visit_time="10:00"
    )

    assert res1["success"] is True
    assert res2["success"] is True
    assert res1["worker_id"] != res2["worker_id"]
    assert res1["start_time"] == "10:00"
    assert res2["start_time"] == "10:00"


# --------------------------------------------------------------------------
# 9. Inactive workers are excluded
# --------------------------------------------------------------------------
def test_09_inactive_workers_excluded():
    db = SessionLocal()
    try:
        worker = db.query(WorkerModel).first()
        worker.is_active = False
        db.commit()

        avail = is_worker_available(worker.id, FUTURE_DATE, "11:00", "12:00", db)
        assert avail is False

        # Re-activate
        worker.is_active = True
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 10. Workers on approved leave are excluded
# --------------------------------------------------------------------------
def test_10_approved_leave_excluded():
    db = SessionLocal()
    try:
        worker = db.query(WorkerModel).first()
        leave = WorkerTimeOffModel(
            worker_id=worker.id,
            start_at=datetime.datetime(2026, 12, 28, 9, 0),
            end_at=datetime.datetime(2026, 12, 28, 17, 0),
            status="approved",
            reason="Holiday"
        )
        db.add(leave)
        db.commit()

        avail = is_worker_available(worker.id, "2026-12-28", "11:00", "12:00", db)
        assert avail is False

        # Clean up
        db.delete(leave)
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 11. Cancelled bookings release availability
# --------------------------------------------------------------------------
def test_11_cancelled_booking_releases_availability():
    test_date = "2026-12-29"
    res = SchedulingService.book_site_visit(
        session_id="sess-cancel-test",
        name="Cancel Client",
        email="cancel@test.com",
        phone="9333333331",
        visit_date=test_date,
        visit_time="14:00"
    )
    assert res["success"] is True
    b_id = res["booking_id"]
    w_id = res["worker_id"]

    db = SessionLocal()
    try:
        # Worker is currently not available for this slot
        assert is_worker_available(w_id, test_date, "14:00", "15:00", db) is False

        # Cancel the booking
        cancel_res = SchedulingService.cancel_booking(db, b_id)
        assert cancel_res["success"] is True

        # Now worker availability is released
        assert is_worker_available(w_id, test_date, "14:00", "15:00", db) is True
    finally:
        db.close()


# --------------------------------------------------------------------------
# 12. Completed bookings remain in historical records
# --------------------------------------------------------------------------
def test_12_completed_bookings_remain_in_records():
    db = SessionLocal()
    try:
        # Create a completed booking
        b = SiteVisitBookingModel(
            booking_id="NS-SV-COMPLETED-1",
            worker_id=1,
            session_id="sess-completed-1",
            customer_name="Historical Client",
            phone="9444444441",
            visit_date="2026-08-01",
            visit_time="10:00",
            start_time="10:00",
            end_time="11:00",
            booking_token="NS-TK-COMPL-001",
            status="completed"
        )
        db.add(b)
        db.commit()

        fetched = db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.booking_id == "NS-SV-COMPLETED-1").first()
        assert fetched is not None
        assert fetched.status == "completed"

        # Clean up
        db.delete(b)
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 13. Least-loaded worker selection works correctly
# --------------------------------------------------------------------------
def test_13_least_loaded_worker_selection():
    db = SessionLocal()
    try:
        workers = db.query(WorkerModel).filter(WorkerModel.is_active == True).all()
        assert len(workers) >= 2

        # Give worker 0 one booking on date
        test_date = "2026-12-30"
        b = SiteVisitBookingModel(
            booking_id="NS-SV-LOAD-1",
            worker_id=workers[0].id,
            session_id="sess-load-1",
            customer_name="Loaded Client",
            phone="9555555551",
            visit_date=test_date,
            visit_time="09:00",
            start_time="09:00",
            end_time="10:00",
            booking_token="NS-TK-LOAD-1",
            status="confirmed"
        )
        db.add(b)
        db.commit()

        # When assigning next booking at 10:00, worker 0 has load 1, others have load 0
        candidate = assign_worker(workers, db, test_date)
        assert candidate.id != workers[0].id

        db.delete(b)
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 14. Equal workload is distributed fairly
# --------------------------------------------------------------------------
def test_14_equal_workload_distributed_fairly():
    db = SessionLocal()
    try:
        workers = db.query(WorkerModel).filter(WorkerModel.is_active == True).limit(3).all()
        test_date = "2026-12-31"

        chosen_1 = assign_worker(workers, db, test_date)
        assert chosen_1 is not None

        # Record a booking for chosen_1
        b1 = SiteVisitBookingModel(
            booking_id="NS-SV-ROT-1",
            worker_id=chosen_1.id,
            session_id="sess-rot-1",
            customer_name="Rot 1",
            phone="9666666661",
            visit_date=test_date,
            visit_time="09:00",
            start_time="09:00",
            end_time="10:00",
            booking_token="NS-TK-ROT-1",
            status="confirmed"
        )
        db.add(b1)
        db.commit()

        chosen_2 = assign_worker(workers, db, test_date)
        # Next chosen worker should not be chosen_1 because chosen_1 now has load 1
        assert chosen_2.id != chosen_1.id

        db.delete(b1)
        db.commit()
    finally:
        db.close()


# --------------------------------------------------------------------------
# 15. No worker available returns alternative slots
# --------------------------------------------------------------------------
def test_15_no_worker_available_returns_alternative_slots():
    db = SessionLocal()
    test_date = "2026-12-27"
    created_bookings = []
    try:
        active_workers = db.query(WorkerModel).filter(WorkerModel.is_active == True).all()
        # Book ALL workers for 15:00 slot
        for idx, w in enumerate(active_workers):
            b = SiteVisitBookingModel(
                booking_id=f"NS-SV-FULL-{idx}",
                worker_id=w.id,
                session_id=f"sess-full-{idx}",
                customer_name=f"Full Client {idx}",
                phone=f"97777777{idx:02d}",
                visit_date=test_date,
                visit_time="15:00",
                start_time="15:00",
                end_time="16:00",
                booking_token=f"NS-TK-FULL-{idx}",
                status="confirmed"
            )
            db.add(b)
            created_bookings.append(b)
        db.commit()

        # Now attempt to book 15:00 on test_date
        res = SchedulingService.book_site_visit(
            session_id="sess-overflow",
            name="Overflow Client",
            email="overflow@test.com",
            phone="9777777799",
            visit_date=test_date,
            visit_time="15:00"
        )
        assert res["success"] is False
        assert "fully booked" in res["reason"]
        assert "alternative_slots" in res
        assert len(res["alternative_slots"]) > 0

    finally:
        for b in created_bookings:
            db.delete(b)
        db.commit()
        db.close()


# --------------------------------------------------------------------------
# 16. Existing Garry bookings remain intact
# --------------------------------------------------------------------------
def test_16_existing_garry_bookings_intact():
    db = SessionLocal()
    try:
        garry = db.query(WorkerModel).filter(WorkerModel.name == "Garry").first()
        assert garry is not None

        garry_bookings = db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.worker_id == garry.id).all()
        assert len(garry_bookings) > 0
        for b in garry_bookings:
            assert b.booking_token is not None
            assert b.booking_token.startswith("NS-TK-")
            assert b.booking_id.startswith("NS-SV-")
    finally:
        db.close()


# --------------------------------------------------------------------------
# 17. Concurrent requests do not create duplicate assignments
# --------------------------------------------------------------------------
def test_17_concurrent_requests_safe():
    test_date = "2026-12-24"
    slot_time = "16:00"

    def book_concurrent(i):
        return SchedulingService.book_site_visit(
            session_id=f"concurrent-sess-{i}",
            name=f"Concurrent User {i}",
            email=f"concurrent{i}@test.com",
            phone=f"9888888{i:03d}",
            visit_date=test_date,
            visit_time=slot_time
        )

    # Launch 4 requests concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(book_concurrent, range(4)))

    successful = [r for r in results if r.get("success")]
    assert len(successful) >= 1
    # Check that each successful booking was assigned a UNIQUE worker for this slot
    assigned_worker_ids = [r["worker_id"] for r in successful]
    assert len(assigned_worker_ids) == len(set(assigned_worker_ids))


# --------------------------------------------------------------------------
# 18. Duplicate booking submissions do not create duplicate bookings (idempotency)
# --------------------------------------------------------------------------
def test_18_duplicate_submissions_idempotent():
    test_date = "2026-12-23"
    payload = {
        "session_id": "idempotent-sess-1",
        "name": "Same Client",
        "email": "same@test.com",
        "phone": "9999111122",
        "visit_date": test_date,
        "visit_time": "12:00"
    }

    res1 = SchedulingService.book_site_visit(**payload)
    res2 = SchedulingService.book_site_visit(**payload)

    assert res1["success"] is True
    assert res2["success"] is True
    assert res1["booking_id"] == res2["booking_id"]
    assert res1["booking_token"] == res2["booking_token"]


# --------------------------------------------------------------------------
# 19. Unauthorized users cannot access admin endpoints
# --------------------------------------------------------------------------
def test_19_unauthorized_users_blocked_from_admin():
    res = client.get("/api/admin/workers")
    assert res.status_code == 401

    res_post = client.post("/api/admin/workers", json={"name": "Hacker", "email": "h@test.com", "phone": "123"})
    assert res_post.status_code == 401


# --------------------------------------------------------------------------
# 20. Admin can successfully reassign an appointment
# --------------------------------------------------------------------------
def test_20_admin_reassign_appointment():
    # 1. Create a booking
    test_date = "2026-12-22"
    res = SchedulingService.book_site_visit(
        session_id="reassign-test-sess",
        name="Reassign User",
        email="reassign@test.com",
        phone="9988776655",
        visit_date=test_date,
        visit_time="13:00"
    )
    assert res["success"] is True
    b_id = res["booking_id"]
    orig_worker_id = res["worker_id"]

    # 2. Authenticate admin
    admin_token = create_access_token({"sub": "admin", "role": "admin"})
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 3. Call reassign endpoint
    reassign_res = client.patch(
        f"/api/admin/bookings/{b_id}/reassign",
        headers=headers,
        json={}  # auto-assign next least loaded worker
    )
    assert reassign_res.status_code == 200
    data = reassign_res.json()
    assert data["success"] is True
    assert data["booking_id"] == b_id

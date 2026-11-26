import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.database import get_db
from app.db.models import (
    WorkerModel,
    WorkerTimeOffModel,
    SiteVisitBookingModel,
    AdminUserModel,
)
from app.db.repositories import (
    WorkerRepository,
    WorkerTimeOffRepository,
    BookingRepository,
)
from app.schemas.admin import (
    WorkerCreateRequest,
    WorkerUpdateRequest,
    WorkerResponse,
    LeaveCreateRequest,
    LeaveUpdateRequest,
    LeaveResponse,
    BookingReassignRequest,
    BookingCancelRequest,
    BookingAdminResponse,
    TeamOverviewStats,
)
from app.api.auth import get_current_admin
from app.scheduling.scheduler import SchedulingService
from app.scheduling.availability import get_available_slots_for_date

router = APIRouter(prefix="/api/admin", tags=["Admin Scheduling"])


# =========================================================================
# 1. Team Overview & Workload Analytics
# =========================================================================

@router.get("/overview", response_model=TeamOverviewStats)
def get_team_overview(
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    now = datetime.datetime.utcnow()
    total = db.query(WorkerModel).count()
    active = db.query(WorkerModel).filter(WorkerModel.is_active == True).count()

    # Workers with approved leave active right now
    on_leave = db.query(WorkerTimeOffModel.worker_id).filter(
        WorkerTimeOffModel.status == "approved",
        WorkerTimeOffModel.start_at <= now,
        WorkerTimeOffModel.end_at >= now
    ).distinct().count()

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    daily_slots = get_available_slots_for_date(db, today_str)
    all_active_names = set()
    for s in daily_slots:
        all_active_names.update(s.get("available_worker_names", []))

    return TeamOverviewStats(
        total_workers=total,
        active_workers=active,
        workers_on_leave=on_leave,
        available_workers_today=len(all_active_names)
    )


@router.get("/workload")
def get_workload_analytics(
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    workers = db.query(WorkerModel).all()
    today_str = datetime.date.today().strftime("%Y-%m-%d")

    data = []
    total_confirmed = 0
    total_completed = 0
    total_cancelled = 0

    for w in workers:
        bookings = db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.worker_id == w.id).all()
        confirmed = sum(1 for b in bookings if b.status == "confirmed")
        completed = sum(1 for b in bookings if b.status == "completed" or (b.status == "confirmed" and b.visit_date < today_str))
        cancelled = sum(1 for b in bookings if b.status == "cancelled")
        upcoming = sum(1 for b in bookings if b.status == "confirmed" and b.visit_date >= today_str)

        total_confirmed += confirmed
        total_completed += completed
        total_cancelled += cancelled

        data.append({
            "worker_id": w.id,
            "worker_name": w.name,
            "is_active": w.is_active,
            "total_bookings": len(bookings),
            "confirmed": confirmed,
            "completed": completed,
            "cancelled": cancelled,
            "upcoming": upcoming,
        })

    return {
        "summary": {
            "total_confirmed": total_confirmed,
            "total_completed": total_completed,
            "total_cancelled": total_cancelled,
            "total_workers": len(workers)
        },
        "workers": data
    }


# =========================================================================
# 2. Worker Management
# =========================================================================

@router.get("/workers", response_model=List[WorkerResponse])
def list_workers(
    active_only: bool = False,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    return WorkerRepository.get_all(db, active_only=active_only)


@router.post("/workers", response_model=WorkerResponse, status_code=status.HTTP_201_CREATED)
def create_worker(
    req: WorkerCreateRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    existing = WorkerRepository.get_by_email(db, req.email)
    if existing:
        raise HTTPException(status_code=400, detail=f"Worker with email '{req.email}' already exists.")
    
    worker = WorkerRepository.create_worker(
        db=db,
        name=req.name,
        email=req.email,
        phone=req.phone,
        is_active=req.is_active
    )
    return worker


@router.patch("/workers/{worker_id}", response_model=WorkerResponse)
def update_worker(
    worker_id: int,
    req: WorkerUpdateRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    worker = WorkerRepository.get_by_id(db, worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")

    updates = req.model_dump(exclude_unset=True)
    if "email" in updates:
        existing = WorkerRepository.get_by_email(db, updates["email"])
        if existing and existing.id != worker_id:
            raise HTTPException(status_code=400, detail=f"Email '{updates['email']}' is already in use.")

    updated = WorkerRepository.update_worker(db, worker_id, updates)
    return updated


@router.get("/workers/{worker_id}/schedule")
def get_worker_schedule(
    worker_id: int,
    visit_date: Optional[str] = Query(None, description="Optional filter by date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    worker = WorkerRepository.get_by_id(db, worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")

    query = db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.worker_id == worker_id)
    if visit_date:
        query = query.filter(SiteVisitBookingModel.visit_date == visit_date)
    
    bookings = query.order_by(SiteVisitBookingModel.visit_date.asc(), SiteVisitBookingModel.start_time.asc()).all()

    return {
        "worker": {
            "id": worker.id,
            "name": worker.name,
            "email": worker.email,
            "phone": worker.phone,
            "is_active": worker.is_active
        },
        "bookings_count": len(bookings),
        "schedule": [
            {
                "booking_id": b.booking_id,
                "booking_token": b.booking_token,
                "customer_name": b.customer_name,
                "phone": b.phone,
                "email": b.email,
                "visit_date": b.visit_date,
                "start_time": b.start_time or b.visit_time,
                "end_time": b.end_time,
                "status": b.status,
                "configuration": b.configuration
            }
            for b in bookings
        ]
    }


# =========================================================================
# 3. Worker Leave Management
# =========================================================================

@router.post("/workers/{worker_id}/leave", response_model=LeaveResponse, status_code=status.HTTP_201_CREATED)
def create_worker_leave(
    worker_id: int,
    req: LeaveCreateRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    worker = WorkerRepository.get_by_id(db, worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")

    if req.end_at <= req.start_at:
        raise HTTPException(status_code=400, detail="Leave end_at must be strictly after start_at.")

    leave = WorkerTimeOffRepository.create_leave(
        db=db,
        worker_id=worker_id,
        start_at=req.start_at,
        end_at=req.end_at,
        reason=req.reason,
        status=req.status
    )
    return leave


@router.get("/workers/{worker_id}/leave", response_model=List[LeaveResponse])
def get_worker_leaves(
    worker_id: int,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    worker = WorkerRepository.get_by_id(db, worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found.")
    return WorkerTimeOffRepository.get_by_worker(db, worker_id)


@router.get("/leaves", response_model=List[LeaveResponse])
def list_all_leaves(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    return WorkerTimeOffRepository.get_all(db, status=status_filter)


@router.patch("/leave/{leave_id}", response_model=LeaveResponse)
def update_leave_status(
    leave_id: int,
    req: LeaveUpdateRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    if req.status not in ["approved", "rejected", "pending"]:
        raise HTTPException(status_code=400, detail="Status must be 'approved', 'rejected', or 'pending'.")

    leave = WorkerTimeOffRepository.update_status(db, leave_id, req.status)
    if not leave:
        raise HTTPException(status_code=404, detail="Leave record not found.")
    return leave


# =========================================================================
# 4. Booking Management
# =========================================================================

@router.get("/bookings", response_model=List[BookingAdminResponse])
def list_all_bookings(
    visit_date: Optional[str] = None,
    worker_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    bookings = BookingRepository.get_all(
        db=db,
        worker_id=worker_id,
        status=status,
        visit_date=visit_date,
        limit=limit,
        offset=offset
    )

    # Pre-fetch workers map for efficiency
    workers = {w.id: w.name for w in db.query(WorkerModel).all()}

    results = []
    for b in bookings:
        w_name = workers.get(b.worker_id, "Garry" if b.worker_id == 1 else "Unassigned")
        results.append(
            BookingAdminResponse(
                booking_id=b.booking_id,
                booking_token=b.booking_token,
                lead_id=b.lead_id,
                worker_id=b.worker_id,
                worker_name=w_name,
                customer_name=b.customer_name,
                phone=b.phone,
                email=b.email,
                visit_date=b.visit_date,
                visit_time=b.visit_time,
                start_time=b.start_time,
                end_time=b.end_time,
                configuration=b.configuration,
                status=b.status,
                created_at=b.created_at
            )
        )
    return results


@router.patch("/bookings/{booking_id}/reassign")
def reassign_booking_endpoint(
    booking_id: str,
    req: BookingReassignRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    result = SchedulingService.reassign_booking(db, booking_id, new_worker_id=req.new_worker_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result


@router.patch("/bookings/{booking_id}/cancel")
def cancel_booking_endpoint(
    booking_id: str,
    req: Optional[BookingCancelRequest] = None,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin)
):
    reason = req.reason if req else None
    result = SchedulingService.cancel_booking(db, booking_id, reason=reason)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result

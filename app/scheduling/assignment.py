import datetime
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.models import WorkerModel, SiteVisitBookingModel


def assign_worker(
    available_workers: List[WorkerModel],
    db: Session,
    visit_date: str
) -> Optional[WorkerModel]:
    """
    Availability-first, least-loaded worker assignment algorithm with deterministic fair rotation.

    Algorithm:
    1. Filter available workers (already passed active, non-conflict, non-leave checks).
    2. Count active bookings on `visit_date` for each worker.
    3. Determine last assigned booking timestamp across all dates for fair tie-breaking.
    4. Pick the worker with the lowest workload on that day.
    5. In case of tie, pick the worker who was least recently assigned (or never assigned).
    """
    if not available_workers:
        return None

    if len(available_workers) == 1:
        return available_workers[0]

    worker_scores = []
    for worker in available_workers:
        # Count confirmed/pending bookings on that specific date
        day_bookings_count = db.query(SiteVisitBookingModel).filter(
            SiteVisitBookingModel.worker_id == worker.id,
            SiteVisitBookingModel.visit_date == visit_date,
            SiteVisitBookingModel.status.in_(["confirmed", "pending", "rescheduled"])
        ).count()

        # Find the latest booking created_at for this worker to break ties fairly (least recently used)
        last_booking = db.query(SiteVisitBookingModel).filter(
            SiteVisitBookingModel.worker_id == worker.id
        ).order_by(SiteVisitBookingModel.created_at.desc()).first()

        last_assigned_ts = last_booking.created_at if (last_booking and last_booking.created_at) else datetime.datetime.min

        # Sort criteria:
        # 1. Fewest bookings on that day (least loaded)
        # 2. Oldest last-assigned timestamp (fair rotation)
        # 3. Deterministic worker ID
        worker_scores.append((
            day_bookings_count,
            last_assigned_ts,
            worker.id,
            worker
        ))

    # Sort ascending
    worker_scores.sort(key=lambda x: (x[0], x[1], x[2]))
    selected_worker = worker_scores[0][3]
    return selected_worker

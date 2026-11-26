import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict


class WorkerCreateRequest(BaseModel):
    name: str
    email: str
    phone: str
    is_active: bool = True


class WorkerUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class WorkerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    is_active: bool
    created_at: Optional[datetime.datetime] = None
    updated_at: Optional[datetime.datetime] = None


class LeaveCreateRequest(BaseModel):
    start_at: datetime.datetime
    end_at: datetime.datetime
    reason: Optional[str] = None
    status: str = "pending"  # pending, approved, rejected


class LeaveUpdateRequest(BaseModel):
    status: str  # approved, rejected, pending


class LeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    worker_id: int
    start_at: datetime.datetime
    end_at: datetime.datetime
    reason: Optional[str] = None
    status: str
    created_at: Optional[datetime.datetime] = None


class BookingReassignRequest(BaseModel):
    new_worker_id: Optional[int] = None


class BookingCancelRequest(BaseModel):
    reason: Optional[str] = None


class BookingAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    booking_id: str
    booking_token: Optional[str] = None
    lead_id: Optional[str] = None
    worker_id: Optional[int] = None
    worker_name: Optional[str] = None
    customer_name: Optional[str] = None
    phone: str
    email: Optional[str] = None
    visit_date: str
    visit_time: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    configuration: Optional[str] = None
    status: str
    created_at: Optional[datetime.datetime] = None


class AvailableSlotInfo(BaseModel):
    slot: str
    start_time: str
    end_time: str
    is_available: bool
    available_workers_count: int
    total_active_workers: int
    available_worker_names: List[str]


class TeamOverviewStats(BaseModel):
    total_workers: int
    active_workers: int
    workers_on_leave: int
    available_workers_today: int

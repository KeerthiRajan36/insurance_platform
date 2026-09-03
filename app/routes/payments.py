from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.payment import PaymentMethod, PaymentStatus
from app.models.user import UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.payment import PaymentCreate, PaymentOut
from app.services import payment_service
from app.utils.deps import get_current_user, require_roles
from app.utils.pagination import paginate_meta

router = APIRouter(tags=["Payments"])


@router.post("/policies/{policy_id}/premium-payment", response_model=PaymentOut, status_code=201)
def create_payment(
    policy_id: int,
    data: PaymentCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT, UserRole.FINANCE_OFFICER, UserRole.CUSTOMER)),
):
    return payment_service.create_payment(db, policy_id, data, current_user, background_tasks)


@router.get("/payments", response_model=PaginatedResponse[PaymentOut])
def list_payments(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    status: Optional[PaymentStatus] = None,
    method: Optional[PaymentMethod] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.FINANCE_OFFICER, UserRole.AGENT)),
):
    items, total = payment_service.list_payments(db, page, limit, status, method, date_from, date_to)
    return {**paginate_meta(total, page, limit), "items": items}


@router.get("/payments/{payment_id}", response_model=PaymentOut)
def get_payment(payment_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return payment_service.get_payment(db, payment_id)


@router.get("/policies/{policy_id}/payments", response_model=list[PaymentOut])
def list_policy_payments(policy_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return payment_service.list_policy_payments(db, policy_id)

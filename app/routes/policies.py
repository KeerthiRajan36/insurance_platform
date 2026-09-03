from datetime import date
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.plan import PlanType
from app.models.policy import PolicyStatus
from app.models.user import UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.policy import PolicyCreate, PolicyOut, PolicyUpdate
from app.services import policy_service
from app.utils.deps import get_current_user, require_roles
from app.utils.pagination import paginate_meta

router = APIRouter(prefix="/policies", tags=["Policies"])


@router.post("", response_model=PolicyOut, status_code=201)
def create_policy(
    data: PolicyCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.create_policy(db, data, current_user)


@router.get("/expiring", response_model=list[PolicyOut])
def expiring_policies(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT, UserRole.FINANCE_OFFICER)),
):
    return policy_service.get_expiring_policies(db, days)


@router.get("", response_model=PaginatedResponse[PolicyOut])
def list_policies(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    status: Optional[PolicyStatus] = None,
    plan_type: Optional[PlanType] = None,
    customer_id: Optional[int] = None,
    expiring_before: Optional[date] = None,
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    items, total = policy_service.list_policies(
        db, page, limit, status, plan_type, customer_id, expiring_before, sort_by, sort_order
    )
    return {**paginate_meta(total, page, limit), "items": items}


@router.get("/{policy_id}", response_model=PolicyOut)
def get_policy(policy_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return policy_service.get_policy(db, policy_id)


@router.put("/{policy_id}", response_model=PolicyOut)
def update_policy(
    policy_id: int,
    data: PolicyUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.update_policy(db, policy_id, data, current_user)


@router.post("/{policy_id}/activate", response_model=PolicyOut)
def activate_policy(
    policy_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT, UserRole.FINANCE_OFFICER)),
):
    return policy_service.activate_policy(db, policy_id, current_user, background_tasks)


@router.post("/{policy_id}/cancel", response_model=PolicyOut)
def cancel_policy(
    policy_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.cancel_policy(db, policy_id, current_user)


@router.post("/{policy_id}/renew", response_model=PolicyOut, status_code=201)
def renew_policy(
    policy_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.renew_policy(db, policy_id, current_user)

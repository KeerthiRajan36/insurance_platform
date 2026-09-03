from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.plan import PlanStatus, PlanType
from app.models.user import UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.plan import PlanCreate, PlanOut, PlanUpdate
from app.services import plan_service
from app.utils.deps import get_current_user, require_roles
from app.utils.pagination import paginate_meta

router = APIRouter(prefix="/plans", tags=["Insurance Plans"])


@router.post("", response_model=PlanOut, status_code=201)
def create_plan(data: PlanCreate, db: Session = Depends(get_db), current_user=Depends(require_roles(UserRole.SUPER_ADMIN))):
    return plan_service.create_plan(db, data, current_user)


@router.get("", response_model=PaginatedResponse[PlanOut])
def list_plans(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    plan_type: Optional[PlanType] = None,
    status: Optional[PlanStatus] = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    items, total = plan_service.list_plans(db, page, limit, plan_type, status)
    return {**paginate_meta(total, page, limit), "items": items}


@router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return plan_service.get_plan(db, plan_id)


@router.put("/{plan_id}", response_model=PlanOut)
def update_plan(
    plan_id: int, data: PlanUpdate, db: Session = Depends(get_db), current_user=Depends(require_roles(UserRole.SUPER_ADMIN))
):
    return plan_service.update_plan(db, plan_id, data, current_user)


@router.delete("/{plan_id}", response_model=PlanOut)
def delete_plan(plan_id: int, db: Session = Depends(get_db), current_user=Depends(require_roles(UserRole.SUPER_ADMIN))):
    """Deactivates the plan (soft delete) rather than removing it, since existing policies reference it."""
    return plan_service.delete_plan(db, plan_id, current_user)

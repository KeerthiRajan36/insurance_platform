from sqlalchemy.orm import Session

from app.models.plan import PlanStatus
from app.repositories.plan_repo import PlanRepository
from app.schemas.plan import PlanCreate, PlanUpdate
from app.utils.audit import log_action
from app.utils.exceptions import BadRequestException, NotFoundException
from app.utils.pagination import offset_for


def create_plan(db: Session, data: PlanCreate, current_user):
    repo = PlanRepository(db)
    plan = repo.create(data.model_dump())
    log_action(db, current_user.id, "CREATE", "Plan", plan.id)
    return plan


def get_plan(db: Session, plan_id: int):
    repo = PlanRepository(db)
    plan = repo.get(plan_id)
    if not plan:
        raise NotFoundException("Plan not found")
    return plan


def list_plans(db: Session, page: int, limit: int, plan_type=None, status=None):
    from app.models.plan import Plan

    repo = PlanRepository(db)
    skip, limit = offset_for(page, limit)
    filters = []
    if plan_type:
        filters.append(Plan.plan_type == plan_type)
    if status:
        filters.append(Plan.status == status)
    items, total = repo.get_multi(skip=skip, limit=limit, filters=filters, order_by=Plan.id.desc())
    return items, total


def update_plan(db: Session, plan_id: int, data: PlanUpdate, current_user):
    repo = PlanRepository(db)
    plan = repo.get(plan_id)
    if not plan:
        raise NotFoundException("Plan not found")

    payload = data.model_dump(exclude_unset=True)
    new_coverage = payload.get("coverage_amount", plan.coverage_amount)
    new_premium = payload.get("premium_amount", plan.premium_amount)
    if new_premium is not None and new_premium <= 0:
        raise BadRequestException("Premium must be greater than 0")
    if new_coverage is not None and new_coverage <= new_premium:
        raise BadRequestException("Coverage amount must be greater than premium amount")

    updated = repo.update(plan, payload)
    log_action(db, current_user.id, "UPDATE", "Plan", plan_id)
    return updated


def delete_plan(db: Session, plan_id: int, current_user):
    """Soft-deactivate rather than hard delete, since existing policies may reference the plan."""
    repo = PlanRepository(db)
    plan = repo.get(plan_id)
    if not plan:
        raise NotFoundException("Plan not found")
    plan.status = PlanStatus.INACTIVE
    db.commit()
    log_action(db, current_user.id, "DEACTIVATE", "Plan", plan_id)
    return plan

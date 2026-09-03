from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import UserRole
from app.services import dashboard_service
from app.utils.deps import require_roles

router = APIRouter(tags=["Dashboard & Reports"])

_STAFF_ROLES = (UserRole.SUPER_ADMIN, UserRole.FINANCE_OFFICER, UserRole.CLAIMS_OFFICER, UserRole.AGENT)


@router.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.get_summary(db)


@router.get("/reports/policy-premium")
def report_policy_premium(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.policy_wise_premium_report(db)


@router.get("/reports/customers/{customer_id}/history")
def report_customer_history(customer_id: int, db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.customer_policy_history(db, customer_id)


@router.get("/reports/claim-settlements")
def report_claim_settlements(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.claim_settlement_report(db)


@router.get("/reports/agent-performance")
def report_agent_performance(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.agent_performance_report(db)


@router.get("/reports/monthly-premium")
def report_monthly_premium(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.monthly_premium_collection(db)


@router.get("/reports/monthly-claims")
def report_monthly_claims(db: Session = Depends(get_db), current_user=Depends(require_roles(*_STAFF_ROLES))):
    return dashboard_service.monthly_claim_statistics(db)

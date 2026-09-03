from datetime import date
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.claim import ClaimStatus, ClaimType
from app.models.user import UserRole
from app.schemas.claim import (
    ClaimAssessmentCreate,
    ClaimAssessmentOut,
    ClaimCreate,
    ClaimOut,
    ClaimRejectRequest,
    ClaimUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services import claim_service
from app.utils.deps import get_current_user, require_roles
from app.utils.pagination import paginate_meta

router = APIRouter(prefix="/claims", tags=["Claims"])


@router.post("", response_model=ClaimOut, status_code=201)
def create_claim(
    data: ClaimCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.CUSTOMER, UserRole.AGENT, UserRole.SUPER_ADMIN)),
):
    return claim_service.create_claim(db, data, current_user, background_tasks)


@router.get("", response_model=PaginatedResponse[ClaimOut])
def list_claims(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    status: Optional[ClaimStatus] = None,
    claim_type: Optional[ClaimType] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    amount_min: Optional[float] = None,
    amount_max: Optional[float] = None,
    policy_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    items, total = claim_service.list_claims(
        db, page, limit, status, claim_type, date_from, date_to, amount_min, amount_max, policy_id, customer_id
    )
    return {**paginate_meta(total, page, limit), "items": items}


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return claim_service.get_claim(db, claim_id)


@router.put("/{claim_id}", response_model=ClaimOut)
def update_claim(
    claim_id: int,
    data: ClaimUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER, UserRole.AGENT)),
):
    return claim_service.update_claim(db, claim_id, data, current_user)


@router.post("/{claim_id}/submit", response_model=ClaimOut)
def submit_claim(
    claim_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER, UserRole.AGENT, UserRole.CUSTOMER)),
):
    return claim_service.submit_claim(db, claim_id, current_user, background_tasks)


@router.post("/{claim_id}/approve", response_model=ClaimOut)
def approve_claim(
    claim_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER)),
):
    return claim_service.approve_claim(db, claim_id, current_user, background_tasks)


@router.post("/{claim_id}/reject", response_model=ClaimOut)
def reject_claim(
    claim_id: int,
    data: ClaimRejectRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER)),
):
    return claim_service.reject_claim(db, claim_id, data.reason, current_user, background_tasks)


@router.post("/{claim_id}/assessment", response_model=ClaimAssessmentOut, status_code=201)
def create_assessment(
    claim_id: int,
    data: ClaimAssessmentCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER)),
):
    return claim_service.create_assessment(db, claim_id, data, current_user)


@router.get("/{claim_id}/assessment", response_model=ClaimAssessmentOut)
def get_assessment(claim_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return claim_service.get_assessment(db, claim_id)

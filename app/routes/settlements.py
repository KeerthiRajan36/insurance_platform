from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.claim import SettlementStatus
from app.models.user import UserRole
from app.schemas.claim import SettlementCreate, SettlementOut
from app.schemas.common import PaginatedResponse
from app.services import claim_service
from app.utils.deps import get_current_user, require_roles
from app.utils.pagination import paginate_meta

router = APIRouter(tags=["Settlements"])


@router.post("/claims/{claim_id}/settle", response_model=SettlementOut, status_code=201)
def settle_claim(
    claim_id: int,
    data: SettlementCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.FINANCE_OFFICER)),
):
    return claim_service.settle_claim(db, claim_id, data, current_user, background_tasks)


@router.get("/settlements", response_model=PaginatedResponse[SettlementOut])
def list_settlements(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    status: Optional[SettlementStatus] = None,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.FINANCE_OFFICER, UserRole.CLAIMS_OFFICER)),
):
    items, total = claim_service.list_settlements(db, page, limit, status)
    return {**paginate_meta(total, page, limit), "items": items}


@router.get("/settlements/{claim_id}", response_model=SettlementOut)
def get_settlement(claim_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return claim_service.get_settlement(db, claim_id)

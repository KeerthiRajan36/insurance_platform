from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import UserRole
from app.schemas.policy import BeneficiaryCreate, BeneficiaryOut, BeneficiaryUpdate
from app.services import policy_service
from app.utils.deps import get_current_user, require_roles

router = APIRouter(tags=["Beneficiaries"])


@router.post("/policies/{policy_id}/beneficiaries", response_model=BeneficiaryOut, status_code=201)
def add_beneficiary(
    policy_id: int,
    data: BeneficiaryCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.add_beneficiary(db, policy_id, data, current_user)


@router.get("/policies/{policy_id}/beneficiaries", response_model=list[BeneficiaryOut])
def list_beneficiaries(policy_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return policy_service.list_beneficiaries(db, policy_id)


@router.put("/beneficiaries/{beneficiary_id}", response_model=BeneficiaryOut)
def update_beneficiary(
    beneficiary_id: int,
    data: BeneficiaryUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    return policy_service.update_beneficiary(db, beneficiary_id, data, current_user)


@router.delete("/beneficiaries/{beneficiary_id}", status_code=204)
def delete_beneficiary(
    beneficiary_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.AGENT)),
):
    policy_service.delete_beneficiary(db, beneficiary_id, current_user)
    return None

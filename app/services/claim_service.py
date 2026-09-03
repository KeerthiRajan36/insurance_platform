from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.claim import (
    Claim,
    ClaimAssessment,
    ClaimStatus,
    RecommendationType,
    Settlement,
    SettlementStatus,
    VerificationStatus,
)
from app.models.policy import Policy, PolicyStatus
from app.repositories.claim_repo import ClaimRepository
from app.schemas.claim import ClaimAssessmentCreate, ClaimCreate, ClaimUpdate, SettlementCreate
from app.utils.audit import log_action
from app.utils.exceptions import BadRequestException, ConflictException, NotFoundException
from app.utils.generators import generate_claim_number, generate_settlement_reference
from app.utils.pagination import offset_for

# Status transitions allowed through the generic PUT /claims/{id} endpoint.
# Terminal states (Approved/Rejected/Settled) are reached only via their dedicated actions.
_ALLOWED_GENERIC_TRANSITIONS = {
    ClaimStatus.SUBMITTED: {ClaimStatus.UNDER_REVIEW, ClaimStatus.DOCUMENTS_REQUIRED},
    ClaimStatus.UNDER_REVIEW: {ClaimStatus.DOCUMENTS_REQUIRED},
    ClaimStatus.DOCUMENTS_REQUIRED: {ClaimStatus.UNDER_REVIEW},
}


def create_claim(db: Session, data: ClaimCreate, current_user, background_tasks):
    from app.services.notification_service import notify

    policy = db.get(Policy, data.policy_id)
    if not policy or policy.is_deleted:
        raise NotFoundException("Policy not found")
    if policy.policy_status != PolicyStatus.ACTIVE:
        raise BadRequestException("Claims can only be filed against an active policy")
    if not (policy.start_date <= data.incident_date <= policy.end_date):
        raise BadRequestException("Incident date must fall within the policy's coverage period")
    if data.claim_amount > policy.coverage_amount:
        raise BadRequestException("Claim amount cannot exceed the policy's coverage amount")

    if ClaimRepository(db).find_duplicate(policy.id, data.incident_date, data.claim_type):
        raise ConflictException("A claim for this incident has already been submitted")

    claim = Claim(
        claim_number=generate_claim_number(),
        policy_id=policy.id,
        customer_id=policy.customer_id,
        claim_type=data.claim_type,
        incident_date=data.incident_date,
        claim_amount=data.claim_amount,
        description=data.description,
        status=ClaimStatus.SUBMITTED,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)

    notify(
        background_tasks, "CLAIM_SUBMITTED",
        f"Claim {claim.claim_number} has been submitted and is pending review.",
        customer_id=claim.customer_id,
    )
    log_action(db, current_user.id, "CREATE", "Claim", claim.id, f"claim_number={claim.claim_number}")
    return claim


def get_claim(db: Session, claim_id: int) -> Claim:
    claim = ClaimRepository(db).get(claim_id)
    if not claim:
        raise NotFoundException("Claim not found")
    return claim


def list_claims(db: Session, page: int, limit: int, status=None, claim_type=None,
                 date_from=None, date_to=None, amount_min=None, amount_max=None, policy_id=None, customer_id=None):
    skip, limit = offset_for(page, limit)
    query = db.query(Claim)
    if status:
        query = query.filter(Claim.status == status)
    if claim_type:
        query = query.filter(Claim.claim_type == claim_type)
    if policy_id:
        query = query.filter(Claim.policy_id == policy_id)
    if customer_id:
        query = query.filter(Claim.customer_id == customer_id)
    if date_from:
        query = query.filter(Claim.incident_date >= date_from)
    if date_to:
        query = query.filter(Claim.incident_date <= date_to)
    if amount_min is not None:
        query = query.filter(Claim.claim_amount >= amount_min)
    if amount_max is not None:
        query = query.filter(Claim.claim_amount <= amount_max)

    total = query.count()
    items = query.order_by(Claim.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


def update_claim(db: Session, claim_id: int, data: ClaimUpdate, current_user):
    claim = get_claim(db, claim_id)
    if claim.status in (ClaimStatus.APPROVED, ClaimStatus.REJECTED, ClaimStatus.SETTLED):
        raise BadRequestException(f"A claim in status {claim.status.value} can no longer be edited")

    payload = data.model_dump(exclude_unset=True)
    new_status = payload.pop("status", None)
    if new_status is not None:
        allowed = _ALLOWED_GENERIC_TRANSITIONS.get(claim.status, set())
        if new_status not in allowed:
            raise BadRequestException(f"Cannot move claim from {claim.status.value} to {new_status.value}")
        claim.status = new_status

    for field, value in payload.items():
        setattr(claim, field, value)

    db.commit()
    db.refresh(claim)
    log_action(db, current_user.id, "UPDATE", "Claim", claim_id)
    return claim


def submit_claim(db: Session, claim_id: int, current_user, background_tasks):
    from app.services.notification_service import notify

    claim = get_claim(db, claim_id)
    if claim.status not in (ClaimStatus.SUBMITTED, ClaimStatus.DOCUMENTS_REQUIRED):
        raise BadRequestException(f"Cannot submit a claim in status {claim.status.value} for review")
    claim.status = ClaimStatus.UNDER_REVIEW
    db.commit()
    db.refresh(claim)
    notify(background_tasks, "CLAIM_UNDER_REVIEW", f"Claim {claim.claim_number} is now under review.", customer_id=claim.customer_id)
    log_action(db, current_user.id, "SUBMIT", "Claim", claim_id)
    return claim


def approve_claim(db: Session, claim_id: int, current_user, background_tasks):
    from app.services.notification_service import notify

    claim = get_claim(db, claim_id)
    if claim.status != ClaimStatus.UNDER_REVIEW:
        raise BadRequestException("Only claims that are Under Review can be approved")
    if not claim.documents:
        raise BadRequestException("At least one supporting document must be uploaded and verified before approval")
    if any(d.verification_status != VerificationStatus.VERIFIED for d in claim.documents):
        raise BadRequestException("All submitted documents must be verified before approval")
    if not claim.assessment:
        raise BadRequestException("A claim assessment is required before approval")

    claim.status = ClaimStatus.APPROVED
    db.commit()
    db.refresh(claim)
    notify(background_tasks, "CLAIM_APPROVED", f"Claim {claim.claim_number} has been approved.", customer_id=claim.customer_id)
    log_action(db, current_user.id, "APPROVE", "Claim", claim_id)
    return claim


def reject_claim(db: Session, claim_id: int, reason: str, current_user, background_tasks):
    from app.services.notification_service import notify

    claim = get_claim(db, claim_id)
    if claim.status in (ClaimStatus.APPROVED, ClaimStatus.SETTLED, ClaimStatus.REJECTED):
        raise BadRequestException(f"Cannot reject a claim in status {claim.status.value}")

    claim.status = ClaimStatus.REJECTED
    db.commit()
    db.refresh(claim)
    msg = f"Claim {claim.claim_number} has been rejected."
    if reason:
        msg += f" Reason: {reason}"
    notify(background_tasks, "CLAIM_REJECTED", msg, customer_id=claim.customer_id)
    log_action(db, current_user.id, "REJECT", "Claim", claim_id, details=reason)
    return claim


# ---- Assessment (Level 9) ----

def create_assessment(db: Session, claim_id: int, data: ClaimAssessmentCreate, current_user):
    claim = get_claim(db, claim_id)
    if claim.status != ClaimStatus.UNDER_REVIEW:
        raise BadRequestException("A claim must be Under Review before it can be assessed")
    if claim.assessment:
        raise ConflictException("An assessment already exists for this claim")

    policy = db.get(Policy, claim.policy_id)
    # Eligible amount can never exceed what was claimed or what the policy covers.
    eligible_amount = min(data.eligible_amount, claim.claim_amount, policy.coverage_amount)

    assessment = ClaimAssessment(
        claim_id=claim.id,
        assessor_id=current_user.id,
        eligible_amount=eligible_amount,
        assessment_notes=data.assessment_notes,
        recommendation=data.recommendation,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    log_action(db, current_user.id, "CREATE", "ClaimAssessment", assessment.id)
    return assessment


def get_assessment(db: Session, claim_id: int):
    claim = get_claim(db, claim_id)
    if not claim.assessment:
        raise NotFoundException("No assessment found for this claim")
    return claim.assessment


# ---- Settlement (Level 10) ----

def settle_claim(db: Session, claim_id: int, data: SettlementCreate, current_user, background_tasks):
    from app.services.notification_service import notify

    claim = get_claim(db, claim_id)
    if claim.status != ClaimStatus.APPROVED:
        raise BadRequestException("Only approved claims can be settled")
    if claim.settlement and claim.settlement.settlement_status == SettlementStatus.COMPLETED:
        raise ConflictException("This claim has already been settled")

    cap = claim.assessment.eligible_amount if claim.assessment else claim.claim_amount
    if data.approved_amount > cap + 1e-6:
        raise BadRequestException(f"Settlement amount cannot exceed the eligible amount of {cap}")

    settlement = claim.settlement or Settlement(claim_id=claim.id)
    settlement.approved_amount = data.approved_amount
    settlement.settlement_date = datetime.now(timezone.utc)
    settlement.payment_reference = generate_settlement_reference()
    settlement.settlement_status = SettlementStatus.COMPLETED

    claim.status = ClaimStatus.SETTLED

    db.add(settlement)
    db.commit()
    db.refresh(settlement)

    notify(
        background_tasks, "CLAIM_SETTLED",
        f"Claim {claim.claim_number} has been settled for {settlement.approved_amount}.",
        customer_id=claim.customer_id,
    )
    log_action(db, current_user.id, "SETTLE", "Claim", claim_id, f"amount={settlement.approved_amount}")
    return settlement


def get_settlement(db: Session, claim_id: int):
    claim = get_claim(db, claim_id)
    if not claim.settlement:
        raise NotFoundException("No settlement found for this claim")
    return claim.settlement


def list_settlements(db: Session, page: int, limit: int, status=None):
    skip, limit = offset_for(page, limit)
    query = db.query(Settlement)
    if status:
        query = query.filter(Settlement.settlement_status == status)
    total = query.count()
    items = query.order_by(Settlement.id.desc()).offset(skip).limit(limit).all()
    return items, total

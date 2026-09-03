from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.payment import Payment, PaymentStatus
from app.models.plan import Plan, PlanStatus
from app.models.policy import Beneficiary, Policy, PolicyStatus
from app.models.user import UserRole
from app.repositories.policy_repo import PolicyRepository
from app.schemas.policy import BeneficiaryCreate, BeneficiaryUpdate, PolicyCreate, PolicyUpdate
from app.utils.audit import log_action
from app.utils.exceptions import BadRequestException, ConflictException, NotFoundException
from app.utils.generators import calculate_age, generate_policy_number
from app.utils.pagination import offset_for


def create_policy(db: Session, data: PolicyCreate, current_user):
    customer = db.get(Customer, data.customer_id)
    if not customer or customer.is_deleted:
        raise NotFoundException("Customer not found")

    plan = db.get(Plan, data.plan_id)
    if not plan:
        raise NotFoundException("Plan not found")
    if plan.status != PlanStatus.ACTIVE:
        raise BadRequestException("Inactive plans cannot be purchased")

    age = calculate_age(customer.date_of_birth, data.start_date)
    if not (plan.eligibility_age_min <= age <= plan.eligibility_age_max):
        raise BadRequestException(
            f"Customer age ({age}) does not meet plan eligibility "
            f"({plan.eligibility_age_min}-{plan.eligibility_age_max})"
        )

    end_date = data.start_date + relativedelta(years=plan.duration_years)
    agent_id = data.agent_id or (current_user.id if current_user.role == UserRole.AGENT else None)

    policy = Policy(
        policy_number=generate_policy_number(),
        customer_id=customer.id,
        plan_id=plan.id,
        agent_id=agent_id,
        start_date=data.start_date,
        end_date=end_date,
        coverage_amount=plan.coverage_amount,
        premium_amount=plan.premium_amount,
        policy_status=PolicyStatus.PENDING,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    log_action(db, current_user.id, "CREATE", "Policy", policy.id, f"policy_number={policy.policy_number}")
    return policy


def get_policy(db: Session, policy_id: int) -> Policy:
    repo = PolicyRepository(db)
    policy = repo.get(policy_id)
    if not policy:
        raise NotFoundException("Policy not found")
    return policy


def list_policies(db: Session, page: int, limit: int, status=None, plan_type=None, customer_id=None,
                   expiring_before: date = None, sort_by: str = "created_at", sort_order: str = "desc"):
    repo = PolicyRepository(db)
    skip, limit = offset_for(page, limit)

    query = db.query(Policy).filter(Policy.is_deleted.is_(False))
    if status:
        query = query.filter(Policy.policy_status == status)
    if customer_id:
        query = query.filter(Policy.customer_id == customer_id)
    if expiring_before:
        query = query.filter(Policy.end_date <= expiring_before)
    if plan_type:
        query = query.join(Plan).filter(Plan.plan_type == plan_type)

    total = query.count()
    sort_column = getattr(Policy, sort_by, Policy.created_at)
    query = query.order_by(sort_column.desc() if sort_order == "desc" else sort_column.asc())
    items = query.offset(skip).limit(limit).all()
    return items, total


def update_policy(db: Session, policy_id: int, data: PolicyUpdate, current_user):
    policy = get_policy(db, policy_id)
    updated = PolicyRepository(db).update(policy, data.model_dump(exclude_unset=True))
    log_action(db, current_user.id, "UPDATE", "Policy", policy_id)
    return updated


def activate_policy(db: Session, policy_id: int, current_user, background_tasks):
    from app.services.notification_service import notify

    policy = get_policy(db, policy_id)
    if policy.policy_status not in (PolicyStatus.PENDING, PolicyStatus.SUSPENDED):
        raise BadRequestException(f"Cannot activate a policy in status {policy.policy_status.value}")

    has_success_payment = (
        db.query(Payment)
        .filter(Payment.policy_id == policy.id, Payment.payment_status == PaymentStatus.SUCCESS)
        .first()
    )
    if not has_success_payment:
        raise BadRequestException("Policy cannot be activated until a successful premium payment is recorded")

    beneficiaries = db.query(Beneficiary).filter(Beneficiary.policy_id == policy.id).all()
    if beneficiaries:
        total_pct = sum(b.percentage for b in beneficiaries)
        if abs(total_pct - 100.0) > 0.01:
            raise BadRequestException(f"Beneficiary percentages must total exactly 100% (currently {total_pct}%)")

    policy.policy_status = PolicyStatus.ACTIVE
    db.commit()
    db.refresh(policy)
    notify(
        background_tasks, "POLICY_ACTIVATED",
        f"Your policy {policy.policy_number} is now active.",
        customer_id=policy.customer_id,
    )
    log_action(db, current_user.id, "ACTIVATE", "Policy", policy_id)
    return policy


def cancel_policy(db: Session, policy_id: int, current_user):
    policy = get_policy(db, policy_id)
    if policy.policy_status == PolicyStatus.CANCELLED:
        raise BadRequestException("Policy is already cancelled")
    policy.policy_status = PolicyStatus.CANCELLED
    db.commit()
    db.refresh(policy)
    log_action(db, current_user.id, "CANCEL", "Policy", policy_id)
    return policy


def get_expiring_policies(db: Session, days: int = 30):
    return PolicyRepository(db).get_expiring(days)


def renew_policy(db: Session, policy_id: int, current_user):
    repo = PolicyRepository(db)
    policy = get_policy(db, policy_id)
    if policy.policy_status not in (PolicyStatus.ACTIVE, PolicyStatus.EXPIRED):
        raise BadRequestException("Only active or expired policies are eligible for renewal")

    if repo.get_renewal_of(policy.id):
        raise ConflictException("This policy has already been renewed")

    plan = db.get(Plan, policy.plan_id)
    if plan.status != PlanStatus.ACTIVE:
        raise BadRequestException("The underlying plan is no longer active and cannot be renewed")

    new_start = policy.end_date + timedelta(days=1)
    new_end = new_start + relativedelta(years=plan.duration_years)

    new_policy = Policy(
        policy_number=generate_policy_number(),
        customer_id=policy.customer_id,
        plan_id=policy.plan_id,
        agent_id=policy.agent_id,
        start_date=new_start,
        end_date=new_end,
        coverage_amount=plan.coverage_amount,
        premium_amount=plan.premium_amount,
        policy_status=PolicyStatus.PENDING,
        renewed_from_policy_id=policy.id,
    )
    db.add(new_policy)
    db.commit()
    db.refresh(new_policy)
    log_action(db, current_user.id, "RENEW", "Policy", new_policy.id, f"renewed_from={policy.id}")
    return new_policy


# ---- Beneficiaries (Level 5) ----

def add_beneficiary(db: Session, policy_id: int, data: BeneficiaryCreate, current_user):
    policy = get_policy(db, policy_id)

    existing = db.query(Beneficiary).filter(Beneficiary.policy_id == policy.id).all()
    if data.identification_number:
        for b in existing:
            if b.identification_number and b.identification_number == data.identification_number:
                raise ConflictException("This beneficiary has already been added to the policy")

    current_total = sum(b.percentage for b in existing)
    if current_total + data.percentage > 100.0 + 1e-6:
        raise BadRequestException(
            f"Adding {data.percentage}% would exceed 100% (current total: {current_total}%)"
        )

    beneficiary = Beneficiary(policy_id=policy.id, **data.model_dump())
    db.add(beneficiary)
    db.commit()
    db.refresh(beneficiary)
    log_action(db, current_user.id, "CREATE", "Beneficiary", beneficiary.id)
    return beneficiary


def list_beneficiaries(db: Session, policy_id: int):
    get_policy(db, policy_id)  # 404 if policy missing
    return db.query(Beneficiary).filter(Beneficiary.policy_id == policy_id).all()


def update_beneficiary(db: Session, beneficiary_id: int, data: BeneficiaryUpdate, current_user):
    beneficiary = db.get(Beneficiary, beneficiary_id)
    if not beneficiary:
        raise NotFoundException("Beneficiary not found")

    if data.percentage is not None:
        siblings = (
            db.query(Beneficiary)
            .filter(Beneficiary.policy_id == beneficiary.policy_id, Beneficiary.id != beneficiary.id)
            .all()
        )
        other_total = sum(b.percentage for b in siblings)
        if other_total + data.percentage > 100.0 + 1e-6:
            raise BadRequestException(f"Updating to {data.percentage}% would exceed 100% total")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(beneficiary, field, value)
    db.commit()
    db.refresh(beneficiary)
    log_action(db, current_user.id, "UPDATE", "Beneficiary", beneficiary_id)
    return beneficiary


def delete_beneficiary(db: Session, beneficiary_id: int, current_user):
    beneficiary = db.get(Beneficiary, beneficiary_id)
    if not beneficiary:
        raise NotFoundException("Beneficiary not found")
    db.delete(beneficiary)
    db.commit()
    log_action(db, current_user.id, "DELETE", "Beneficiary", beneficiary_id)

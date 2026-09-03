from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.claim import Claim, ClaimStatus, Settlement, SettlementStatus
from app.models.customer import Customer
from app.models.payment import Payment, PaymentStatus
from app.models.plan import Plan
from app.models.policy import Policy, PolicyStatus
from app.models.user import User


def _month_bucket(column, db: Session):
    """Returns a 'YYYY-MM' grouping expression for `column`, working on both the default
    SQLite backend and Postgres (DATABASE_URL swapped in for production, per Level 17)."""
    if db.bind.dialect.name == "postgresql":
        return func.to_char(column, "YYYY-MM")
    return func.strftime("%Y-%m", column)


def get_summary(db: Session) -> dict:
    total_customers = db.query(func.count(Customer.id)).filter(Customer.is_deleted.is_(False)).scalar() or 0
    active_policies = db.query(func.count(Policy.id)).filter(Policy.policy_status == PolicyStatus.ACTIVE).scalar() or 0
    expired_policies = db.query(func.count(Policy.id)).filter(Policy.policy_status == PolicyStatus.EXPIRED).scalar() or 0

    total_premium_collected = (
        db.query(func.coalesce(func.sum(Payment.amount), 0.0))
        .filter(Payment.payment_status == PaymentStatus.SUCCESS)
        .scalar()
    )
    pending_premium = (
        db.query(func.coalesce(func.sum(Policy.premium_amount), 0.0))
        .filter(Policy.policy_status == PolicyStatus.PENDING)
        .scalar()
    )

    total_claims = db.query(func.count(Claim.id)).scalar() or 0
    approved_claims = db.query(func.count(Claim.id)).filter(Claim.status == ClaimStatus.APPROVED).scalar() or 0
    rejected_claims = db.query(func.count(Claim.id)).filter(Claim.status == ClaimStatus.REJECTED).scalar() or 0
    pending_claims = (
        db.query(func.count(Claim.id))
        .filter(Claim.status.in_([ClaimStatus.SUBMITTED, ClaimStatus.UNDER_REVIEW, ClaimStatus.DOCUMENTS_REQUIRED]))
        .scalar()
        or 0
    )
    total_settlement_amount = (
        db.query(func.coalesce(func.sum(Settlement.approved_amount), 0.0))
        .filter(Settlement.settlement_status == SettlementStatus.COMPLETED)
        .scalar()
    )

    return {
        "total_customers": total_customers,
        "active_policies": active_policies,
        "expired_policies": expired_policies,
        "total_premium_collected": total_premium_collected,
        "pending_premium": pending_premium,
        "total_claims": total_claims,
        "approved_claims": approved_claims,
        "rejected_claims": rejected_claims,
        "pending_claims": pending_claims,
        "total_settlement_amount": total_settlement_amount,
    }


def policy_wise_premium_report(db: Session):
    rows = (
        db.query(
            Policy.id,
            Policy.policy_number,
            Policy.premium_amount,
            func.coalesce(func.sum(Payment.amount).filter(Payment.payment_status == PaymentStatus.SUCCESS), 0.0).label(
                "total_paid"
            ),
        )
        .outerjoin(Payment, Payment.policy_id == Policy.id)
        .filter(Policy.is_deleted.is_(False))
        .group_by(Policy.id)
        .all()
    )
    return [
        {"policy_id": r.id, "policy_number": r.policy_number, "premium_amount": r.premium_amount, "total_paid": r.total_paid}
        for r in rows
    ]


def customer_policy_history(db: Session, customer_id: int):
    policies = db.query(Policy).filter(Policy.customer_id == customer_id).order_by(Policy.start_date.desc()).all()
    claims = db.query(Claim).filter(Claim.customer_id == customer_id).order_by(Claim.created_at.desc()).all()
    return {
        "customer_id": customer_id,
        "policies": [
            {"id": p.id, "policy_number": p.policy_number, "status": p.policy_status.value,
             "start_date": p.start_date, "end_date": p.end_date}
            for p in policies
        ],
        "claims": [
            {"id": c.id, "claim_number": c.claim_number, "status": c.status.value, "claim_amount": c.claim_amount}
            for c in claims
        ],
    }


def claim_settlement_report(db: Session):
    rows = (
        db.query(Settlement, Claim.claim_number)
        .join(Claim, Claim.id == Settlement.claim_id)
        .order_by(Settlement.id.desc())
        .all()
    )
    return [
        {
            "claim_number": claim_number,
            "approved_amount": s.approved_amount,
            "settlement_status": s.settlement_status.value,
            "settlement_date": s.settlement_date,
            "payment_reference": s.payment_reference,
        }
        for s, claim_number in rows
    ]


def agent_performance_report(db: Session):
    rows = (
        db.query(
            User.id,
            User.full_name,
            func.count(Policy.id).label("policies_sold"),
            func.coalesce(func.sum(Policy.premium_amount), 0.0).label("total_premium"),
        )
        .join(Policy, Policy.agent_id == User.id)
        .group_by(User.id)
        .all()
    )
    return [
        {"agent_id": r.id, "agent_name": r.full_name, "policies_sold": r.policies_sold, "total_premium": r.total_premium}
        for r in rows
    ]


def monthly_premium_collection(db: Session):
    month_expr = _month_bucket(Payment.payment_date, db)
    rows = (
        db.query(
            month_expr.label("month"),
            func.coalesce(func.sum(Payment.amount), 0.0).label("total"),
        )
        .filter(Payment.payment_status == PaymentStatus.SUCCESS)
        .group_by("month")
        .order_by("month")
        .all()
    )
    return [{"month": r.month, "total_collected": r.total} for r in rows]


def monthly_claim_statistics(db: Session):
    month_expr = _month_bucket(Claim.created_at, db)
    rows = (
        db.query(
            month_expr.label("month"),
            Claim.status,
            func.count(Claim.id).label("count"),
        )
        .group_by("month", Claim.status)
        .order_by("month")
        .all()
    )
    return [{"month": r.month, "status": r.status.value, "count": r.count} for r in rows]

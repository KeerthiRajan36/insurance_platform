from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.payment import Payment, PaymentStatus
from app.models.policy import Policy, PolicyStatus
from app.schemas.payment import PaymentCreate
from app.utils.audit import log_action
from app.utils.exceptions import BadRequestException, ConflictException, NotFoundException
from app.utils.pagination import offset_for


def create_payment(db: Session, policy_id: int, data: PaymentCreate, current_user, background_tasks):
    from app.services.notification_service import notify

    policy = db.get(Policy, policy_id)
    if not policy or policy.is_deleted:
        raise NotFoundException("Policy not found")

    if db.query(Payment).filter(Payment.transaction_id == data.transaction_id).first():
        raise ConflictException("A payment with this transaction_id has already been recorded")

    if abs(data.amount - policy.premium_amount) > 1e-6:
        raise BadRequestException(f"Payment amount must equal the policy premium of {policy.premium_amount}")

    payment = Payment(
        policy_id=policy.id,
        amount=data.amount,
        payment_method=data.payment_method,
        transaction_id=data.transaction_id,
        payment_status=data.payment_status,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    if payment.payment_status == PaymentStatus.SUCCESS:
        notify(
            background_tasks, "PREMIUM_PAYMENT_SUCCESS",
            f"Payment of {payment.amount} received for policy {policy.policy_number}.",
            customer_id=policy.customer_id,
        )
        # A successful first payment moves a Pending policy along; failed payments never do.
        if policy.policy_status == PolicyStatus.PENDING:
            policy.policy_status = PolicyStatus.ACTIVE
            db.commit()
            notify(
                background_tasks, "POLICY_ACTIVATED",
                f"Your policy {policy.policy_number} is now active.",
                customer_id=policy.customer_id,
            )

    log_action(db, current_user.id, "CREATE", "Payment", payment.id, f"status={payment.payment_status.value}")
    return payment


def get_payment(db: Session, payment_id: int):
    payment = db.get(Payment, payment_id)
    if not payment:
        raise NotFoundException("Payment not found")
    return payment


def list_payments(db: Session, page: int, limit: int, status=None, method=None,
                   date_from=None, date_to=None, policy_id=None):
    skip, limit = offset_for(page, limit)
    query = db.query(Payment)
    if status:
        query = query.filter(Payment.payment_status == status)
    if method:
        query = query.filter(Payment.payment_method == method)
    if policy_id:
        query = query.filter(Payment.policy_id == policy_id)
    if date_from:
        query = query.filter(Payment.payment_date >= date_from)
    if date_to:
        query = query.filter(Payment.payment_date <= date_to)
    total = query.count()
    items = query.order_by(Payment.payment_date.desc()).offset(skip).limit(limit).all()
    return items, total


def list_policy_payments(db: Session, policy_id: int):
    if not db.get(Policy, policy_id):
        raise NotFoundException("Policy not found")
    return db.query(Payment).filter(Payment.policy_id == policy_id).order_by(Payment.payment_date.desc()).all()


def list_overdue_policies(db: Session, pending_days: int = 7):
    """Policies still Pending (i.e. no successful premium payment) after `pending_days`
    since creation - a reasonable stand-in for 'overdue premium' given the assignment
    doesn't define a fixed billing cycle.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=pending_days)
    return (
        db.query(Policy)
        .filter(Policy.policy_status == PolicyStatus.PENDING, Policy.is_deleted.is_(False), Policy.created_at <= cutoff)
        .all()
    )

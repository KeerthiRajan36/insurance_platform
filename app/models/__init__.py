# Import every model so Base.metadata is fully populated for create_all() / Alembic autogenerate.
from app.models.user import User, RefreshToken, UserRole
from app.models.customer import Customer
from app.models.plan import Plan, PlanType, PlanStatus
from app.models.policy import Policy, Beneficiary, PolicyStatus
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.claim import (
    Claim,
    ClaimType,
    ClaimStatus,
    ClaimDocument,
    DocumentType,
    VerificationStatus,
    ClaimAssessment,
    RecommendationType,
    Settlement,
    SettlementStatus,
)
from app.models.audit import AuditLog
from app.models.notification import Notification

__all__ = [
    "User", "RefreshToken", "UserRole",
    "Customer",
    "Plan", "PlanType", "PlanStatus",
    "Policy", "Beneficiary", "PolicyStatus",
    "Payment", "PaymentMethod", "PaymentStatus",
    "Claim", "ClaimType", "ClaimStatus",
    "ClaimDocument", "DocumentType", "VerificationStatus",
    "ClaimAssessment", "RecommendationType",
    "Settlement", "SettlementStatus",
    "AuditLog",
    "Notification",
]

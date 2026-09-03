import enum

from sqlalchemy import Boolean, Column, Date, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class PolicyStatus(str, enum.Enum):
    PENDING = "Pending"
    ACTIVE = "Active"
    EXPIRED = "Expired"
    CANCELLED = "Cancelled"
    SUSPENDED = "Suspended"


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, index=True)
    policy_number = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False, index=True)
    coverage_amount = Column(Float, nullable=False)
    premium_amount = Column(Float, nullable=False)
    policy_status = Column(Enum(PolicyStatus), nullable=False, default=PolicyStatus.PENDING, index=True)

    # Level 11 - renewal chain: points at the policy this one was renewed from
    renewed_from_policy_id = Column(Integer, ForeignKey("policies.id"), nullable=True)

    is_deleted = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    customer = relationship("Customer", back_populates="policies")
    plan = relationship("Plan", back_populates="policies")
    agent = relationship("User", foreign_keys=[agent_id])
    beneficiaries = relationship("Beneficiary", back_populates="policy", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="policy")
    claims = relationship("Claim", back_populates="policy")
    renewed_from = relationship("Policy", remote_side=[id])


class Beneficiary(Base):
    __tablename__ = "beneficiaries"

    id = Column(Integer, primary_key=True, index=True)
    policy_id = Column(Integer, ForeignKey("policies.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    # Named relationship_type (not `relationship`) to avoid clashing with sqlalchemy.orm.relationship
    relationship_type = Column(String(50), nullable=False)
    percentage = Column(Float, nullable=False)
    phone = Column(String(20), nullable=True)
    identification_number = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    policy = relationship("Policy", back_populates="beneficiaries")

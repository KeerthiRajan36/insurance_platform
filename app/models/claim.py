import enum

from sqlalchemy import Column, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class ClaimType(str, enum.Enum):
    LIFE = "Life"
    HEALTH = "Health"
    VEHICLE = "Vehicle"
    PROPERTY = "Property"
    TRAVEL = "Travel"


class ClaimStatus(str, enum.Enum):
    SUBMITTED = "Submitted"
    UNDER_REVIEW = "Under Review"
    DOCUMENTS_REQUIRED = "Documents Required"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    SETTLED = "Settled"


class Claim(Base):
    __tablename__ = "claims"

    id = Column(Integer, primary_key=True, index=True)
    claim_number = Column(String(50), unique=True, index=True, nullable=False)
    policy_id = Column(Integer, ForeignKey("policies.id"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    claim_type = Column(Enum(ClaimType), nullable=False)
    incident_date = Column(Date, nullable=False)
    claim_amount = Column(Float, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(Enum(ClaimStatus), nullable=False, default=ClaimStatus.SUBMITTED, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    policy = relationship("Policy", back_populates="claims")
    customer = relationship("Customer", back_populates="claims")
    documents = relationship("ClaimDocument", back_populates="claim", cascade="all, delete-orphan")
    assessment = relationship("ClaimAssessment", back_populates="claim", uselist=False, cascade="all, delete-orphan")
    settlement = relationship("Settlement", back_populates="claim", uselist=False, cascade="all, delete-orphan")


class DocumentType(str, enum.Enum):
    ID_PROOF = "ID Proof"
    INVOICE = "Invoice"
    MEDICAL_REPORT = "Medical Report"
    FIR = "FIR"
    REPAIR_ESTIMATE = "Repair Estimate"
    OTHER = "Other"


class VerificationStatus(str, enum.Enum):
    PENDING = "Pending"
    VERIFIED = "Verified"
    REJECTED = "Rejected"


class ClaimDocument(Base):
    __tablename__ = "claim_documents"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False, index=True)
    document_type = Column(Enum(DocumentType), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    verification_status = Column(Enum(VerificationStatus), nullable=False, default=VerificationStatus.PENDING, index=True)

    claim = relationship("Claim", back_populates="documents")


class RecommendationType(str, enum.Enum):
    APPROVE = "Approve"
    REJECT = "Reject"
    PARTIAL_APPROVE = "Partial Approve"


class ClaimAssessment(Base):
    __tablename__ = "claim_assessments"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), unique=True, nullable=False, index=True)
    assessor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    eligible_amount = Column(Float, nullable=False)
    assessment_notes = Column(Text, nullable=True)
    recommendation = Column(Enum(RecommendationType), nullable=False)
    assessed_at = Column(DateTime(timezone=True), server_default=func.now())

    claim = relationship("Claim", back_populates="assessment")
    assessor = relationship("User")


class SettlementStatus(str, enum.Enum):
    PENDING = "Pending"
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    FAILED = "Failed"


class Settlement(Base):
    __tablename__ = "settlements"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), unique=True, nullable=False, index=True)
    approved_amount = Column(Float, nullable=False)
    settlement_date = Column(DateTime(timezone=True), nullable=True)
    payment_reference = Column(String(100), unique=True, nullable=True)
    settlement_status = Column(Enum(SettlementStatus), nullable=False, default=SettlementStatus.PENDING, index=True)

    claim = relationship("Claim", back_populates="settlement")

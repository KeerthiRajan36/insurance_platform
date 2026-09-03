from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.claim import (
    ClaimStatus,
    ClaimType,
    DocumentType,
    RecommendationType,
    SettlementStatus,
    VerificationStatus,
)


class ClaimCreate(BaseModel):
    policy_id: int
    claim_type: ClaimType
    incident_date: date
    claim_amount: float
    description: Optional[str] = None

    @field_validator("claim_amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Claim amount must be greater than 0")
        return v


class ClaimUpdate(BaseModel):
    claim_amount: Optional[float] = None
    description: Optional[str] = None
    status: Optional[ClaimStatus] = None


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_number: str
    policy_id: int
    customer_id: int
    claim_type: ClaimType
    incident_date: date
    claim_amount: float
    description: Optional[str]
    status: ClaimStatus
    created_at: datetime


class ClaimRejectRequest(BaseModel):
    reason: Optional[str] = None


class ClaimDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    document_type: DocumentType
    file_name: str
    uploaded_at: datetime
    verification_status: VerificationStatus


class DocumentVerifyRequest(BaseModel):
    verification_status: VerificationStatus


class ClaimAssessmentCreate(BaseModel):
    eligible_amount: float
    assessment_notes: Optional[str] = None
    recommendation: RecommendationType


class ClaimAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    assessor_id: int
    eligible_amount: float
    assessment_notes: Optional[str]
    recommendation: RecommendationType
    assessed_at: datetime


class SettlementCreate(BaseModel):
    approved_amount: float

    @field_validator("approved_amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Approved amount must be greater than 0")
        return v


class SettlementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    approved_amount: float
    settlement_date: Optional[datetime]
    payment_reference: Optional[str]
    settlement_status: SettlementStatus

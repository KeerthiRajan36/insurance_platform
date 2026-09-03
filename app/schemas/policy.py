from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.policy import PolicyStatus


class PolicyCreate(BaseModel):
    customer_id: int
    plan_id: int
    agent_id: Optional[int] = None
    start_date: date


class PolicyUpdate(BaseModel):
    agent_id: Optional[int] = None
    end_date: Optional[date] = None
    policy_status: Optional[PolicyStatus] = None


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_number: str
    customer_id: int
    plan_id: int
    agent_id: Optional[int]
    start_date: date
    end_date: date
    coverage_amount: float
    premium_amount: float
    policy_status: PolicyStatus
    renewed_from_policy_id: Optional[int]
    created_at: datetime


class BeneficiaryCreate(BaseModel):
    name: str
    relationship_type: str
    percentage: float
    phone: Optional[str] = None
    identification_number: Optional[str] = None

    @field_validator("percentage")
    @classmethod
    def percentage_range(cls, v: float) -> float:
        if not (0 < v <= 100):
            raise ValueError("Percentage must be between 0 and 100")
        return v


class BeneficiaryUpdate(BaseModel):
    name: Optional[str] = None
    relationship_type: Optional[str] = None
    percentage: Optional[float] = None
    phone: Optional[str] = None
    identification_number: Optional[str] = None


class BeneficiaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_id: int
    name: str
    relationship_type: str
    percentage: float
    phone: Optional[str]
    identification_number: Optional[str]

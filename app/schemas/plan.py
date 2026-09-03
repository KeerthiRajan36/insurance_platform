from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.models.plan import PlanStatus, PlanType


class PlanBase(BaseModel):
    plan_name: str
    plan_type: PlanType
    description: Optional[str] = None
    coverage_amount: float
    premium_amount: float
    duration_years: int
    eligibility_age_min: int
    eligibility_age_max: int
    status: PlanStatus = PlanStatus.ACTIVE

    @field_validator("premium_amount")
    @classmethod
    def premium_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Premium must be greater than 0")
        return v

    @field_validator("duration_years")
    @classmethod
    def duration_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Duration must be at least 1 year")
        return v

    @model_validator(mode="after")
    def coverage_exceeds_premium(self):
        if self.coverage_amount <= self.premium_amount:
            raise ValueError("Coverage amount must be greater than premium amount")
        if self.eligibility_age_min > self.eligibility_age_max:
            raise ValueError("eligibility_age_min cannot exceed eligibility_age_max")
        return self


class PlanCreate(PlanBase):
    pass


class PlanUpdate(BaseModel):
    plan_name: Optional[str] = None
    description: Optional[str] = None
    coverage_amount: Optional[float] = None
    premium_amount: Optional[float] = None
    duration_years: Optional[int] = None
    eligibility_age_min: Optional[int] = None
    eligibility_age_max: Optional[int] = None
    status: Optional[PlanStatus] = None


class PlanOut(PlanBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime

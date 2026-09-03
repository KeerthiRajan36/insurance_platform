import enum

from sqlalchemy import Column, DateTime, Enum, Float, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class PlanType(str, enum.Enum):
    LIFE = "Life"
    HEALTH = "Health"
    VEHICLE = "Vehicle"
    PROPERTY = "Property"
    TRAVEL = "Travel"


class PlanStatus(str, enum.Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class Plan(Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    plan_name = Column(String(150), nullable=False)
    plan_type = Column(Enum(PlanType), nullable=False, index=True)
    description = Column(String(500), nullable=True)
    coverage_amount = Column(Float, nullable=False)
    premium_amount = Column(Float, nullable=False)
    duration_years = Column(Integer, nullable=False)
    eligibility_age_min = Column(Integer, nullable=False)
    eligibility_age_max = Column(Integer, nullable=False)
    status = Column(Enum(PlanStatus), nullable=False, default=PlanStatus.ACTIVE, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    policies = relationship("Policy", back_populates="plan")

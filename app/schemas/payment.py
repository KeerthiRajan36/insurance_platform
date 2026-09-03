from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.payment import PaymentMethod, PaymentStatus


class PaymentCreate(BaseModel):
    amount: float
    payment_method: PaymentMethod
    transaction_id: str
    # In real life this comes back from a payment gateway webhook. Exposed here so the
    # assignment's "failed payments should not activate a policy" rule can be exercised.
    payment_status: PaymentStatus = PaymentStatus.SUCCESS


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_id: int
    amount: float
    payment_date: datetime
    payment_method: PaymentMethod
    transaction_id: str
    payment_status: PaymentStatus

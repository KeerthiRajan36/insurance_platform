from datetime import date, timedelta
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.policy import Policy
from app.repositories.base import BaseRepository


class PolicyRepository(BaseRepository[Policy]):
    def __init__(self, db: Session):
        super().__init__(Policy, db)

    def get(self, id_: int) -> Optional[Policy]:
        return (
            self.db.query(Policy)
            .options(joinedload(Policy.customer), joinedload(Policy.plan), joinedload(Policy.beneficiaries))
            .filter(Policy.id == id_, Policy.is_deleted.is_(False))
            .first()
        )

    def get_by_policy_number(self, policy_number: str) -> Optional[Policy]:
        return self.db.query(Policy).filter(Policy.policy_number == policy_number).first()

    def get_renewal_of(self, policy_id: int) -> Optional[Policy]:
        return self.db.query(Policy).filter(Policy.renewed_from_policy_id == policy_id).first()

    def get_expiring(self, days: int = 30):
        today = date.today()
        horizon = today + timedelta(days=days)
        return (
            self.db.query(Policy)
            .options(joinedload(Policy.customer), joinedload(Policy.plan))
            .filter(Policy.is_deleted.is_(False))
            .filter(Policy.end_date >= today, Policy.end_date <= horizon)
            .order_by(Policy.end_date.asc())
            .all()
        )

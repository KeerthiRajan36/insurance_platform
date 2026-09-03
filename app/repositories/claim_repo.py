from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.claim import Claim
from app.repositories.base import BaseRepository


class ClaimRepository(BaseRepository[Claim]):
    def __init__(self, db: Session):
        super().__init__(Claim, db)

    def get(self, id_: int) -> Optional[Claim]:
        return (
            self.db.query(Claim)
            .options(
                joinedload(Claim.documents),
                joinedload(Claim.assessment),
                joinedload(Claim.settlement),
                joinedload(Claim.policy),
            )
            .filter(Claim.id == id_)
            .first()
        )

    def get_by_claim_number(self, claim_number: str) -> Optional[Claim]:
        return self.db.query(Claim).filter(Claim.claim_number == claim_number).first()

    def find_duplicate(self, policy_id: int, incident_date, claim_type) -> Optional[Claim]:
        from app.models.claim import ClaimStatus

        return (
            self.db.query(Claim)
            .filter(
                Claim.policy_id == policy_id,
                Claim.incident_date == incident_date,
                Claim.claim_type == claim_type,
                Claim.status != ClaimStatus.REJECTED,
            )
            .first()
        )

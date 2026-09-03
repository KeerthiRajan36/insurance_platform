from typing import Optional

from sqlalchemy.orm import Session

from app.models.claim import Settlement
from app.repositories.base import BaseRepository


class SettlementRepository(BaseRepository[Settlement]):
    def __init__(self, db: Session):
        super().__init__(Settlement, db)

    def get_by_claim_id(self, claim_id: int) -> Optional[Settlement]:
        return self.db.query(Settlement).filter(Settlement.claim_id == claim_id).first()

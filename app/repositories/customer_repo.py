from typing import Optional

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.repositories.base import BaseRepository


class CustomerRepository(BaseRepository[Customer]):
    def __init__(self, db: Session):
        super().__init__(Customer, db)

    def get_by_email(self, email: str) -> Optional[Customer]:
        return self.db.query(Customer).filter(Customer.email == email, Customer.is_deleted.is_(False)).first()

    def get_by_identification_number(self, id_number: str) -> Optional[Customer]:
        return (
            self.db.query(Customer)
            .filter(Customer.identification_number == id_number, Customer.is_deleted.is_(False))
            .first()
        )

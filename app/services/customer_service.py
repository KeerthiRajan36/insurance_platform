from sqlalchemy.orm import Session

from app.repositories.customer_repo import CustomerRepository
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.utils.audit import log_action
from app.utils.exceptions import ConflictException, NotFoundException
from app.utils.generators import calculate_age
from app.utils.pagination import offset_for


def create_customer(db: Session, data: CustomerCreate, current_user):
    repo = CustomerRepository(db)
    if repo.get_by_email(data.email):
        raise ConflictException("A customer with this email already exists")
    if repo.get_by_identification_number(data.identification_number):
        raise ConflictException("A customer with this identification number already exists")

    from datetime import date

    if calculate_age(data.date_of_birth, date.today()) < 0:
        raise ConflictException("Invalid date of birth")

    customer = repo.create(data.model_dump())
    log_action(db, current_user.id, "CREATE", "Customer", customer.id)
    return customer


def get_customer(db: Session, customer_id: int):
    repo = CustomerRepository(db)
    customer = repo.get(customer_id)
    if not customer:
        raise NotFoundException("Customer not found")
    return customer


def list_customers(db: Session, page: int, limit: int, search: str = None):
    repo = CustomerRepository(db)
    skip, limit = offset_for(page, limit)
    filters = []
    if search:
        from app.models.customer import Customer

        like = f"%{search}%"
        filters.append(Customer.full_name.ilike(like) | Customer.email.ilike(like))
    items, total = repo.get_multi(skip=skip, limit=limit, filters=filters)
    return items, total


def update_customer(db: Session, customer_id: int, data: CustomerUpdate, current_user):
    repo = CustomerRepository(db)
    customer = repo.get(customer_id)
    if not customer:
        raise NotFoundException("Customer not found")
    updated = repo.update(customer, data.model_dump(exclude_unset=True))
    log_action(db, current_user.id, "UPDATE", "Customer", customer_id)
    return updated

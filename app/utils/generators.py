import uuid


def generate_policy_number() -> str:
    return f"POL-{uuid.uuid4().hex[:10].upper()}"


def generate_claim_number() -> str:
    return f"CLM-{uuid.uuid4().hex[:10].upper()}"


def generate_settlement_reference() -> str:
    return f"STL-{uuid.uuid4().hex[:10].upper()}"


def calculate_age(date_of_birth, as_of_date) -> int:
    return as_of_date.year - date_of_birth.year - (
        (as_of_date.month, as_of_date.day) < (date_of_birth.month, date_of_birth.day)
    )

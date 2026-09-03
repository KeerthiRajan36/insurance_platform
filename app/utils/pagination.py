from math import ceil
from typing import Tuple


def paginate_meta(total: int, page: int, limit: int) -> dict:
    pages = ceil(total / limit) if limit else 0
    return {"total": total, "page": page, "limit": limit, "pages": pages}


def offset_for(page: int, limit: int) -> Tuple[int, int]:
    page = max(page, 1)
    limit = max(min(limit, 200), 1)
    return (page - 1) * limit, limit

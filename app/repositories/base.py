from typing import Generic, List, Optional, Tuple, Type, TypeVar

from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")


class BaseRepository(Generic[ModelType]):

    def __init__(self, model: Type[ModelType], db: Session):
        self.model = model
        self.db = db

    def get(self, id_: int) -> Optional[ModelType]:
        obj = self.db.get(self.model, id_)
        if obj is not None and getattr(obj, "is_deleted", False):
            return None
        return obj

    def get_multi(self, skip: int = 0, limit: int = 20, filters: Optional[list] = None, order_by=None) -> Tuple[List[ModelType], int]:
        query = self.db.query(self.model)
        if hasattr(self.model, "is_deleted"):
            query = query.filter(self.model.is_deleted.is_(False))
        if filters:
            for condition in filters:
                query = query.filter(condition)
        total = query.count()
        if order_by is not None:
            query = query.order_by(order_by)
        items = query.offset(skip).limit(limit).all()
        return items, total

    def create(self, obj_in: dict) -> ModelType:
        obj = self.model(**obj_in)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, db_obj: ModelType, obj_in: dict) -> ModelType:
        for field, value in obj_in.items():
            if value is not None:
                setattr(db_obj, field, value)
        self.db.commit()
        self.db.refresh(db_obj)
        return db_obj

    def soft_delete(self, db_obj: ModelType) -> ModelType:
        if hasattr(db_obj, "is_deleted"):
            db_obj.is_deleted = True
            self.db.commit()
        return db_obj

    def hard_delete(self, db_obj: ModelType) -> None:
        self.db.delete(db_obj)
        self.db.commit()

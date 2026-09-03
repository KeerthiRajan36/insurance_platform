import logging

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.notification import Notification

logger = logging.getLogger("insurance.notifications")


def _persist_notification(user_id, customer_id, event_type: str, message: str) -> None:
    """Runs in a BackgroundTask, so it opens its own short-lived DB session
    rather than reusing the request-scoped session, which may already be closed.
    """
    db: Session = SessionLocal()
    try:
        note = Notification(user_id=user_id, customer_id=customer_id, event_type=event_type, message=message)
        db.add(note)
        db.commit()
        # Stand-in for a real email/SMS provider integration (Level 14 bonus).
        logger.info("NOTIFICATION [%s] -> user=%s customer=%s: %s", event_type, user_id, customer_id, message)
    finally:
        db.close()


def notify(background_tasks: BackgroundTasks, event_type: str, message: str, user_id=None, customer_id=None) -> None:
    background_tasks.add_task(_persist_notification, user_id, customer_id, event_type, message)

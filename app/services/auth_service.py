from datetime import datetime, timedelta, timezone

from jose import JWTError
from sqlalchemy.orm import Session

from app.config import settings
from app.repositories.user_repo import UserRepository
from app.schemas.auth import ChangePasswordRequest, LoginRequest, Token, UserCreate
from app.utils.exceptions import BadRequestException, ConflictException, NotFoundException, UnauthorizedException
from app.utils.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password


def register_user(db: Session, data: UserCreate):
    repo = UserRepository(db)
    if repo.get_by_email(data.email):
        raise ConflictException("A user with this email already exists")

    user = repo.create(
        {
            "full_name": data.full_name,
            "email": data.email,
            "hashed_password": hash_password(data.password),
            "role": data.role,
            "is_active": True,
        }
    )
    return user


def _issue_tokens(db: Session, user_id: int) -> Token:
    repo = UserRepository(db)
    access_token = create_access_token(user_id)
    refresh_token = create_refresh_token(user_id)
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    repo.store_refresh_token(user_id, refresh_token, expires_at)
    return Token(access_token=access_token, refresh_token=refresh_token)


def login(db: Session, data: LoginRequest) -> Token:
    repo = UserRepository(db)
    user = repo.get_by_email(data.email)
    if not user or not verify_password(data.password, user.hashed_password):
        raise UnauthorizedException("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedException("This account has been deactivated")
    return _issue_tokens(db, user.id)


def refresh_access_token(db: Session, refresh_token: str) -> Token:
    repo = UserRepository(db)
    try:
        payload = decode_token(refresh_token)
        if payload.get("type") != "refresh":
            raise UnauthorizedException("Invalid token type - use a refresh token")
        user_id = int(payload.get("sub"))
    except (JWTError, ValueError, TypeError):
        raise UnauthorizedException("Invalid or expired refresh token")

    stored = repo.get_refresh_token(refresh_token)
    if not stored:
        raise UnauthorizedException("Refresh token has been revoked or is unknown")

    user = repo.get(user_id)
    if not user or not user.is_active:
        raise UnauthorizedException("User is inactive or no longer exists")

    # Rotate: revoke the old refresh token and issue a fresh pair.
    repo.revoke_refresh_token(stored)
    return _issue_tokens(db, user.id)


def change_password(db: Session, current_user, data: ChangePasswordRequest) -> None:
    if not verify_password(data.old_password, current_user.hashed_password):
        raise BadRequestException("Old password is incorrect")
    current_user.hashed_password = hash_password(data.new_password)
    db.commit()


def set_active_status(db: Session, user_id: int, is_active: bool):
    repo = UserRepository(db)
    user = repo.get(user_id)
    if not user:
        raise NotFoundException("User not found")
    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user

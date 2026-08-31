from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User, UserRole
from app.utils.exceptions import ForbiddenException, UnauthorizedException
from app.utils.security import decode_token

oauth2_scheme = HTTPBearer()


def get_current_user(credential: HTTPAuthorizationCredentials = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:

    try:
        token = credential.credentials
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise UnauthorizedException("Invalid token type - use an access token")
        user_id = int(payload.get("sub"))
    except (JWTError, ValueError, TypeError):
        raise UnauthorizedException("Could not validate credentials")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedException("User no longer exists")
    if not user.is_active:
        raise ForbiddenException("This account has been deactivated")
    return user


def require_roles(*roles: UserRole):

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            allowed = ", ".join(r.value for r in roles)
            raise ForbiddenException(f"This action requires one of the following roles: {allowed}")
        return current_user

    return role_checker

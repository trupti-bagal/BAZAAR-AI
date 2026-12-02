"""Authentication and authorization helpers.

- Password hashing with bcrypt
- JWT access token creation/decoding
- FastAPI dependencies: get_current_user, get_current_user_optional, require_role
- WebSocket authentication via the Sec-WebSocket-Protocol header (never a URL token)
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
import jwt
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

security = HTTPBearer(auto_error=False)

# bcrypt ignores bytes after the 72nd. Reject longer passwords instead of
# silently authenticating against only a prefix of the supplied value.
BCRYPT_MAX_PASSWORD_BYTES = 72


def validate_password_bytes(password: str) -> str:
    """Return a password only if bcrypt can hash it without truncation."""
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValueError(
            f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes when UTF-8 encoded"
        )
    if b"\x00" in raw:
        raise ValueError("Password must not contain null bytes")
    return password


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plain password against a bcrypt hash.

    Over-long passwords are rejected (never truncated to their first 72 bytes).
    """
    try:
        pwd_bytes = validate_password_bytes(plain_password).encode("utf-8")
    except ValueError:
        return False
    try:
        return bcrypt.checkpw(pwd_bytes, hashed_password.encode("utf-8"))
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hash a plain password with bcrypt, refusing values bcrypt would truncate."""
    pwd_bytes = validate_password_bytes(password).encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def websocket_bearer_token(headers: Any) -> Optional[str]:
    """Read a bearer token from Sec-WebSocket-Protocol, not from the URL.

    Expected handshake header: ``Sec-WebSocket-Protocol: bearer, <jwt>``.
    Both ``bearer`` and ``access_token`` are accepted as the protocol name.
    """
    protocol = headers.get("sec-websocket-protocol") or ""
    parts = [part.strip() for part in protocol.split(",") if part.strip()]
    for index, part in enumerate(parts[:-1]):
        if part.lower() in ("bearer", "access_token"):
            token = parts[index + 1].strip()
            return token or None
    if len(parts) == 1 and parts[0].lower().startswith("bearer "):
        return parts[0][7:].strip() or None
    return None


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT access token. Returns payload dict or None."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        return None


def get_current_user_optional(
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
):
    """Return the current user if a valid bearer token is supplied, else None."""
    if not auth or not auth.credentials:
        return None
    payload = decode_access_token(auth.credentials)
    if not payload:
        return None
    email: Optional[str] = payload.get("sub")
    if not email:
        return None
    from app.models.models import User

    user = db.query(User).filter(User.email == email).first()
    if user and not user.is_active:
        # An inactive account must not receive any authenticated privileges,
        # even on endpoints where authentication is optional.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user account"
        )
    return user


def get_current_user(user=Depends(get_current_user_optional)):
    """Require an authenticated, active user. Raises 401/403 otherwise."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user account"
        )
    return user


def require_role(allowed_roles: list):
    """Factory returning a dependency that requires one of the given roles."""

    def role_checker(current_user=Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied. Requires one of roles: "
                    f"{', '.join(allowed_roles)}"
                ),
            )
        return current_user

    return role_checker

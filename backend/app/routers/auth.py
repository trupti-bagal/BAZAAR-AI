"""Authentication router: register, login, current-user profile."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_user,
)
from app.models.models import Role, User
from app.schemas.schemas import UserCreate, UserLogin, UserResponse, Token
from app.services.notification_service import create_notification

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Register a customer or shopkeeper account. Admin accounts are never
    self-registered."""
    email = user_in.email.strip().lower()
    role = user_in.role.strip().lower()

    if role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be created through public registration.",
        )
    if role not in {"customer", "shopkeeper"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Role must be customer or shopkeeper for public registration.",
        )

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    role_row = db.query(Role).filter(Role.name == role).first()
    if not role_row:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Role reference data is unavailable. Please retry shortly.",
        )

    new_user = User(
        email=email,
        full_name=user_in.full_name.strip(),
        hashed_password=get_password_hash(user_in.password),
        role=role,
        role_id=role_row.id,
        phone=user_in.phone,
        is_active=True,
    )
    db.add(new_user)
    db.flush()
    create_notification(
        db,
        new_user.id,
        "Welcome to Bazaar AI",
        "Your account is ready. Explore nearby shops and start shopping.",
        type="account",
        related_entity="user",
        related_id=new_user.id,
    )
    db.commit()
    db.refresh(new_user)
    logger.info("Registered user id=%s role=%s", new_user.id, role)

    token = create_access_token(data={"sub": new_user.email, "role": new_user.role})
    return {"access_token": token, "token_type": "bearer", "user": new_user}


@router.post("/login", response_model=Token)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """Authenticate and return a JWT access token."""
    user = db.query(User).filter(User.email == credentials.email.strip().lower()).first()
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or inactive",
        )

    token = create_access_token(data={"sub": user.email, "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user

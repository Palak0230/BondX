from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    ROLE_PERMISSIONS,
    UnauthorizedError,
    UserRole,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.core.exceptions import EntityNotFoundError, InvalidFinancialInputError
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    RoleUpdateRequest,
    TokenResponse,
    UserResponse,
)

auth_router = APIRouter(prefix="/auth", tags=["Authentication & Authorization"])


def _serialize_user(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        permissions=ROLE_PERMISSIONS.get(user.role, []),
        created_at=user.created_at,
    )


@auth_router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email or "." not in normalized_email.split("@")[-1]:
        raise InvalidFinancialInputError("Please enter a valid email address.")

    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise InvalidFinancialInputError(f"An account with email '{normalized_email}' already exists.")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.requested_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=_serialize_user(user))


@auth_router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password.")
    if not user.is_active:
        raise UnauthorizedError("This account has been deactivated.")

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=_serialize_user(user))


@auth_router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@auth_router.get("/users", response_model=List[UserResponse])
def list_users(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    users = list(db.scalars(select(User).order_by(User.id)).all())
    return [_serialize_user(u) for u in users]


@auth_router.patch("/users/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    payload: RoleUpdateRequest,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise EntityNotFoundError(f"User id={user_id} not found.")
    if target.id == admin_user.id and payload.role != UserRole.ADMIN.value:
        raise InvalidFinancialInputError("Administrators cannot demote their own active admin session.")
    target.role = payload.role
    target.is_active = payload.is_active
    db.commit()
    db.refresh(target)
    return _serialize_user(target)

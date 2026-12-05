"""
Authentication (PBKDF2-HMAC-SHA256 password hashing + stateless HS256 JWT)
and Role-Based Access Control (RBAC) dependencies.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from enum import Enum
from typing import Callable, Dict, List

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BondXError
from app.database.session import get_db
from app.models.user import User


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    QUANT_ANALYST = "QUANT_ANALYST"
    VIEWER = "VIEWER"


ROLE_PERMISSIONS: Dict[str, List[str]] = {
    UserRole.ADMIN.value: [
        "bonds:read",
        "bonds:write",
        "bonds:delete",
        "pricing:execute",
        "analytics:execute",
        "simulation:execute",
        "market:write",
        "benchmarks:run",
        "users:manage",
    ],
    UserRole.QUANT_ANALYST.value: [
        "bonds:read",
        "bonds:write",
        "pricing:execute",
        "analytics:execute",
        "simulation:execute",
        "market:write",
    ],
    UserRole.VIEWER.value: [
        "bonds:read",
    ],
}


class UnauthorizedError(BondXError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(BondXError):
    status_code = 403
    error_code = "FORBIDDEN"


_bearer_scheme = HTTPBearer(auto_error=False)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def hash_password(password: str) -> str:
    """Hash password using PBKDF2-HMAC-SHA256 with a 16-byte cryptographic random salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256$120000${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_str, salt_hex, digest_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def create_access_token(user: User, expires_minutes: int | None = None) -> str:
    settings = get_settings()
    ttl_min = expires_minutes if expires_minutes is not None else settings.access_token_expire_minutes
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + ttl_min * 60,
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise UnauthorizedError("Invalid authentication token format.")
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise UnauthorizedError("Invalid token signature.")
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    except UnauthorizedError:
        raise
    except Exception as exc:
        raise UnauthorizedError("Malformed authentication token.") from exc

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or time.time() >= exp:
        raise UnauthorizedError("Authentication token has expired.")
    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication required. Please sign in.")
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")
    user = db.get(User, int(user_id))
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive or missing.")
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    allowed_set = {r.value for r in allowed_roles}

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise ForbiddenError(
                f"Role '{current_user.role}' is not authorized for this action. Required: {sorted(allowed_set)}."
            )
        return current_user

    return _dependency

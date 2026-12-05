from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    # Public registration allows VIEWER or QUANT_ANALYST; ADMIN must be provisioned by an existing ADMIN
    requested_role: Literal["VIEWER", "QUANT_ANALYST"] = "QUANT_ANALYST"


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    permissions: List[str] = []
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class RoleUpdateRequest(BaseModel):
    role: Literal["ADMIN", "QUANT_ANALYST", "VIEWER"]
    is_active: bool = True

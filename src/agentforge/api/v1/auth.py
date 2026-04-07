import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload, create_access_token
from agentforge.auth.password import hash_password, verify_password
from agentforge.db.models.user import User, UserRole

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, description="Minimum 8 characters")
    name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        name=payload.name,
        role=UserRole.VIEWER,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.id, user.role.value, user.tenant_id)
    return TokenResponse(access_token=token, role=user.role.value, user_id=str(user.id))


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")

    token = create_access_token(user.id, user.role.value, user.tenant_id)
    return TokenResponse(access_token=token, role=user.role.value, user_id=str(user.id))


# ─── Profile ─────────────────────────────────────────────────────────


class ProfileResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str
    is_active: bool


class ProfileUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


@router.get("/me", response_model=ProfileResponse)
async def get_profile(
    user: TokenPayload = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user.sub))
    u = result.scalar_one_or_none()
    if not u:
        raise HTTPException(404, "User not found")
    return ProfileResponse(
        id=str(u.id), email=u.email, name=u.name,
        role=u.role.value, is_active=u.is_active,
    )


@router.put("/me", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdate,
    user: TokenPayload = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user.sub))
    u = result.scalar_one_or_none()
    if not u:
        raise HTTPException(404, "User not found")
    if payload.name is not None:
        u.name = payload.name
    if payload.email is not None:
        u.email = payload.email
    await db.commit()
    await db.refresh(u)
    return ProfileResponse(
        id=str(u.id), email=u.email, name=u.name,
        role=u.role.value, is_active=u.is_active,
    )


@router.post("/me/password")
async def change_password(
    payload: PasswordChange,
    user: TokenPayload = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user.sub))
    u = result.scalar_one_or_none()
    if not u:
        raise HTTPException(404, "User not found")
    if not verify_password(payload.current_password, u.hashed_password):
        raise HTTPException(400, "Current password is incorrect")
    u.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return {"message": "Password updated"}

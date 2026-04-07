import datetime
from uuid import UUID

import jwt
from pydantic import BaseModel

from agentforge.config import settings

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 horas


class TokenPayload(BaseModel):
    sub: str  # user_id
    role: str
    tenant_id: str | None = None
    exp: datetime.datetime


def _get_jwt_secret() -> str:
    """JWT signing key: uses jwt_secret_key if set, otherwise falls back to encryption_key."""
    return settings.jwt_secret_key or settings.encryption_key


def create_access_token(user_id: UUID, role: str, tenant_id: UUID | None = None) -> str:
    expire = datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "tenant_id": str(tenant_id) if tenant_id else None,
        "exp": expire,
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=ALGORITHM)


def verify_token(token: str) -> TokenPayload:
    decoded = jwt.decode(token, _get_jwt_secret(), algorithms=[ALGORITHM])
    return TokenPayload(**decoded)

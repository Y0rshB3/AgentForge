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


def create_access_token(user_id: UUID, role: str, tenant_id: UUID | None = None) -> str:
    expire = datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "tenant_id": str(tenant_id) if tenant_id else None,
        "exp": expire,
    }
    return jwt.encode(payload, settings.encryption_key, algorithm=ALGORITHM)


def verify_token(token: str) -> TokenPayload:
    decoded = jwt.decode(token, settings.encryption_key, algorithms=[ALGORITHM])
    return TokenPayload(**decoded)

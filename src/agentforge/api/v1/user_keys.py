"""User API Keys vault — usuarios conectan sus propias keys de LLM."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload
from agentforge.db.models.user_api_key import UserApiKey
from agentforge.utils.crypto import decrypt_value, encrypt_value

router = APIRouter(prefix="/user/api-keys", tags=["user-keys"])


class KeyCreate(BaseModel):
    provider: str  # anthropic, openai, google
    key: str       # the actual API key
    label: str     # "Mi key de OpenAI"


class KeyResponse(BaseModel):
    id: UUID
    provider: str
    label: str
    is_active: bool
    key_preview: str  # sk-ant-...****
    model_config = {"from_attributes": True}


@router.get("/", response_model=list[KeyResponse])
async def list_keys(db: AsyncSession = Depends(get_db), user: TokenPayload = Depends(require_auth)):
    result = await db.execute(select(UserApiKey).where(UserApiKey.user_id == user.sub))
    keys = result.scalars().all()
    return [
        KeyResponse(
            id=k.id, provider=k.provider, label=k.label, is_active=k.is_active,
            key_preview=_mask_key(decrypt_value(k.encrypted_key)),
        )
        for k in keys
    ]


@router.post("/", response_model=KeyResponse, status_code=201)
async def add_key(payload: KeyCreate, db: AsyncSession = Depends(get_db), user: TokenPayload = Depends(require_auth)):
    key = UserApiKey(
        user_id=user.sub,
        provider=payload.provider,
        encrypted_key=encrypt_value(payload.key),
        label=payload.label,
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)
    return KeyResponse(
        id=key.id, provider=key.provider, label=key.label,
        is_active=key.is_active, key_preview=_mask_key(payload.key),
    )


@router.delete("/{key_id}", status_code=204)
async def delete_key(key_id: UUID, db: AsyncSession = Depends(get_db), user: TokenPayload = Depends(require_auth)):
    result = await db.execute(select(UserApiKey).where(UserApiKey.id == key_id, UserApiKey.user_id == user.sub))
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(404, "Key not found")
    await db.delete(key)
    await db.commit()


@router.post("/{key_id}/test")
async def test_key(key_id: UUID, db: AsyncSession = Depends(get_db), user: TokenPayload = Depends(require_auth)):
    """Prueba que una API key funcione haciendo una llamada mínima."""
    result = await db.execute(
        select(UserApiKey).where(UserApiKey.id == key_id, UserApiKey.user_id == user.sub)
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(404, "Key not found")

    api_key = decrypt_value(key.encrypted_key)
    try:
        import litellm

        test_model = (
            f"{key.provider}/claude-3-5-haiku-20241022"
            if key.provider == "anthropic"
            else f"{key.provider}/gpt-4o-mini"
        )
        await litellm.acompletion(
            model=test_model, messages=[{"role": "user", "content": "hi"}],
            max_tokens=5, api_key=api_key,
        )
        return {"status": "ok", "message": "Key is valid"}
    except Exception as e:
        return {"status": "error", "message": str(e)[:200]}


def _mask_key(key: str) -> str:
    if len(key) <= 8:
        return "****"
    return key[:8] + "..." + key[-4:]

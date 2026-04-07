"""Device-flow auth para el CLI.

Flujo:
1. CLI pide un código: POST /cli/auth/request → {code: "ABCD-1234", expires_in: 300}
2. CLI abre browser: dashboard.com/cli/authorize?code=ABCD-1234
3. Usuario (ya logueado en dashboard) aprueba
4. Dashboard hace: POST /cli/auth/approve {code, token}
5. CLI polling: GET /cli/auth/poll?code=ABCD-1234 → {status: "pending"} o {status: "approved", token: "..."}
"""

import secrets
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload

router = APIRouter(prefix="/cli/auth", tags=["cli-auth"])

# In-memory store (en producción sería Redis)
_pending_codes: dict[str, dict] = {}

CODE_TTL = 300  # 5 minutos


class AuthRequest(BaseModel):
    pass


class AuthApprove(BaseModel):
    code: str
    token: str
    user_id: str = ""
    role: str = ""


def _cleanup():
    """Limpia códigos expirados."""
    now = time.time()
    expired = [k for k, v in _pending_codes.items() if now - v["created_at"] > CODE_TTL]
    for k in expired:
        del _pending_codes[k]


@router.post("/request")
async def request_code():
    """CLI solicita un código de autorización."""
    _cleanup()
    code = f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    _pending_codes[code] = {
        "status": "pending",
        "token": None,
        "user_id": None,
        "role": None,
        "created_at": time.time(),
    }
    return {"code": code, "expires_in": CODE_TTL}


@router.get("/poll")
async def poll_code(code: str):
    """CLI hace polling para ver si el código fue aprobado."""
    _cleanup()
    entry = _pending_codes.get(code)
    if not entry:
        raise HTTPException(404, "Code not found or expired")

    if entry["status"] == "approved":
        # Limpiar después de entregar
        result = {
            "status": "approved",
            "token": entry["token"],
            "user_id": entry["user_id"],
            "role": entry["role"],
        }
        del _pending_codes[code]
        return result

    return {"status": "pending"}


@router.post("/approve")
async def approve_code(payload: AuthApprove, user: TokenPayload = Depends(require_auth)):
    """Dashboard aprueba un código de CLI. Requiere auth — solo un usuario logueado puede aprobar."""
    entry = _pending_codes.get(payload.code)
    if not entry:
        raise HTTPException(404, "Code not found or expired")
    if entry["status"] != "pending":
        raise HTTPException(409, "Code already used")

    entry["status"] = "approved"
    entry["token"] = payload.token
    entry["user_id"] = payload.user_id
    entry["role"] = payload.role
    return {"status": "approved"}


@router.get("/verify")
async def verify_code(code: str):
    """Dashboard verifica que el código existe y está pendiente."""
    _cleanup()
    entry = _pending_codes.get(code)
    if not entry:
        raise HTTPException(404, "Code not found or expired")
    return {"status": entry["status"], "expires_in": max(0, int(CODE_TTL - (time.time() - entry["created_at"])))}

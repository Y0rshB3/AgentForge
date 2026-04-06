import logging

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from agentforge.auth.jwt import TokenPayload, verify_token

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> TokenPayload | None:
    """Extrae y valida el token JWT. Retorna None si no hay token (endpoints públicos)."""
    if not credentials:
        return None
    try:
        return verify_token(credentials.credentials)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e


async def require_auth(
    user: TokenPayload | None = Depends(get_current_user),
) -> TokenPayload:
    """Requiere autenticación. Lanza 401 si no hay token válido."""
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return user


async def require_admin(user: TokenPayload = Depends(require_auth)) -> TokenPayload:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


async def require_lead_or_admin(user: TokenPayload = Depends(require_auth)) -> TokenPayload:
    if user.role not in ("admin", "lead"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lead or Admin access required")
    return user

"""OAuth endpoints para GitHub y Google.

Flujo:
1. CLI/Browser hace GET /auth/oauth/github → redirect a GitHub authorize
2. GitHub callback a /auth/oauth/github/callback con code
3. Backend intercambia code por access_token
4. Crea/busca usuario en DB
5. Genera JWT y redirige al CLI callback (localhost:9876) o al dashboard
"""

import logging
import urllib.parse as _urlparse

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from agentforge.auth.jwt import create_access_token
from agentforge.auth.password import hash_password
from agentforge.config import settings
from agentforge.db.engine import async_session
from agentforge.db.models.user import User, UserRole

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/oauth", tags=["oauth"])

# GitHub OAuth config (set in .env)
GITHUB_CLIENT_ID = ""
GITHUB_CLIENT_SECRET = ""

# Google OAuth config (set in .env)
GOOGLE_CLIENT_ID = ""
GOOGLE_CLIENT_SECRET = ""


@router.get("/github")
async def github_login(redirect_uri: str = ""):
    """Inicia el flujo OAuth con GitHub."""
    client_id = GITHUB_CLIENT_ID or getattr(settings, "github_client_id", "")
    if not client_id:
        raise HTTPException(400, "GitHub OAuth not configured (GITHUB_CLIENT_ID)")

    state = redirect_uri or "dashboard"
    url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={client_id}"
        f"&scope=user:email,repo"
        f"&state={state}"
    )
    return RedirectResponse(url)


@router.get("/github/callback")
async def github_callback(code: str, state: str = "dashboard"):
    """Callback de GitHub OAuth. Intercambia code por token."""
    client_id = GITHUB_CLIENT_ID or getattr(settings, "github_client_id", "")
    client_secret = GITHUB_CLIENT_SECRET or getattr(settings, "github_client_secret", "")

    # Intercambiar code por access_token
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://github.com/login/oauth/access_token",
            json={"client_id": client_id, "client_secret": client_secret, "code": code},
            headers={"Accept": "application/json"},
        )
        data = resp.json()
        gh_token = data.get("access_token")
        if not gh_token:
            raise HTTPException(400, f"GitHub OAuth failed: {data.get('error_description', 'Unknown error')}")

        # Obtener info del usuario
        resp = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {gh_token}"},
        )
        gh_user = resp.json()

        # Obtener email
        resp = await client.get(
            "https://api.github.com/user/emails",
            headers={"Authorization": f"Bearer {gh_token}"},
        )
        emails = resp.json()
        primary_email = next((e["email"] for e in emails if e.get("primary")), gh_user.get("email", ""))

    if not primary_email:
        raise HTTPException(400, "Could not get email from GitHub")

    # Crear o buscar usuario
    async with async_session() as db:
        result = await db.execute(select(User).where(User.email == primary_email))
        user = result.scalar_one_or_none()

        if not user:
            user = User(
                email=primary_email,
                name=gh_user.get("name") or gh_user.get("login", ""),
                hashed_password=hash_password(f"oauth-github-{gh_user.get('id', '')}"),
                role=UserRole.LEAD,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
            logger.info("Created user from GitHub OAuth: %s", primary_email)

        jwt_token = create_access_token(user.id, user.role.value, user.tenant_id)

    # Redirigir: validar redirect URI contra allowlist
    if state:
        parsed = _urlparse.urlparse(state)
        if parsed.hostname in ("localhost", "127.0.0.1") and parsed.scheme == "http":
            return RedirectResponse(f"{state}?token={jwt_token}")

    # Si no, redirigir al dashboard
    return RedirectResponse(f"/?token={jwt_token}")


@router.get("/google")
async def google_login(redirect_uri: str = ""):
    """Inicia el flujo OAuth con Google."""
    client_id = GOOGLE_CLIENT_ID or getattr(settings, "google_client_id", "")
    if not client_id:
        raise HTTPException(400, "Google OAuth not configured (GOOGLE_CLIENT_ID)")

    callback_url = f"{settings.api_base_url}/api/v1/auth/oauth/google/callback"
    state = redirect_uri or "dashboard"
    url = (
        f"https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={client_id}"
        f"&redirect_uri={callback_url}"
        f"&response_type=code"
        f"&scope=email%20profile"
        f"&state={state}"
    )
    return RedirectResponse(url)


@router.get("/google/callback")
async def google_callback(code: str, state: str = "dashboard"):
    """Callback de Google OAuth."""
    client_id = GOOGLE_CLIENT_ID or getattr(settings, "google_client_id", "")
    client_secret = GOOGLE_CLIENT_SECRET or getattr(settings, "google_client_secret", "")
    callback_url = f"{settings.api_base_url}/api/v1/auth/oauth/google/callback"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": callback_url,
                "grant_type": "authorization_code",
            },
        )
        tokens = resp.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(400, "Google OAuth failed")

        resp = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        userinfo = resp.json()

    email = userinfo.get("email", "")
    name = userinfo.get("name", "")

    if not email:
        raise HTTPException(400, "Could not get email from Google")

    async with async_session() as db:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            user = User(
                email=email,
                name=name,
                hashed_password=hash_password(f"oauth-google-{userinfo.get('id', '')}"),
                role=UserRole.LEAD,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

        jwt_token = create_access_token(user.id, user.role.value, user.tenant_id)

    if state:
        parsed = _urlparse.urlparse(state)
        if parsed.hostname in ("localhost", "127.0.0.1") and parsed.scheme == "http":
            return RedirectResponse(f"{state}?token={jwt_token}")

    return RedirectResponse(f"/?token={jwt_token}")

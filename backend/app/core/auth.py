"""Clerk JWT authentication verification and resource ownership helpers."""

from __future__ import annotations

import base64
import threading
import uuid
from dataclasses import dataclass
from typing import Any, Literal

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.session import get_session_factory
from app.models.project import Project
from app.models.user import User

_jwks_lock = threading.Lock()
_jwks_clients: dict[str, jwt.PyJWKClient] = {}


@dataclass(slots=True)
class AuthenticatedActor:
    """Resolved request identity used for ownership and audit attribution."""

    user_id: uuid.UUID | None = None
    clerk_user_id: str | None = None
    email: str | None = None
    role: str = "engineer"
    auth_mode: Literal["clerk_jwt", "preview", "anonymous"] = "anonymous"

    @property
    def is_authenticated(self) -> bool:
        return self.user_id is not None and self.auth_mode == "clerk_jwt"

    @property
    def is_admin(self) -> bool:
        return self.role.strip().lower() == "admin"


def derive_clerk_issuer_from_publishable_key(publishable_key: str) -> str | None:
    """Extract https://<clerk-domain> issuer URL from pk_test_/pk_live_ key."""
    trimmed = (publishable_key or "").strip()
    if not (trimmed.startswith("pk_test_") or trimmed.startswith("pk_live_")):
        return None
    parts = trimmed.split("_")
    if len(parts) != 3 or not parts[2]:
        return None
    b64_payload = parts[2]
    padded = b64_payload + "=" * ((4 - len(b64_payload) % 4) % 4)
    try:
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    except Exception:
        return None
    if not decoded.endswith("$"):
        return None
    host = decoded[:-1].strip()
    if not host or "." not in host:
        return None
    return f"https://{host}"


def resolve_clerk_jwks_and_issuer(settings: Settings) -> tuple[str | None, str | None]:
    """Return configured (jwks_url, issuer) from explicit env vars or publishable key."""
    issuer = settings.CLERK_JWT_ISSUER.strip().rstrip("/") or None
    if issuer is None and settings.CLERK_PUBLISHABLE_KEY:
        issuer = derive_clerk_issuer_from_publishable_key(settings.CLERK_PUBLISHABLE_KEY)
    jwks_url = settings.CLERK_JWKS_URL.strip() or None
    if jwks_url is None and issuer is not None:
        jwks_url = f"{issuer}/.well-known/jwks.json"
    return jwks_url, issuer


def _get_jwk_client(jwks_url: str) -> jwt.PyJWKClient:
    with _jwks_lock:
        client = _jwks_clients.get(jwks_url)
        if client is None:
            client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
            _jwks_clients[jwks_url] = client
        return client


def verify_clerk_jwt(
    token: str,
    settings: Settings,
    *,
    public_key_override: Any | None = None,
) -> dict[str, Any]:
    """Verify a Clerk RS256 session JWT and return its decoded claims."""
    jwks_url, expected_issuer = resolve_clerk_jwks_and_issuer(settings)
    try:
        if public_key_override is not None:
            signing_key = public_key_override
        else:
            if not jwks_url:
                raise UnauthorizedError(
                    "Clerk JWT verification is not configured on the backend. "
                    "Set CLERK_JWKS_URL or CLERK_PUBLISHABLE_KEY."
                )
            jwk_client = _get_jwk_client(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token).key

        decode_kwargs: dict[str, Any] = {
            "algorithms": ["RS256"],
            "options": {"verify_aud": False, "require": ["sub", "exp"]},
        }
        if expected_issuer:
            decode_kwargs["issuer"] = expected_issuer
        claims = jwt.decode(token, signing_key, **decode_kwargs)
        if not isinstance(claims, dict) or not claims.get("sub"):
            raise UnauthorizedError("Token is missing required 'sub' subject claim.")
        return claims
    except UnauthorizedError:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Clerk authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError(
            "Invalid Clerk authentication token.",
            details={"reason": str(exc)},
        ) from exc
    except Exception as exc:
        raise UnauthorizedError(
            "Unable to verify Clerk authentication token.",
            details={"reason": str(exc)},
        ) from exc


def resolve_or_provision_user(db: Session, claims: dict[str, Any]) -> User:
    """Look up or create a User row matching the verified Clerk JWT subject."""
    clerk_user_id = str(claims["sub"]).strip()
    user = db.scalar(select(User).where(User.clerk_user_id == clerk_user_id))
    claim_email = (
        claims.get("email")
        or claims.get("email_address")
        or f"{clerk_user_id}@users.clerk.local"
    )
    claim_name = claims.get("name") or claims.get("full_name")
    public_meta = claims.get("public_metadata")
    claim_role = "engineer"
    if isinstance(public_meta, dict) and isinstance(public_meta.get("role"), str):
        claim_role = public_meta["role"].strip().lower()[:50] or "engineer"
    elif isinstance(claims.get("role"), str):
        claim_role = str(claims["role"]).strip().lower()[:50] or "engineer"

    if user is None:
        existing_by_email = db.scalar(select(User).where(User.email == str(claim_email)))
        if existing_by_email is not None:
            existing_by_email.clerk_user_id = clerk_user_id
            if claim_name and not existing_by_email.full_name:
                existing_by_email.full_name = str(claim_name)[:200]
            db.flush()
            return existing_by_email

        user = User(
            clerk_user_id=clerk_user_id,
            email=str(claim_email)[:255],
            full_name=str(claim_name)[:200] if claim_name else None,
            role=claim_role,
            is_active=True,
        )
        db.add(user)
        db.flush()
        return user

    if not user.is_active:
        raise ForbiddenError("User account is disabled.")
    return user


def get_current_actor(
    authorization: str | None = Header(default=None, alias="Authorization"),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedActor:
    """Resolve authenticated Clerk JWT actor when provided, or preview actor when optional."""
    bearer_token: str | None = None
    if authorization and authorization.strip():
        parts = authorization.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise UnauthorizedError("Authorization header must use Bearer <token> format.")
        bearer_token = parts[1].strip()

    if bearer_token is None:
        if settings.CLERK_AUTH_REQUIRED:
            raise UnauthorizedError("Bearer authentication token is required.")
        return AuthenticatedActor(auth_mode="preview")

    claims = verify_clerk_jwt(bearer_token, settings)
    factory = get_session_factory(settings)
    if factory is None:
        return AuthenticatedActor(
            clerk_user_id=str(claims["sub"]),
            email=claims.get("email"),
            role=str(claims.get("role") or "engineer"),
            auth_mode="clerk_jwt",
        )

    with factory() as db:
        user = resolve_or_provision_user(db, claims)
        db.commit()
        return AuthenticatedActor(
            user_id=user.id,
            clerk_user_id=user.clerk_user_id,
            email=user.email,
            role=user.role,
            auth_mode="clerk_jwt",
        )


def require_authenticated_actor(
    actor: AuthenticatedActor = Depends(get_current_actor),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedActor:
    """Require verified authentication when CLERK_AUTH_REQUIRED=true."""
    if settings.CLERK_AUTH_REQUIRED and not actor.is_authenticated:
        raise UnauthorizedError("Valid Clerk authentication token is required.")
    return actor


def assert_project_access(
    db: Session,
    actor: AuthenticatedActor,
    project_id: uuid.UUID | None,
) -> None:
    """Ensure the active actor can access a project (unowned or owned by the actor)."""
    if project_id is None:
        return
    project = db.get(Project, project_id)
    if project is None:
        return
    if project.owner_id is None:
        return
    if actor.is_admin:
        return
    if actor.user_id is None or project.owner_id != actor.user_id:
        raise ForbiddenError(
            "You do not have permission to access geographical data for this project.",
            details={"project_id": str(project_id)},
        )

"""Identidade local. Assina e confere HMAC. Não é OIDC nem IdP externo."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from app.domain.models import Principal

HOLD_EXTERNAL_IDP = True
LOCAL_ISSUER = "agents-cko-local"


def token_secret() -> bytes:
    raw = os.getenv("AGCKO_TOKEN_SECRET", "")
    if raw:
        return raw.encode()
    if os.getenv("AGCKO_ENV", "local") == "local":
        return b"local-candidate"
    raise RuntimeError("AGCKO_TOKEN_SECRET ausente")


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def issue_token(subject: str, tenant_id: str, roles: list[str], ttl: int = 3600, audience: str = "agents-cko") -> tuple[str, dict]:
    now = int(time.time())
    claims = {
        "sub": subject,
        "tid": tenant_id,
        "roles": roles,
        "aud": audience,
        "iss": LOCAL_ISSUER,
        "iat": now,
        "exp": now + ttl,
        "jti": str(uuid.uuid4()),
    }
    body = _b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
    sig = _b64(hmac.new(token_secret(), body.encode(), hashlib.sha256).digest())
    return f"v1.{body}.{sig}", claims


def bearer(subject: str, tenant_id: str, roles: list[str], ttl: int = 86400 * 365) -> str:
    token, _claims = issue_token(subject, tenant_id, roles, ttl=ttl)
    return "Bearer " + token


class IdentityAdapter:
    def __init__(self, expected_audience: str = "agents-cko") -> None:
        self.expected_audience = expected_audience

    def authenticate(self, authorization: str | None, now: int | None = None, revoked=None) -> Principal | None:
        if now is None:
            now = int(time.time())
        if not authorization or not authorization.startswith("Bearer "):
            return None
        token = authorization[7:]
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != "v1" or not parts[1] or not parts[2]:
            return None
        expected = _b64(hmac.new(token_secret(), parts[1].encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, parts[2]):
            return None
        try:
            claims = json.loads(_unb64(parts[1]))
            exp = int(claims["exp"])
        except (ValueError, KeyError, json.JSONDecodeError):
            return None
        if claims.get("iss") != LOCAL_ISSUER or claims.get("aud") != self.expected_audience:
            return None
        if exp <= now or not claims.get("sub") or not claims.get("tid") or not claims.get("jti"):
            return None
        if revoked and revoked(claims["jti"]):
            return None
        roles = claims.get("roles") or []
        if not isinstance(roles, list):
            return None
        return Principal(claims["sub"], claims["tid"], frozenset(role for role in roles if role), token_valid=True)

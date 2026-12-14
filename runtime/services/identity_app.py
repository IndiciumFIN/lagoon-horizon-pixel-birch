"""Serviço de identidade. Único ponto que assina e confere o token."""
import os
from pathlib import Path
import psycopg
from fastapi import FastAPI
from pydantic import BaseModel, Field
from app.auth.identity import IdentityAdapter, issue_token
from app.config import Settings

app = FastAPI(title="identity")
adapter = IdentityAdapter(Settings.from_env().oidc_audience)


class IntrospectIn(BaseModel):
    authorization: str | None = None


class IssueIn(BaseModel):
    subject: str = Field(min_length=1, max_length=80)
    tenant_id: str = Field(min_length=1, max_length=80)
    roles: list[str] = Field(min_length=1)


class RevokeIn(BaseModel):
    jti: str = Field(min_length=1, max_length=80)


class RevocationLog:
    def __init__(self) -> None:
        self.memory: set[str] = set()
        self.conn = None
        url = os.getenv("AGCKO_DATABASE_URL", "")
        if not url:
            return
        script = os.getenv("AGCKO_MIGRATION", "")
        admin = psycopg.connect(url, autocommit=True, prepare_threshold=None)
        try:
            if script:
                admin.pgconn.exec_(Path(script).read_text().encode())
                admin.pgconn.consume_input()
        finally:
            admin.close()
        self.conn = psycopg.connect(url, autocommit=True, prepare_threshold=None)
        self.conn.execute("DEALLOCATE ALL")
        self.conn.execute("SET ROLE agcko_app")

    def revoke(self, jti: str) -> None:
        self.memory.add(jti)
        if self.conn:
            self.conn.execute(
                "INSERT INTO app.revocations (jti) VALUES (%s) ON CONFLICT DO NOTHING",
                (jti,),
            )

    def contains(self, jti: str) -> bool:
        if jti in self.memory:
            return True
        if not self.conn:
            return False
        return self.conn.execute("SELECT 1 FROM app.revocations WHERE jti = %s", (jti,)).fetchone() is not None


revocations = RevocationLog()


@app.get("/health")
def health():
    url = os.getenv("AGCKO_DATABASE_URL")
    return {
        "service": "identity",
        "status": "live",
        "idp": "local-hmac",
        "owns": ["token", "roles", "revocation"],
        "store": "postgres" if url else "memory",
        "session_role": "agcko_app" if url else "memory",
    }


@app.post("/tokens")
def issue(body: IssueIn):
    token, claims = issue_token(body.subject, body.tenant_id, body.roles)
    return {"token": token, "jti": claims["jti"], "exp": claims["exp"], "issuer": "agents-cko-local"}


@app.post("/revoke")
def revoke(body: RevokeIn):
    revocations.revoke(body.jti)
    return {"revoked": True}


@app.post("/introspect")
def introspect(body: IntrospectIn):
    principal = adapter.authenticate(body.authorization, revoked=revocations.contains)
    if not principal:
        return {"ok": False}
    return {
        "ok": True,
        "subject": principal.subject,
        "tenant_id": principal.tenant_id,
        "roles": sorted(principal.roles),
    }

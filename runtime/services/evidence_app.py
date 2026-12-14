"""Serviço de evidência. Só este processo guarda evidências."""
import hashlib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from app.domain.models import Evidence, new_id
from app.persistence.factory import open_store

app = FastAPI(title="evidence")
store = open_store()


class EvidenceIn(BaseModel):
    tenant_id: str
    run_id: str
    kind: str
    payload: dict


def _ctx(request: Request):
    tenant = request.headers.get("x-tenant-id", "")
    subject = request.headers.get("x-subject", "")
    if not tenant or not subject:
        return None
    return tenant


@app.get("/health")
def health():
    return {"service": "evidence", "status": "live", "owns": ["evidence"], "store": "postgres" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory", "session_role": "agcko_app" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory"}


@app.post("/records")
def add_record(body: EvidenceIn, request: Request):
    if request.headers.get("x-internal-caller") != "execution":
        return JSONResponse(status_code=403, content={"code": "FORBIDDEN", "message": "somente a execução registra evidência"})
    digest = hashlib.sha256(str(body.payload).encode()).hexdigest()
    item = Evidence(new_id(), body.tenant_id, body.run_id, body.kind, digest, body.payload)
    store.add_evidence(item)
    return {"id": item.evidence_id, "digest": item.digest}


@app.get("/records")
def list_records(request: Request, run_id: str, limit: int = 20, cursor: str | None = None):
    tenant = _ctx(request)
    if not tenant:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    try:
        items, next_cursor = store.list_evidence(tenant, run_id, limit, cursor)
    except ValueError:
        return JSONResponse(status_code=400, content={"code": "INVALID_CURSOR", "message": "cursor inválido"})
    return {
        "items": [{"id": e.evidence_id, "digest": e.digest, "kind": e.kind} for e in items],
        "next_cursor": next_cursor,
        "correlation_id": request.headers.get("x-correlation-id", ""),
    }

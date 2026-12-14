"""Serviço de aprovação humana. Decisão imutável e segregada."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from app.domain.models import Approval, new_id
from app.persistence.factory import open_store
from app.audit.trail import AuditTrail

app = FastAPI(title="approvals")
store = open_store()
audit = AuditTrail()


class ApprovalIn(BaseModel):
    subject_ref: str
    digest: str


class DecisionIn(BaseModel):
    digest: str
    decision: str
    reason: str = Field(min_length=1)


def _ctx(request: Request):
    tenant = request.headers.get("x-tenant-id", "")
    subject = request.headers.get("x-subject", "")
    roles = set(filter(None, request.headers.get("x-roles", "").split(",")))
    if not tenant or not subject:
        return None
    return tenant, subject, roles


@app.get("/health")
def health():
    return {"service": "approvals", "status": "live", "owns": ["approvals"], "store": "postgres" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory", "session_role": "agcko_app" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory"}


@app.post("/approvals")
def open_approval(body: ApprovalIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    tenant, subject, _roles = ctx
    item = Approval(new_id(), tenant, subject, body.subject_ref, body.digest)
    store.add_approval(item)
    return {"id": item.approval_id, "state": item.state, "correlation_id": request.headers.get("x-correlation-id", "")}


@app.post("/approvals/{approval_id}/decision")
def decide(approval_id: str, body: DecisionIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    tenant, subject, roles = ctx
    item = store.get_approval(tenant, approval_id)
    if not item:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    if "reviewer" not in roles:
        return JSONResponse(status_code=403, content={"code": "FORBIDDEN", "message": "revisor independente exigido"})
    if subject == item.requester:
        return JSONResponse(status_code=403, content={"code": "FORBIDDEN", "message": "o solicitante não aprova o próprio pedido"})
    if body.decision not in ("approve", "reject"):
        return JSONResponse(status_code=400, content={"code": "INVALID_INPUT", "message": "decisão inválida"})
    if body.digest != item.digest:
        return JSONResponse(status_code=409, content={"code": "DIGEST_MISMATCH", "message": "digest não confere com o pedido"})
    if item.state != "PENDING":
        return JSONResponse(status_code=409, content={"code": "ALREADY_DECIDED", "message": "decisão já registrada"})
    item.state = "APPROVED" if body.decision == "approve" else "REJECTED"
    item.decision = body.decision
    item.reason = body.reason
    store.save_approval(item)
    audit.record(tenant, item.approval_id, "approval.decided", {"id": item.approval_id, "decision": item.decision})
    return {"id": item.approval_id, "state": item.state, "correlation_id": request.headers.get("x-correlation-id", "")}

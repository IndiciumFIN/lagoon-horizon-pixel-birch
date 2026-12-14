"""Serviço de execução. Dono de runs, fila, kernel e leitura local."""
import hashlib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from app.domain.models import Run, new_id
from app.persistence.factory import open_store
from app.kernel.gate import Kernel, EffectRequest
from app.kernel.sandbox import SandboxDenied, isolated_read
from app.policy.evaluator import PolicyEvaluator
from app.orchestration.queue import DurableQueue
from app.knowledge.registry import KnowledgeRegistry, Source
from app.audit.trail import AuditTrail
from services.channel import Channel
from services.evidence_app import app as evidence_app

app = FastAPI(title="execution")
store = open_store()
kernel = Kernel()
policy = PolicyEvaluator()
queue = DurableQueue()
knowledge = KnowledgeRegistry()
audit = AuditTrail()
evidence = Channel("EVIDENCE", evidence_app)
knowledge.register(Source("src-local", "tenant-a", "Fonte local autorizada", "AUTHORIZED_READ", "INTERNAL", 3600))


class RunIn(BaseModel):
    agent_version: str
    task: str
    idempotency_key: str


class CancelIn(BaseModel):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=1)


def _ctx(request: Request):
    tenant = request.headers.get("x-tenant-id", "")
    subject = request.headers.get("x-subject", "")
    if not tenant or not subject:
        return None
    return tenant, subject


def _cid(request: Request) -> str:
    return request.headers.get("x-correlation-id", "")


@app.get("/health")
def health():
    return {"service": "execution", "status": "live", "owns": ["runs", "queue", "kernel"], "store": "postgres" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory", "session_role": "agcko_app" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory", "sandbox": "user+pid+net+chroot+seccomp"}


@app.post("/runs", status_code=202)
def create_run(body: RunIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    tenant, _subject = ctx
    digest = hashlib.sha256(body.task.encode()).hexdigest()
    run = Run(new_id(), tenant, body.agent_version, body.task, body.idempotency_key, digest)
    try:
        stored = store.add_run(run)
    except ValueError:
        return JSONResponse(status_code=409, content={"code": "IDEMPOTENCY_CONFLICT", "message": "chave reutilizada com corpo diferente"})
    if stored.run_id == run.run_id:
        decision = policy.evaluate("AGCKO-AGT-003", "read", tenant)
        queue.enqueue(stored)
        queue.transition(stored.run_id, "VALIDATED" if decision.allow else "DENY")
        audit.record(tenant, stored.run_id, "run.accepted", {"run_id": stored.run_id, "policy": decision.reason})
    return {"run_id": stored.run_id, "state": stored.state, "version": stored.version, "correlation_id": _cid(request)}


@app.get("/runs/{run_id}")
def get_run(run_id: str, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    run = store.get_run(ctx[0], run_id)
    if not run:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    return {
        "run_id": run.run_id,
        "state": run.state,
        "version": run.version,
        "result": run.result,
        "correlation_id": _cid(request),
    }


@app.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, body: CancelIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    try:
        run = store.cancel_run(ctx[0], run_id, body.expected_version)
    except KeyError:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    except ValueError as exc:
        code = str(exc)
        if code == "VERSION_CONFLICT":
            return JSONResponse(status_code=409, content={"code": "VERSION_CONFLICT", "message": "versão esperada não confere"})
        return JSONResponse(status_code=409, content={"code": "NOT_CANCELLABLE", "message": "execução não pode ser cancelada"})
    audit.record(ctx[0], run.run_id, "run.cancelled", {"run_id": run.run_id, "reason": body.reason})
    return {"run_id": run.run_id, "state": run.state, "version": run.version, "correlation_id": _cid(request)}


@app.post("/runs/{run_id}/execute")
def execute_run(run_id: str, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    tenant, subject = ctx
    run = store.get_run(tenant, run_id)
    if not run:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    if run.state in ("CANCELLED", "COMPLETED", "DENY", "FAILED"):
        return JSONResponse(status_code=409, content={"code": "INVALID_STATE", "message": "execução não pode continuar"})
    decision = policy.evaluate("AGCKO-AGT-003", "read", tenant)
    source = knowledge.retrieve(tenant, "src-local")
    effect = EffectRequest(tenant, "read", "local.read", decision.allow, source is not None, False, True)
    allowed, reason = kernel.authorize_effect(effect)
    if not allowed:
        if run.state == "VALIDATED":
            queue.transition(run.run_id, "DENY")
        run.state = "DENY"
        store.save_run(run)
        audit.record(tenant, run.run_id, "run.denied", {"run_id": run.run_id, "reason": reason})
        return {"run_id": run.run_id, "state": "DENY", "reason": reason, "correlation_id": _cid(request)}
    if run.state == "VALIDATED":
        queue.transition(run.run_id, "RECORDED")
        queue.transition(run.run_id, "RUNNING")
    try:
        result = isolated_read(source.title if source else "none")
    except SandboxDenied as exc:
        if run.state == "VALIDATED":
            queue.transition(run.run_id, "DENY")
        run.state = "DENY"
        store.save_run(run)
        audit.record(tenant, run.run_id, "run.denied", {"run_id": run.run_id, "reason": exc.reason})
        return {"run_id": run.run_id, "state": "DENY", "reason": exc.reason, "correlation_id": _cid(request)}
    run.result = result
    run.state = "COMPLETED"
    if hasattr(store, "save_run_with_outbox"):
        store.save_run_with_outbox(run, "evidence.requested", result)
    else:
        store.save_run(run)
    status, recorded = evidence.request(
        "POST",
        "/records",
        json={"tenant_id": tenant, "run_id": run.run_id, "kind": "read.result", "payload": result},
        headers={"x-internal-caller": "execution", "x-tenant-id": tenant, "x-subject": subject},
    )
    if status >= 400:
        run.state = "FAILED"
        store.save_run(run)
        return JSONResponse(status_code=502, content={"code": "EVIDENCE_UNAVAILABLE", "message": "evidência não registrada"})
    if hasattr(store, "mark_outbox"):
        store.mark_outbox(tenant, f"{run.run_id}:evidence.requested")
    audit.record(tenant, run.run_id, "run.completed", {"run_id": run.run_id, "digest": recorded.get("digest")})
    return {
        "run_id": run.run_id,
        "state": run.state,
        "result": result,
        "evidence_id": recorded.get("id"),
        "correlation_id": _cid(request),
    }

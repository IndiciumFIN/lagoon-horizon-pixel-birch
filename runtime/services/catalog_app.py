"""Serviço de catálogo. Dono de projetos e versões de agente."""
import hashlib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from app.domain.models import Project, AgentVersion, new_id
from app.persistence.factory import open_store
from app.audit.trail import AuditTrail

app = FastAPI(title="catalog")
store = open_store()
audit = AuditTrail()


class ProjectIn(BaseModel):
    name: str
    classification: str
    purpose: str


class ProjectPatch(BaseModel):
    expected_version: int
    name: str | None = None
    purpose: str | None = None
    state: str | None = None


class AgentIn(BaseModel):
    spec: str = Field(min_length=1)


class VersionIn(BaseModel):
    spec: str
    expected_version: int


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
    return {"service": "catalog", "status": "live", "owns": ["projects", "agents"], "store": "postgres" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory", "session_role": "agcko_app" if __import__("os").getenv("AGCKO_DATABASE_URL") else "memory"}


@app.post("/projects")
def create_project(body: ProjectIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    tenant, _subject = ctx
    key = request.headers.get("idempotency-key")
    import json
    digest = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    try:
        replay = store.begin_write(tenant, "project.create", key, digest)
    except ValueError:
        return JSONResponse(status_code=409, content={"code": "IDEMPOTENCY_CONFLICT", "message": "chave reutilizada com corpo diferente"})
    if replay:
        return replay
    project = Project(new_id(), tenant, body.name, body.classification, body.purpose)
    store.add_project(project)
    audit.record(tenant, project.project_id, "project.created", {"project_id": project.project_id})
    response = {
        "id": project.project_id,
        "version": project.version,
        "state": project.state,
        "representation_version": "v1",
        "correlation_id": _cid(request),
    }
    store.commit_write(tenant, "project.create", key, digest, response)
    return response


@app.get("/projects")
def list_projects(request: Request, limit: int = 20, cursor: str | None = None):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    try:
        page, next_cursor = store.list_projects(ctx[0], limit, cursor)
    except ValueError:
        return JSONResponse(status_code=400, content={"code": "INVALID_CURSOR", "message": "cursor inválido"})
    return {
        "items": [{"id": p.project_id, "name": p.name, "state": p.state, "version": p.version} for p in page],
        "next_cursor": next_cursor,
        "representation_version": "v1",
        "correlation_id": _cid(request),
    }


@app.get("/projects/{project_id}")
def get_project(project_id: str, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    project = store.get_project(ctx[0], project_id)
    if not project:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    return {
        "id": project.project_id,
        "name": project.name,
        "state": project.state,
        "version": project.version,
        "tenant_id": project.tenant_id,
        "representation_version": "v1",
        "correlation_id": _cid(request),
    }


@app.patch("/projects/{project_id}")
def patch_project(project_id: str, body: ProjectPatch, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    try:
        project = store.update_project(
            ctx[0], project_id, body.expected_version, name=body.name, purpose=body.purpose, state=body.state,
        )
    except KeyError:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    except ValueError:
        return JSONResponse(status_code=409, content={"code": "VERSION_CONFLICT", "message": "versão esperada não confere"})
    return {
        "id": project.project_id,
        "version": project.version,
        "state": project.state,
        "name": project.name,
        "correlation_id": _cid(request),
    }


@app.post("/projects/{project_id}/agents")
def create_agent(project_id: str, body: AgentIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    project = store.get_project(ctx[0], project_id)
    if not project:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    digest = hashlib.sha256(body.spec.encode()).hexdigest()
    agent = AgentVersion(new_id(), "1", ctx[0], project_id, digest)
    store.add_agent(agent)
    audit.record(ctx[0], agent.agent_id, "agent.versioned", {"agent_id": agent.agent_id, "digest": digest})
    return {
        "agent_id": agent.agent_id,
        "version": agent.version,
        "digest": digest,
        "state": agent.state,
        "correlation_id": _cid(request),
    }


@app.post("/agents/{agent_id}/versions")
def create_version(agent_id: str, body: VersionIn, request: Request):
    ctx = _ctx(request)
    if not ctx:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    current = store.latest_agent(ctx[0], agent_id)
    if not current:
        return JSONResponse(status_code=404, content={"code": "NOT_FOUND", "message": "não encontrado"})
    if int(current.version) != body.expected_version:
        return JSONResponse(status_code=409, content={"code": "VERSION_CONFLICT", "message": "versão esperada não confere"})
    digest = hashlib.sha256(body.spec.encode()).hexdigest()
    created = AgentVersion(agent_id, str(body.expected_version + 1), ctx[0], current.project_id, digest)
    store.add_agent(created)
    return {
        "agent_id": created.agent_id,
        "version": created.version,
        "digest": digest,
        "state": created.state,
        "immutable": True,
        "correlation_id": _cid(request),
    }

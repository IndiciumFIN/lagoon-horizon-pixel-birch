"""Gateway da malha. Contrato público P01. formal_approval=false; production_authorized=false."""
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware
import uuid
from contextvars import ContextVar

from app import FORMAL_APPROVAL, PROMOTION_AUTHORIZED, PRODUCTION_AUTHORIZED
from app.config import Settings
from app.domain.models import Principal
from services.approvals_app import app as approvals_app
from services.catalog_app import app as catalog_app
from services.channel import Channel
from services.evidence_app import app as evidence_app
from services.execution_app import app as execution_app
from services.identity_app import app as identity_app
from services.tools_app import app as tools_app

settings = Settings.from_env()
app = FastAPI(title="Agents-CKO", version="0.3.0-mesh")
lifecycle = {"state": "READY"}
correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")

identity = Channel("IDENTITY", identity_app)
catalog = Channel("CATALOG", catalog_app)
execution = Channel("EXECUTION", execution_app)
approvals = Channel("APPROVALS", approvals_app)
evidence = Channel("EVIDENCE", evidence_app)
tools = Channel("TOOLS", tools_app)
MESH = (
    ("identity", identity),
    ("catalog", catalog),
    ("execution", execution),
    ("approvals", approvals),
    ("evidence", evidence),
    ("tools", tools),
)


class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        cid = request.headers.get("x-correlation-id") or str(uuid.uuid4())
        token = correlation_id.set(cid)
        try:
            response = await call_next(request)
            response.headers["x-correlation-id"] = cid
            return response
        finally:
            correlation_id.reset(token)


app.add_middleware(CorrelationMiddleware)


def fail(status: int, code: str, message: str) -> None:
    raise HTTPException(status, detail={"code": code, "correlation_id": correlation_id.get(), "message": message})


def relay(status: int, body: dict):
    if status >= 400:
        fail(status, body.get("code", "ERROR"), body.get("message", "pedido recusado"))
    if isinstance(body, dict):
        body.setdefault("correlation_id", correlation_id.get())
    return body


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": detail.get("code", "ERROR"),
            "correlation_id": detail.get("correlation_id") or correlation_id.get(),
            "message": detail.get("message", "pedido recusado"),
        },
    )


@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, _exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"code": "INVALID_INPUT", "correlation_id": correlation_id.get(), "message": "entrada inválida"},
    )


def require_ready() -> None:
    if lifecycle["state"] != "READY":
        fail(503, "NOT_READY", "serviço em drenagem")


def require_principal(authorization: str | None) -> Principal:
    _status, body = identity.request("POST", "/introspect", json={"authorization": authorization})
    if not body.get("ok"):
        fail(401, "UNAUTHENTICATED", "token inválido ou ausente")
    return Principal(body["subject"], body["tenant_id"], frozenset(body["roles"]))


def hop(principal: Principal, extra: dict | None = None) -> dict:
    headers = {
        "x-tenant-id": principal.tenant_id,
        "x-subject": principal.subject,
        "x-roles": ",".join(sorted(principal.roles)),
        "x-correlation-id": correlation_id.get(),
    }
    if extra:
        headers.update(extra)
    return headers


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    classification: str = "INTERNAL"
    purpose: str = Field(min_length=1, max_length=500)


class ProjectPatch(BaseModel):
    expected_version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    purpose: str | None = Field(default=None, min_length=1, max_length=500)
    state: str | None = None


class AgentIn(BaseModel):
    spec: str = Field(min_length=1)
    policy_id: str = "AGCKO-AGT-003"


class AgentVersionIn(BaseModel):
    spec: str = Field(min_length=1)
    expected_version: int = Field(ge=1)


class RunIn(BaseModel):
    agent_version: str
    task: str
    idempotency_key: str
    source_id: str | None = None


class CancelIn(BaseModel):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=1, max_length=500)


class ApprovalIn(BaseModel):
    subject_ref: str = Field(min_length=1)
    digest: str = Field(min_length=8, max_length=128)


class DecisionIn(BaseModel):
    digest: str = Field(min_length=8, max_length=128)
    decision: str
    reason: str = Field(min_length=1, max_length=500)


class LifecycleIn(BaseModel):
    action: str


@app.get("/health/live")
def live():
    return {
        "status": "live",
        "formal_approval": FORMAL_APPROVAL,
        "production_authorized": PRODUCTION_AUTHORIZED,
        "promotion_authorized": PROMOTION_AUTHORIZED,
        "correlation_id": correlation_id.get(),
    }


@app.get("/health/ready")
def ready():
    body = {
        "status": "ready" if lifecycle["state"] == "READY" else "not_ready",
        "state": lifecycle["state"],
        "environment": settings.environment,
        "dependencies": {"mesh": "local", "idp": "HOLD_EXTERNAL"},
        "correlation_id": correlation_id.get(),
    }
    if lifecycle["state"] != "READY":
        return JSONResponse(status_code=503, content=body)
    return body


@app.get("/v1/architecture")
def architecture():
    return {
        "style": "microservices",
        "edge": "gateway",
        "shared_database": False,
        "mtls": False,
        "formal_approval": FORMAL_APPROVAL,
        "production_authorized": PRODUCTION_AUTHORIZED,
        "services": [channel.health() | {"name": name} for name, channel in MESH],
        "calls": [
            "gateway -> identity",
            "gateway -> catalog",
            "gateway -> execution",
            "execution -> evidence",
            "gateway -> approvals",
            "gateway -> evidence",
            "gateway -> tools",
        ],
    }


class TokenIn(BaseModel):
    subject: str = Field(min_length=1, max_length=80)
    tenant_id: str = Field(min_length=1, max_length=80)
    roles: list[str] = Field(min_length=1)


class RevokeIn(BaseModel):
    jti: str = Field(min_length=1, max_length=80)


@app.post("/v1/tokens")
def issue_token(body: TokenIn):
    if settings.environment != "local":
        fail(404, "NOT_FOUND", "emissão local desligada")
    status, issued = identity.request(
        "POST",
        "/tokens",
        json={"subject": body.subject, "tenant_id": body.tenant_id, "roles": body.roles},
    )
    return relay(status, issued)


@app.post("/v1/tokens/revoke")
def revoke_token(body: RevokeIn, authorization: str | None = Header(default=None)):
    principal = require_principal(authorization)
    if "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "ação restrita ao administrador")
    status, result = identity.request("POST", "/revoke", json={"jti": body.jti})
    return relay(status, result)


@app.post("/v1/lifecycle")
def set_lifecycle(body: LifecycleIn, authorization: str | None = Header(default=None)):
    principal = require_principal(authorization)
    if "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "ação restrita ao administrador")
    if body.action not in ("drain", "resume"):
        fail(400, "INVALID_INPUT", "ação de ciclo de vida inválida")
    lifecycle["state"] = "DRAINING" if body.action == "drain" else "READY"
    return {"state": lifecycle["state"], "correlation_id": correlation_id.get()}


@app.post("/v1/projects")
def create_project(
    body: ProjectIn,
    authorization: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    require_ready()
    principal = require_principal(authorization)
    if "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "criação restrita ao administrador do tenant")
    if body.classification not in ("INTERNAL", "CONFIDENTIAL", "RESTRICTED"):
        fail(400, "INVALID_INPUT", "classificação inválida")
    headers = hop(principal)
    if idempotency_key:
        headers["idempotency-key"] = idempotency_key
    return relay(*catalog.request("POST", "/projects", json=body.model_dump(), headers=headers))


@app.get("/v1/projects")
def list_projects(authorization: str | None = Header(default=None), limit: int = 20, cursor: str | None = None):
    principal = require_principal(authorization)
    if limit < 1 or limit > 100:
        fail(400, "INVALID_INPUT", "limite fora de 1 a 100")
    path = f"/projects?limit={limit}"
    if cursor:
        path += f"&cursor={cursor}"
    return relay(*catalog.request("GET", path, headers=hop(principal)))


@app.get("/v1/projects/{project_id}")
def get_project(project_id: str, authorization: str | None = Header(default=None)):
    principal = require_principal(authorization)
    return relay(*catalog.request("GET", f"/projects/{project_id}", headers=hop(principal)))


@app.patch("/v1/projects/{project_id}")
def patch_project(project_id: str, body: ProjectPatch, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    if "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "edição restrita ao administrador")
    if body.state is not None and body.state not in ("DRAFT", "ACTIVE", "RETIRED"):
        fail(400, "INVALID_INPUT", "estado inválido")
    return relay(*catalog.request("PATCH", f"/projects/{project_id}", json=body.model_dump(), headers=hop(principal)))


@app.post("/v1/projects/{project_id}/agents")
def create_agent(project_id: str, body: AgentIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    if "author" not in principal.roles and "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "autor não autorizado")
    return relay(*catalog.request("POST", f"/projects/{project_id}/agents", json={"spec": body.spec}, headers=hop(principal)))


@app.post("/v1/agents/{agent_id}/versions")
def create_agent_version(agent_id: str, body: AgentVersionIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    if "author" not in principal.roles and "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "autor não autorizado")
    return relay(*
        catalog.request(
            "POST",
            f"/agents/{agent_id}/versions",
            json={"spec": body.spec, "expected_version": body.expected_version},
            headers=hop(principal),
        )
    )


@app.post("/v1/runs", status_code=202)
def create_run(body: RunIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    return relay(*
        execution.request(
            "POST",
            "/runs",
            json={"agent_version": body.agent_version, "task": body.task, "idempotency_key": body.idempotency_key},
            headers=hop(principal),
        )
    )


@app.get("/v1/runs/{run_id}")
def get_run(run_id: str, authorization: str | None = Header(default=None)):
    principal = require_principal(authorization)
    return relay(*execution.request("GET", f"/runs/{run_id}", headers=hop(principal)))


@app.post("/v1/runs/{run_id}/cancel")
def cancel_run(run_id: str, body: CancelIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    if "admin" not in principal.roles and "author" not in principal.roles:
        fail(403, "FORBIDDEN", "cancelamento não autorizado")
    return relay(*execution.request("POST", f"/runs/{run_id}/cancel", json=body.model_dump(), headers=hop(principal)))


@app.post("/v1/runs/{run_id}/execute")
def execute_run(run_id: str, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    return relay(*execution.request("POST", f"/runs/{run_id}/execute", headers=hop(principal)))


@app.post("/v1/approvals")
def open_approval(body: ApprovalIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    if "author" not in principal.roles and "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "abertura não autorizada")
    return relay(*approvals.request("POST", "/approvals", json=body.model_dump(), headers=hop(principal)))


@app.post("/v1/approvals/{approval_id}/decision")
def decide_approval(approval_id: str, body: DecisionIn, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    return relay(*approvals.request("POST", f"/approvals/{approval_id}/decision", json=body.model_dump(), headers=hop(principal)))


@app.get("/v1/tools")
def list_tools(authorization: str | None = Header(default=None)):
    principal = require_principal(authorization)
    return relay(*tools.request("GET", "/tools", headers=hop(principal)))


@app.post("/v1/tools/{name}/invoke")
def invoke_tool(name: str, payload: dict | None = None, authorization: str | None = Header(default=None)):
    require_ready()
    principal = require_principal(authorization)
    return relay(*tools.request("POST", f"/tools/{name}/invoke", json=payload or {}, headers=hop(principal)))


@app.post("/v1/observations")
async def observations(request: Request):
    """Preserva RECORDED_HOLD. Não despacha. Permanece no gateway de propósito."""
    if lifecycle["state"] != "READY":
        fail(503, "NOT_READY", "serviço em drenagem")
    raw = await request.body()
    if len(raw) > 16 * 1024:
        fail(400, "PAYLOAD_TOO_LARGE", "envelope acima de 16 KiB")
    return {"status": "RECORDED_HOLD", "dispatch": False, "correlation_id": correlation_id.get()}


@app.get("/v1/evidence")
def list_evidence(
    run_id: str,
    authorization: str | None = Header(default=None),
    limit: int = 20,
    cursor: str | None = None,
):
    principal = require_principal(authorization)
    found, _body = execution.request("GET", f"/runs/{run_id}", headers=hop(principal))
    if found == 404:
        fail(404, "NOT_FOUND", "não encontrado")
    if found >= 400:
        fail(found, "ERROR", "não foi possível consultar a execução")
    if "auditor" not in principal.roles and "admin" not in principal.roles:
        fail(403, "FORBIDDEN", "consulta restrita a auditor ou administrador")
    if limit < 1 or limit > 100:
        fail(400, "INVALID_INPUT", "limite fora de 1 a 100")
    path = f"/records?run_id={run_id}&limit={limit}"
    if cursor:
        path += f"&cursor={cursor}"
    return relay(*evidence.request("GET", path, headers=hop(principal)))

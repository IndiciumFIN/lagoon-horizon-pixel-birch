"""Serviço de ferramentas. Somente MCP local; sem rede externa."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.kernel.gate import Kernel, EffectRequest
from app.policy.evaluator import PolicyEvaluator
from app.tools.mcp_gateway import MCPGateway
from app.audit.trail import AuditTrail

app = FastAPI(title="tools")
kernel = Kernel()
policy = PolicyEvaluator()
mcp = MCPGateway()
audit = AuditTrail()


def _ctx(request: Request):
    tenant = request.headers.get("x-tenant-id", "")
    subject = request.headers.get("x-subject", "")
    if not tenant or not subject:
        return None
    return tenant


@app.get("/health")
def health():
    return {"service": "tools", "status": "live", "external": False, "owns": ["mcp-local"]}


@app.get("/tools")
def list_tools(request: Request):
    tenant = _ctx(request)
    if not tenant:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    audit.record(tenant, "tools", "tools.listed", {"count": len(mcp.list_tools())})
    return {"tools": mcp.list_tools(), "external": False}


@app.post("/tools/{name}/invoke")
def invoke_tool(name: str, request: Request, payload: dict | None = None):
    tenant = _ctx(request)
    if not tenant:
        return JSONResponse(status_code=401, content={"code": "UNAUTHENTICATED", "message": "principal ausente"})
    decision = policy.evaluate("AGCKO-TOL-001", "read", tenant)
    effect = EffectRequest(
        tenant_id=tenant,
        operation="read",
        tool=name if name in ("local.read", "local.list", "local.health") else "blocked",
        policy_allow=decision.allow,
        evidence_present=True,
        human_approved=False,
        quota_ok=True,
    )
    allowed, reason = kernel.authorize_effect(effect)
    result = mcp.invoke(name, payload or {}, allow=allowed)
    audit.record(tenant, name, "tool.invoked", {"tool": name, "ok": result.ok, "reason": result.reason, "kernel": reason})
    return {"ok": result.ok, "tool": result.tool, "output": result.output, "reason": result.reason, "external": False}

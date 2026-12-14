"""Gateway MCP candidato. Ferramentas locais apenas; sem rede externa."""
from dataclasses import dataclass
from typing import Callable
import time


@dataclass
class MCPTool:
    name: str
    description: str
    effect: str
    input_schema: dict
    handler: Callable[[dict], dict]
    timeout_s: float = 2.0
    idempotent: bool = True


@dataclass
class MCPResult:
    ok: bool
    tool: str
    output: dict | None
    reason: str
    elapsed_ms: int
    external: bool = False


class MCPGateway:
    def __init__(self) -> None:
        self._tools: dict[str, MCPTool] = {}
        self._register_builtins()

    def _register_builtins(self) -> None:
        self.register(MCPTool(
            name="local.read",
            description="Leitura local de fonte já autorizada",
            effect="read",
            input_schema={"type": "object", "required": ["title"], "properties": {"title": {"type": "string"}}},
            handler=lambda inp: {"status": "READ", "title": inp.get("title", ""), "external": False},
        ))
        self.register(MCPTool(
            name="local.list",
            description="Lista fontes locais do tenant",
            effect="read",
            input_schema={"type": "object", "properties": {"limit": {"type": "integer"}}},
            handler=lambda inp: {"status": "LIST", "items": [], "limit": inp.get("limit", 10), "external": False},
        ))
        self.register(MCPTool(
            name="local.health",
            description="Saúde do gateway MCP local",
            effect="read",
            input_schema={"type": "object"},
            handler=lambda inp: {"status": "OK", "gateway": "mcp-local", "external": False},
        ))

    def register(self, tool: MCPTool) -> None:
        if tool.effect not in ("read", "draft"):
            raise ValueError("only read/draft tools may be registered in candidate gateway")
        self._tools[tool.name] = tool

    def list_tools(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description, "effect": t.effect, "idempotent": t.idempotent}
            for t in self._tools.values()
        ]

    def invoke(self, name: str, payload: dict, allow: bool) -> MCPResult:
        start = time.monotonic()
        tool = self._tools.get(name)
        if not tool:
            return MCPResult(False, name, None, "TOOL_NOT_REGISTERED", 0)
        if not allow:
            return MCPResult(False, name, None, "KERNEL_DENY", 0)
        try:
            output = tool.handler(payload or {})
        except Exception as exc:
            return MCPResult(False, name, None, f"HANDLER_ERROR:{type(exc).__name__}", int((time.monotonic() - start) * 1000))
        elapsed = int((time.monotonic() - start) * 1000)
        if elapsed > int(tool.timeout_s * 1000):
            return MCPResult(False, name, None, "TIMEOUT", elapsed)
        return MCPResult(True, name, output, "OK", elapsed, external=False)

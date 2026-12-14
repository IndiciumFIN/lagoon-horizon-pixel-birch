"""Registro de ferramentas locais. Sem efeitos externos."""
from dataclasses import dataclass


@dataclass
class ToolSpec:
    name: str
    effect: str
    input_schema: dict
    output_schema: dict


class ToolRegistry:
    def __init__(self) -> None:
        self.tools = {
            "local.read": ToolSpec("local.read", "read", {"type": "object"}, {"type": "object"}),
            "local.list": ToolSpec("local.list", "read", {"type": "object"}, {"type": "object"}),
        }

    def get(self, name: str) -> ToolSpec | None:
        return self.tools.get(name)

    def invoke_local_read(self, source_title: str) -> dict:
        return {"status": "READ", "title": source_title, "external": False}

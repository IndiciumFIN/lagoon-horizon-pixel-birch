"""Registro de fontes. Índice derivado; sem conteúdo restrito."""
from dataclasses import dataclass


@dataclass
class Source:
    source_id: str
    tenant_id: str
    title: str
    rights_decision: str
    classification: str
    ttl_seconds: int
    revoked: bool = False


class KnowledgeRegistry:
    def __init__(self) -> None:
        self.sources: dict[str, Source] = {}

    def register(self, s: Source) -> Source:
        self.sources[s.source_id] = s
        return s

    def retrieve(self, tenant_id: str, source_id: str) -> Source | None:
        s = self.sources.get(source_id)
        if not s or s.tenant_id != tenant_id or s.revoked:
            return None
        if s.rights_decision != "AUTHORIZED_READ":
            return None
        return s

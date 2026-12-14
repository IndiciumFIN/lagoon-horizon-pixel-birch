"""Trilha de auditoria append-only em memória."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json


@dataclass
class AuditEvent:
    event_id: str
    tenant_id: str
    correlation_id: str
    kind: str
    digest: str
    payload: dict


class AuditTrail:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def record(self, tenant_id: str, correlation_id: str, kind: str, payload: dict) -> AuditEvent:
        body = json.dumps(payload, sort_keys=True, default=str).encode()
        digest = hashlib.sha256(body).hexdigest()
        ev = AuditEvent(
            event_id=f"ev-{len(self.events)+1}",
            tenant_id=tenant_id,
            correlation_id=correlation_id,
            kind=kind,
            digest=digest,
            payload=payload,
        )
        self.events.append(ev)
        return ev

    def for_run(self, tenant_id: str, run_id: str) -> list[AuditEvent]:
        return [e for e in self.events if e.tenant_id == tenant_id and e.payload.get("run_id") == run_id]

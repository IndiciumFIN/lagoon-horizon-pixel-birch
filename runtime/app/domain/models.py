"""Modelos de domínio imutáveis para projetos, agentes, runs e evidências."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import uuid


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class Principal:
    subject: str
    tenant_id: str
    roles: frozenset[str]
    token_valid: bool = True


@dataclass
class Project:
    project_id: str
    tenant_id: str
    name: str
    classification: str
    purpose: str
    state: str = "DRAFT"
    version: int = 1
    created_at: datetime = field(default_factory=now)


@dataclass
class AgentVersion:
    agent_id: str
    version: str
    tenant_id: str
    project_id: str
    spec_digest: str
    state: str = "DRAFT"
    immutable: bool = True


@dataclass
class Run:
    run_id: str
    tenant_id: str
    agent_version: str
    task: str
    idempotency_key: str
    body_hash: str
    state: str = "NEW"
    version: int = 1
    result: Optional[dict] = None
    created_at: datetime = field(default_factory=now)


@dataclass
class Evidence:
    evidence_id: str
    tenant_id: str
    run_id: str
    kind: str
    digest: str
    payload: dict
    created_at: datetime = field(default_factory=now)


@dataclass
class Approval:
    approval_id: str
    tenant_id: str
    requester: str
    subject_ref: str
    digest: str
    state: str = "PENDING"
    decision: str | None = None
    reason: str | None = None
    created_at: datetime = field(default_factory=now)

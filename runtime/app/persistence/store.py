"""Repositório em memória com isolamento por tenant. Substituível por PostgreSQL."""
import base64
from typing import Optional
from app.domain.models import Project, AgentVersion, Run, Evidence, Approval


class TenantStore:
    def __init__(self) -> None:
        self.projects: dict[str, Project] = {}
        self.agents: dict[str, AgentVersion] = {}
        self.runs: dict[str, Run] = {}
        self.evidence: dict[str, Evidence] = {}
        self.approvals: dict[str, Approval] = {}
        self.idempotency: dict[tuple[str, str], str] = {}
        self.writes: dict[tuple[str, str, str], tuple[str, dict]] = {}

    def begin_write(self, tenant_id: str, operation: str, key: str | None, body_hash: str) -> dict | None:
        if not key:
            return None
        slot = (tenant_id, operation, key)
        if slot not in self.writes:
            return None
        prev_hash, prev_body = self.writes[slot]
        if prev_hash != body_hash:
            raise ValueError("IDEMPOTENCY_CONFLICT")
        return prev_body

    def commit_write(self, tenant_id: str, operation: str, key: str | None, body_hash: str, body: dict) -> None:
        if key:
            self.writes[(tenant_id, operation, key)] = (body_hash, body)

    def add_project(self, p: Project) -> Project:
        self.projects[p.project_id] = p
        return p

    def get_project(self, tenant_id: str, project_id: str) -> Optional[Project]:
        p = self.projects.get(project_id)
        if p and p.tenant_id == tenant_id:
            return p
        return None

    def list_projects(self, tenant_id: str, limit: int, cursor: str | None) -> tuple[list[Project], str | None]:
        rows = sorted(
            (p for p in self.projects.values() if p.tenant_id == tenant_id),
            key=lambda p: (p.created_at, p.project_id),
        )
        if cursor:
            try:
                pad = "=" * (-len(cursor) % 4)
                last_id = base64.urlsafe_b64decode(cursor + pad).decode()
            except Exception as exc:
                raise ValueError("BAD_CURSOR") from exc
            index = next((i for i, p in enumerate(rows) if p.project_id == last_id), None)
            if index is None:
                raise ValueError("BAD_CURSOR")
            rows = rows[index + 1 :]
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            next_cursor = base64.urlsafe_b64encode(page[-1].project_id.encode()).decode().rstrip("=")
        return page, next_cursor

    def update_project(self, tenant_id: str, project_id: str, expected_version: int, **fields) -> Project:
        project = self.get_project(tenant_id, project_id)
        if not project:
            raise KeyError("NOT_FOUND")
        if project.version != expected_version:
            raise ValueError("VERSION_CONFLICT")
        for key, value in fields.items():
            if value is not None:
                setattr(project, key, value)
        project.version += 1
        return project

    def add_agent(self, a: AgentVersion) -> AgentVersion:
        self.agents[f"{a.agent_id}:{a.version}"] = a
        return a

    def latest_agent(self, tenant_id: str, agent_id: str) -> Optional[AgentVersion]:
        versions = [a for a in self.agents.values() if a.agent_id == agent_id and a.tenant_id == tenant_id]
        if not versions:
            return None
        return max(versions, key=lambda a: int(a.version))

    def add_run(self, r: Run) -> Run:
        key = (r.tenant_id, r.idempotency_key)
        if key in self.idempotency:
            existing = self.runs[self.idempotency[key]]
            if existing.body_hash != r.body_hash:
                raise ValueError("IDEMPOTENCY_CONFLICT")
            return existing
        self.runs[r.run_id] = r
        self.idempotency[key] = r.run_id
        return r

    def get_run(self, tenant_id: str, run_id: str) -> Optional[Run]:
        r = self.runs.get(run_id)
        if r and r.tenant_id == tenant_id:
            return r
        return None

    def cancel_run(self, tenant_id: str, run_id: str, expected_version: int) -> Run:
        run = self.get_run(tenant_id, run_id)
        if not run:
            raise KeyError("NOT_FOUND")
        if run.version != expected_version:
            raise ValueError("VERSION_CONFLICT")
        if run.state not in ("NEW", "VALIDATED", "RECORDED", "RUNNING"):
            raise ValueError("NOT_CANCELLABLE")
        run.state = "CANCELLED"
        run.version += 1
        return run

    def add_evidence(self, e: Evidence) -> Evidence:
        self.evidence[e.evidence_id] = e
        return e

    def list_evidence(self, tenant_id: str, run_id: str, limit: int = 20, cursor: str | None = None) -> tuple[list[Evidence], str | None]:
        rows = [e for e in self.evidence.values() if e.tenant_id == tenant_id and e.run_id == run_id]
        rows.sort(key=lambda e: (e.created_at, e.evidence_id))
        if cursor:
            try:
                pad = "=" * (-len(cursor) % 4)
                last_id = base64.urlsafe_b64decode(cursor + pad).decode()
            except Exception as exc:
                raise ValueError("BAD_CURSOR") from exc
            index = next((i for i, e in enumerate(rows) if e.evidence_id == last_id), None)
            if index is None:
                raise ValueError("BAD_CURSOR")
            rows = rows[index + 1 :]
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            next_cursor = base64.urlsafe_b64encode(page[-1].evidence_id.encode()).decode().rstrip("=")
        return page, next_cursor

    def add_approval(self, item: Approval) -> Approval:
        self.approvals[item.approval_id] = item
        return item

    def get_approval(self, tenant_id: str, approval_id: str) -> Optional[Approval]:
        item = self.approvals.get(approval_id)
        if item and item.tenant_id == tenant_id:
            return item
        return None

    def save_run(self, run: Run) -> Run:
        return run

    def save_approval(self, item: Approval) -> Approval:
        return item

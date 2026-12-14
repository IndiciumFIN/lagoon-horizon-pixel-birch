"""Repositório PostgreSQL com RLS. O papel da aplicação não contorna a política."""
from __future__ import annotations

import base64
import threading
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb

from app.domain.models import Approval, AgentVersion, Evidence, Project, Run


class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self.admin_dsn = dsn
        self._lock = threading.Lock()
        self._app_role = False
        self.conn = psycopg.connect(dsn, autocommit=True, prepare_threshold=None)
        self.conn.execute("DEALLOCATE ALL")
        self._assume_role()

    def migrate(self, sql_path: str) -> None:
        script = Path(sql_path).read_text()
        with self._lock:
            self.conn.execute("RESET ROLE")
            self._app_role = False
            try:
                self.conn.pgconn.exec_(script.encode())
                self.conn.pgconn.consume_input()
            finally:
                self._assume_role()

    def _assume_role(self) -> None:
        self.conn.execute("SET ROLE agcko_app")
        self._app_role = True

    def _enter(self, tenant_id: str) -> None:
        self._assume_role()
        self.conn.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))

    def _leave(self) -> None:
        self.conn.execute("SELECT set_config('app.tenant_id', '', false)")

    def begin_write(self, tenant_id: str, operation: str, key: str | None, body_hash: str) -> dict | None:
        if not key:
            return None
        with self._lock:
            self._enter(tenant_id)
            try:
                row = self.conn.execute(
                    "SELECT body_hash, response FROM app.idempotency WHERE operation = %s AND idem_key = %s",
                    (operation, key),
                ).fetchone()
            finally:
                self._leave()
        if not row:
            return None
        if row[0] != body_hash:
            raise ValueError("IDEMPOTENCY_CONFLICT")
        return row[1]

    def commit_write(self, tenant_id: str, operation: str, key: str | None, body_hash: str, body: dict) -> None:
        if not key:
            return
        with self._lock:
            self._enter(tenant_id)
            try:
                self.conn.execute(
                    """
                    INSERT INTO app.idempotency (tenant_id, operation, idem_key, body_hash, response)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id, operation, idem_key) DO NOTHING
                    """,
                    (tenant_id, operation, key, body_hash, Jsonb(body)),
                )
            finally:
                self._leave()

    def add_project(self, project: Project) -> Project:
        with self._lock:
            self._enter(project.tenant_id)
            try:
                self.conn.execute(
                    """
                    INSERT INTO app.projects
                        (project_id, tenant_id, name, classification, purpose, state, version, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        project.project_id, project.tenant_id, project.name, project.classification,
                        project.purpose, project.state, project.version, project.created_at,
                    ),
                )
            finally:
                self._leave()
        return project

    def get_project(self, tenant_id: str, project_id: str) -> Project | None:
        with self._lock:
            self._enter(tenant_id)
            try:
                row = self.conn.execute(
                    """
                    SELECT project_id, tenant_id, name, classification, purpose, state, version, created_at
                    FROM app.projects WHERE project_id = %s
                    """,
                    (project_id,),
                ).fetchone()
            finally:
                self._leave()
        if not row:
            return None
        return Project(*row)

    def list_projects(self, tenant_id: str, limit: int, cursor: str | None) -> tuple[list[Project], str | None]:
        with self._lock:
            self._enter(tenant_id)
            try:
                rows = self.conn.execute(
                    """
                    SELECT project_id, tenant_id, name, classification, purpose, state, version, created_at
                    FROM app.projects ORDER BY created_at, project_id
                    """
                ).fetchall()
            finally:
                self._leave()
        projects = [Project(*row) for row in rows]
        if cursor:
            try:
                pad = "=" * (-len(cursor) % 4)
                last_id = base64.urlsafe_b64decode(cursor + pad).decode()
            except Exception as exc:
                raise ValueError("BAD_CURSOR") from exc
            index = next((i for i, p in enumerate(projects) if p.project_id == last_id), None)
            if index is None:
                raise ValueError("BAD_CURSOR")
            projects = projects[index + 1 :]
        page = projects[:limit]
        next_cursor = None
        if len(projects) > limit and page:
            next_cursor = base64.urlsafe_b64encode(page[-1].project_id.encode()).decode().rstrip("=")
        return page, next_cursor

    def update_project(self, tenant_id: str, project_id: str, expected_version: int, **fields) -> Project:
        current = self.get_project(tenant_id, project_id)
        if not current:
            raise KeyError("NOT_FOUND")
        if current.version != expected_version:
            raise ValueError("VERSION_CONFLICT")
        for key, value in fields.items():
            if value is not None:
                setattr(current, key, value)
        current.version += 1
        with self._lock:
            self._enter(tenant_id)
            try:
                self.conn.execute(
                    """
                    UPDATE app.projects
                    SET name = %s, purpose = %s, state = %s, version = %s
                    WHERE project_id = %s AND version = %s
                    """,
                    (current.name, current.purpose, current.state, current.version, project_id, expected_version),
                )
            finally:
                self._leave()
        return current

    def add_agent(self, agent: AgentVersion) -> AgentVersion:
        with self._lock:
            self._enter(agent.tenant_id)
            try:
                self.conn.execute(
                    """
                    INSERT INTO app.agent_versions (agent_id, version, tenant_id, project_id, spec_digest, state)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (agent.agent_id, agent.version, agent.tenant_id, agent.project_id, agent.spec_digest, agent.state),
                )
            finally:
                self._leave()
        return agent

    def latest_agent(self, tenant_id: str, agent_id: str) -> AgentVersion | None:
        with self._lock:
            self._enter(tenant_id)
            try:
                rows = self.conn.execute(
                    """
                    SELECT agent_id, version, tenant_id, project_id, spec_digest, state
                    FROM app.agent_versions WHERE agent_id = %s
                    """,
                    (agent_id,),
                ).fetchall()
            finally:
                self._leave()
        if not rows:
            return None
        agent_id, version, tenant, project_id, digest, state = max(rows, key=lambda row: int(row[1]))
        return AgentVersion(agent_id, version, tenant, project_id, digest, state)

    def add_run(self, run: Run) -> Run:
        with self._lock:
            self._enter(run.tenant_id)
            try:
                inserted = self.conn.execute(
                    """
                    INSERT INTO app.runs
                        (run_id, tenant_id, agent_version, task, idempotency_key, body_hash, state, version, result, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
                    RETURNING run_id
                    """,
                    (
                        run.run_id, run.tenant_id, run.agent_version, run.task, run.idempotency_key,
                        run.body_hash, run.state, run.version, Jsonb(run.result) if run.result is not None else None,
                        run.created_at,
                    ),
                ).fetchone()
                if inserted:
                    return run
                row = self.conn.execute(
                    """
                    SELECT run_id, tenant_id, agent_version, task, idempotency_key, body_hash, state, version, result, created_at
                    FROM app.runs WHERE idempotency_key = %s
                    """,
                    (run.idempotency_key,),
                ).fetchone()
            finally:
                self._leave()
        existing = self._run(row)
        if existing.body_hash != run.body_hash:
            raise ValueError("IDEMPOTENCY_CONFLICT")
        return existing

    def get_run(self, tenant_id: str, run_id: str) -> Run | None:
        with self._lock:
            self._enter(tenant_id)
            try:
                row = self.conn.execute(
                    """
                    SELECT run_id, tenant_id, agent_version, task, idempotency_key, body_hash, state, version, result, created_at
                    FROM app.runs WHERE run_id = %s
                    """,
                    (run_id,),
                ).fetchone()
            finally:
                self._leave()
        return self._run(row) if row else None

    def save_run(self, run: Run) -> Run:
        with self._lock:
            self._enter(run.tenant_id)
            try:
                self.conn.execute(
                    "UPDATE app.runs SET state = %s, version = %s, result = %s WHERE run_id = %s",
                    (run.state, run.version, Jsonb(run.result) if run.result is not None else None, run.run_id),
                )
            finally:
                self._leave()
        return run

    def save_run_with_outbox(self, run: Run, kind: str, payload: dict) -> str:
        outbox_id = f"{run.run_id}:{kind}"
        with self._lock:
            self.conn.autocommit = False
            try:
                self._enter(run.tenant_id)
                self.conn.execute(
                    "UPDATE app.runs SET state = %s, version = %s, result = %s WHERE run_id = %s",
                    (run.state, run.version, Jsonb(run.result) if run.result is not None else None, run.run_id),
                )
                self.conn.execute(
                    """
                    INSERT INTO app.outbox (outbox_id, tenant_id, run_id, kind, payload)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (outbox_id) DO NOTHING
                    """,
                    (outbox_id, run.tenant_id, run.run_id, kind, Jsonb(payload)),
                )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
            finally:
                self.conn.autocommit = True
                self._leave()
        return outbox_id

    def mark_outbox(self, tenant_id: str, outbox_id: str) -> None:
        with self._lock:
            self._enter(tenant_id)
            try:
                self.conn.execute(
                    "UPDATE app.outbox SET dispatched_at = now() WHERE outbox_id = %s",
                    (outbox_id,),
                )
            finally:
                self._leave()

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
        return self.save_run(run)

    def add_evidence(self, item: Evidence) -> Evidence:
        with self._lock:
            self._enter(item.tenant_id)
            try:
                self.conn.execute(
                    """
                    INSERT INTO app.evidence (evidence_id, tenant_id, run_id, kind, digest, payload, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (item.evidence_id, item.tenant_id, item.run_id, item.kind, item.digest, Jsonb(item.payload), item.created_at),
                )
            finally:
                self._leave()
        return item

    def list_evidence(self, tenant_id: str, run_id: str, limit: int = 20, cursor: str | None = None):
        with self._lock:
            self._enter(tenant_id)
            try:
                rows = self.conn.execute(
                    """
                    SELECT evidence_id, tenant_id, run_id, kind, digest, payload, created_at
                    FROM app.evidence WHERE run_id = %s ORDER BY created_at, evidence_id
                    """,
                    (run_id,),
                ).fetchall()
            finally:
                self._leave()
        items = [Evidence(*row) for row in rows]
        if cursor:
            try:
                pad = "=" * (-len(cursor) % 4)
                last_id = base64.urlsafe_b64decode(cursor + pad).decode()
            except Exception as exc:
                raise ValueError("BAD_CURSOR") from exc
            index = next((i for i, item in enumerate(items) if item.evidence_id == last_id), None)
            if index is None:
                raise ValueError("BAD_CURSOR")
            items = items[index + 1 :]
        page = items[:limit]
        next_cursor = None
        if len(items) > limit and page:
            next_cursor = base64.urlsafe_b64encode(page[-1].evidence_id.encode()).decode().rstrip("=")
        return page, next_cursor

    def add_approval(self, item: Approval) -> Approval:
        with self._lock:
            self._enter(item.tenant_id)
            try:
                self.conn.execute(
                    """
                    INSERT INTO app.approvals
                        (approval_id, tenant_id, requester, subject_ref, digest, state, decision, reason, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        item.approval_id, item.tenant_id, item.requester, item.subject_ref, item.digest,
                        item.state, item.decision, item.reason, item.created_at,
                    ),
                )
            finally:
                self._leave()
        return item

    def get_approval(self, tenant_id: str, approval_id: str) -> Approval | None:
        with self._lock:
            self._enter(tenant_id)
            try:
                row = self.conn.execute(
                    """
                    SELECT approval_id, tenant_id, requester, subject_ref, digest, state, decision, reason, created_at
                    FROM app.approvals WHERE approval_id = %s
                    """,
                    (approval_id,),
                ).fetchone()
            finally:
                self._leave()
        if not row:
            return None
        return Approval(*row)

    def save_approval(self, item: Approval) -> Approval:
        with self._lock:
            self._enter(item.tenant_id)
            try:
                self.conn.execute(
                    "UPDATE app.approvals SET state = %s, decision = %s, reason = %s WHERE approval_id = %s",
                    (item.state, item.decision, item.reason, item.approval_id),
                )
            finally:
                self._leave()
        return item

    @staticmethod
    def _run(row) -> Run:
        run_id, tenant_id, agent_version, task, idempotency_key, body_hash, state, version, result, created_at = row
        return Run(run_id, tenant_id, agent_version, task, idempotency_key, body_hash, state, version, result, created_at)

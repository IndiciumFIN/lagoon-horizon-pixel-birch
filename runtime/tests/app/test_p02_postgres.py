"""P02: PostgreSQL com RLS, dois tenants, outbox e restore lógico."""
import json
import subprocess
import time
import unittest
from pathlib import Path
import psycopg

from app.domain.models import Project, Run, new_id
from app.persistence.postgres_store import PostgresStore

ROOT = Path("/workspace/runtime")
PG = ROOT / "pg"


def boot(name: str, port: int, sql: Path) -> subprocess.Popen:
    data = Path(f"/tmp/p02-{name}")
    if data.exists():
        subprocess.run(["rm", "-rf", str(data)], check=True)
    proc = subprocess.Popen(
        ["node", "server.mjs", str(data), str(port), str(sql)],
        cwd=PG,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    dsn = f"host=127.0.0.1 port={port} user=postgres dbname=postgres"
    last = None
    for _ in range(40):
        if proc.poll() is not None:
            out = proc.stdout.read().decode() if proc.stdout else ""
            raise RuntimeError(out or "pglite saiu")
        try:
            psycopg.connect(dsn).close()
            return proc
        except Exception as exc:
            last = exc
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError(last)


class PostgresPersistenceTests(unittest.TestCase):
    def test_two_tenants_rls_and_logical_restore(self):
        proc = boot("catalog", 5561, ROOT / "database/p02/catalog.sql")
        try:
            dsn = "host=127.0.0.1 port=5561 user=postgres dbname=postgres"
            store = PostgresStore(dsn)
            store.add_project(Project("p-a", "tenant-a", "A", "INTERNAL", "um"))
            store.add_project(Project("p-b", "tenant-b", "B", "INTERNAL", "dois"))
            self.assertEqual(store.get_project("tenant-a", "p-a").name, "A")
            self.assertIsNone(store.get_project("tenant-b", "p-a"))
            self.assertIsNone(store.get_project("tenant-a", "p-b"))
            who = store.conn.execute(
                "SELECT current_user, (SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user)"
            ).fetchone()
            self.assertEqual(who, ("agcko_app", False))
            store._leave()
            self.assertEqual(store.conn.execute("SELECT current_user").fetchone()[0], "agcko_app")
            self.assertEqual(store.conn.execute("SELECT count(*) FROM app.projects").fetchone()[0], 0)

            admin = psycopg.connect(dsn, autocommit=True)
            admin.execute("RESET ROLE")
            exported = admin.execute(
                """
                SELECT project_id, tenant_id, name, classification, purpose, state, version, created_at
                FROM app.projects ORDER BY project_id
                """
            ).fetchall()
            with admin.cursor() as cur:
                with cur.copy("COPY app.projects TO STDOUT") as copy:
                    dump = b"".join(copy)
            admin.close()
            self.assertEqual([row[0] for row in exported], ["p-a", "p-b"])
            self.assertIn(b"tenant-a", dump)
            self.assertIn(b"tenant-b", dump)
            admin = psycopg.connect(dsn, autocommit=True)
            admin.execute("DROP SCHEMA app CASCADE")
            admin.close()
            store.migrate(str(ROOT / "database/p02/catalog.sql"))
            admin = psycopg.connect(dsn, autocommit=True)
            admin.execute("RESET ROLE")
            for row in exported:
                admin.execute(
                    """
                    INSERT INTO app.projects
                        (project_id, tenant_id, name, classification, purpose, state, version, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    row,
                )
            admin.close()
            store._assume_role()
            self.assertEqual(store.get_project("tenant-a", "p-a").name, "A")
            self.assertIsNone(store.get_project("tenant-b", "p-a"))
            self.assertEqual(store.get_project("tenant-b", "p-b").name, "B")
            proc.kill()
            proc.wait(timeout=5)
            proc = None
            report = subprocess.check_output(
                ["node", "restore-check.mjs", "/tmp/p02-catalog", "app.projects"],
                cwd=PG,
                text=True,
            )
            restored = json.loads(report)
            self.assertGreater(restored["bytes"], 0)
            self.assertEqual(restored["unset"], 0)
            self.assertEqual(restored["tenantA"], 1)
            self.assertEqual(restored["tenantB"], 1)
        finally:
            if proc is not None:
                proc.kill()
                proc.wait(timeout=5)

    def test_outbox_rolls_back_and_commits_with_the_run(self):
        proc = boot("execution", 5562, ROOT / "database/p02/execution.sql")
        try:
            store = PostgresStore("host=127.0.0.1 port=5562 user=postgres dbname=postgres")
            run = Run(new_id(), "tenant-a", "1", "ler", "idem-p02", "hash")
            store.add_run(run)
            store.conn.autocommit = False
            with store._lock:
                try:
                    store._enter("tenant-a")
                    store.conn.execute(
                        "INSERT INTO app.outbox (outbox_id, tenant_id, run_id, kind, payload) VALUES (%s, %s, %s, %s, %s)",
                        ("ob-rollback", "tenant-a", run.run_id, "evidence.requested", psycopg.types.json.Jsonb({"n": 1})),
                    )
                    store.conn.rollback()
                finally:
                    store.conn.autocommit = True
                    store._leave()
            with store._lock:
                store._enter("tenant-a")
                try:
                    pending = store.conn.execute("SELECT count(*) FROM app.outbox").fetchone()[0]
                finally:
                    store._leave()
            self.assertEqual(pending, 0)
            run.state = "COMPLETED"
            run.result = {"status": "READ"}
            store.save_run_with_outbox(run, "evidence.requested", run.result)
            with store._lock:
                store._enter("tenant-a")
                try:
                    kept = store.conn.execute(
                        "SELECT state FROM app.runs WHERE run_id = %s", (run.run_id,)
                    ).fetchone()
                    box = store.conn.execute("SELECT count(*) FROM app.outbox WHERE dispatched_at IS NULL").fetchone()[0]
                finally:
                    store._leave()
                store._enter("tenant-b")
                try:
                    hidden = store.conn.execute("SELECT count(*) FROM app.runs").fetchone()[0]
                finally:
                    store._leave()
            self.assertEqual(kept[0], "COMPLETED")
            self.assertEqual(box, 1)
            self.assertEqual(hidden, 0)
        finally:
            if proc is not None:
                proc.kill()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

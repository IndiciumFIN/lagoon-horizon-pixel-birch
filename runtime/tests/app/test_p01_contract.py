"""Contrato P01: API versionada, concorrência, ciclo de vida, aprovação e evidência."""
import unittest
import uuid
from fastapi.testclient import TestClient
from app.auth.identity import bearer
from app.main import app, lifecycle

ADMIN = bearer("user-a", "tenant-a", ["admin", "author", "auditor"])
AUTHOR = bearer("author-a", "tenant-a", ["author"])
REVIEWER = bearer("reviewer-a", "tenant-a", ["reviewer"])
OTHER = bearer("user-b", "tenant-b", ["admin", "reviewer"])


class P01ContractTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        lifecycle["state"] = "READY"

    def tearDown(self):
        lifecycle["state"] = "READY"

    def _project(self, name="P01"):
        key = str(uuid.uuid4())
        response = self.client.post(
            "/v1/projects",
            json={"name": name, "purpose": "contrato"},
            headers={"Authorization": ADMIN, "Idempotency-Key": key},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.headers.get("x-correlation-id"))
        return response.json()["id"], key

    def test_config_rejects_unknown_environment(self):
        from app.config import Settings
        import os
        previous = os.environ.get("AGCKO_ENV")
        os.environ["AGCKO_ENV"] = "production"
        try:
            with self.assertRaises(ValueError):
                Settings.from_env()
        finally:
            if previous is None:
                os.environ.pop("AGCKO_ENV", None)
            else:
                os.environ["AGCKO_ENV"] = previous

    def test_author_cannot_create_project(self):
        response = self.client.post("/v1/projects", json={"name": "x", "purpose": "y"}, headers={"Authorization": AUTHOR})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "FORBIDDEN")
        self.assertIn("correlation_id", response.json())
        self.assertNotIn("traceback", response.text.lower())

    def test_idempotent_replay_and_conflict(self):
        key = str(uuid.uuid4())
        headers = {"Authorization": ADMIN, "Idempotency-Key": key}
        first = self.client.post("/v1/projects", json={"name": "Um", "purpose": "a"}, headers=headers)
        second = self.client.post("/v1/projects", json={"name": "Um", "purpose": "a"}, headers=headers)
        clash = self.client.post("/v1/projects", json={"name": "Dois", "purpose": "b"}, headers=headers)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(clash.status_code, 409)
        self.assertEqual(clash.json()["code"], "IDEMPOTENCY_CONFLICT")

    def test_list_cursor_and_version_conflict(self):
        first, _ = self._project("Lista A")
        second, _ = self._project("Lista B")
        page = self.client.get("/v1/projects?limit=1", headers={"Authorization": ADMIN})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.json()["items"]), 1)
        self.assertTrue(page.json()["next_cursor"])
        hidden = self.client.get("/v1/projects", headers={"Authorization": OTHER})
        self.assertTrue(all(item["id"] not in (first, second) for item in hidden.json()["items"]))
        patched = self.client.patch(
            f"/v1/projects/{first}",
            json={"expected_version": 1, "name": "Lista A2"},
            headers={"Authorization": ADMIN},
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["version"], 2)
        stale = self.client.patch(
            f"/v1/projects/{first}",
            json={"expected_version": 1, "name": "atrasado"},
            headers={"Authorization": ADMIN},
        )
        self.assertEqual(stale.status_code, 409)
        missing = self.client.patch(
            f"/v1/projects/{first}",
            json={"expected_version": 2, "state": "RETIRED"},
            headers={"Authorization": OTHER},
        )
        self.assertEqual(missing.status_code, 404)

    def test_agent_version_is_immutable_increment(self):
        project_id, _ = self._project()
        created = self.client.post(
            f"/v1/projects/{project_id}/agents",
            json={"spec": "v1"},
            headers={"Authorization": AUTHOR},
        )
        agent_id = created.json()["agent_id"]
        nxt = self.client.post(
            f"/v1/agents/{agent_id}/versions",
            json={"spec": "v2", "expected_version": 1},
            headers={"Authorization": AUTHOR},
        )
        self.assertEqual(nxt.status_code, 200)
        self.assertEqual(nxt.json()["version"], "2")
        self.assertTrue(nxt.json()["immutable"])
        stale = self.client.post(
            f"/v1/agents/{agent_id}/versions",
            json={"spec": "v3", "expected_version": 1},
            headers={"Authorization": AUTHOR},
        )
        self.assertEqual(stale.status_code, 409)
        foreign = self.client.post(
            f"/v1/agents/{agent_id}/versions",
            json={"spec": "x", "expected_version": 2},
            headers={"Authorization": OTHER},
        )
        self.assertEqual(foreign.status_code, 404)

    def test_cancel_run_and_block_execute(self):
        run = self.client.post(
            "/v1/runs",
            json={"agent_version": "1", "task": "ler", "idempotency_key": str(uuid.uuid4())},
            headers={"Authorization": ADMIN},
        )
        self.assertEqual(run.status_code, 202)
        run_id = run.json()["run_id"]
        self.assertEqual(run.json()["version"], 1)
        cancelled = self.client.post(
            f"/v1/runs/{run_id}/cancel",
            json={"expected_version": 1, "reason": "pedido do titular"},
            headers={"Authorization": AUTHOR},
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.json()["state"], "CANCELLED")
        again = self.client.post(f"/v1/runs/{run_id}/execute", headers={"Authorization": ADMIN})
        self.assertEqual(again.status_code, 409)
        cross = self.client.get(f"/v1/runs/{run_id}", headers={"Authorization": OTHER})
        self.assertEqual(cross.status_code, 404)

    def test_same_run_key_replays(self):
        key = str(uuid.uuid4())
        body = {"agent_version": "1", "task": "mesma", "idempotency_key": key}
        first = self.client.post("/v1/runs", json=body, headers={"Authorization": ADMIN})
        second = self.client.post("/v1/runs", json=body, headers={"Authorization": ADMIN})
        self.assertEqual(first.json()["run_id"], second.json()["run_id"])

    def test_approval_requires_independent_reviewer(self):
        opened = self.client.post(
            "/v1/approvals",
            json={"subject_ref": "run", "digest": "abc12345"},
            headers={"Authorization": AUTHOR},
        )
        approval_id = opened.json()["id"]
        self_decision = self.client.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"digest": "abc12345", "decision": "approve", "reason": "eu mesmo"},
            headers={"Authorization": bearer("author-a", "tenant-a", ["reviewer", "author"])},
        )
        self.assertEqual(self_decision.status_code, 403)
        wrong = self.client.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"digest": "zzzzzzzz", "decision": "approve", "reason": "digest"},
            headers={"Authorization": REVIEWER},
        )
        self.assertEqual(wrong.status_code, 409)
        decided = self.client.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"digest": "abc12345", "decision": "approve", "reason": "conforme"},
            headers={"Authorization": REVIEWER},
        )
        self.assertEqual(decided.status_code, 200)
        self.assertEqual(decided.json()["state"], "APPROVED")
        repeat = self.client.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"digest": "abc12345", "decision": "reject", "reason": "tarde"},
            headers={"Authorization": REVIEWER},
        )
        self.assertEqual(repeat.status_code, 409)
        hidden = self.client.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"digest": "abc12345", "decision": "approve", "reason": "outro"},
            headers={"Authorization": OTHER},
        )
        self.assertEqual(hidden.status_code, 404)

    def test_evidence_role_and_observation_limit(self):
        run = self.client.post(
            "/v1/runs",
            json={"agent_version": "1", "task": "evidencia", "idempotency_key": str(uuid.uuid4())},
            headers={"Authorization": ADMIN},
        )
        run_id = run.json()["run_id"]
        self.client.post(f"/v1/runs/{run_id}/execute", headers={"Authorization": ADMIN})
        denied = self.client.get(f"/v1/evidence?run_id={run_id}", headers={"Authorization": AUTHOR})
        self.assertEqual(denied.status_code, 403)
        allowed = self.client.get(f"/v1/evidence?run_id={run_id}", headers={"Authorization": ADMIN})
        self.assertEqual(allowed.status_code, 200)
        self.assertGreaterEqual(len(allowed.json()["items"]), 1)
        huge = self.client.post("/v1/observations", content=b"x" * (16 * 1024 + 1))
        self.assertEqual(huge.status_code, 400)
        held = self.client.post("/v1/observations", json={"note": "hold"})
        self.assertEqual(held.json()["status"], "RECORDED_HOLD")
        self.assertFalse(held.json()["dispatch"])

    def test_lifecycle_drains_writes_and_readiness(self):
        drained = self.client.post("/v1/lifecycle", json={"action": "drain"}, headers={"Authorization": ADMIN})
        self.assertEqual(drained.json()["state"], "DRAINING")
        ready = self.client.get("/health/ready")
        self.assertEqual(ready.status_code, 503)
        live = self.client.get("/health/live")
        self.assertEqual(live.status_code, 200)
        self.assertFalse(live.json()["formal_approval"])
        self.assertFalse(live.json()["production_authorized"])
        blocked = self.client.post("/v1/projects", json={"name": "n", "purpose": "p"}, headers={"Authorization": ADMIN})
        self.assertEqual(blocked.status_code, 503)
        self.client.post("/v1/lifecycle", json={"action": "resume"}, headers={"Authorization": ADMIN})
        self.assertEqual(self.client.get("/health/ready").status_code, 200)

    def test_invalid_body_is_400_without_stack(self):
        response = self.client.post("/v1/projects", json={"name": ""}, headers={"Authorization": ADMIN})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_INPUT")
        self.assertNotIn("Traceback", response.text)


if __name__ == "__main__":
    unittest.main()

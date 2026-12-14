"""A malha não compartilha estado entre serviços."""
import unittest
import uuid
from fastapi.testclient import TestClient
from app.main import app
from services.catalog_app import store as catalog_store
from services.execution_app import store as execution_store
from services.evidence_app import store as evidence_store

from app.auth.identity import bearer

TOKEN = bearer("user-a", "tenant-a", ["admin", "author", "auditor"])


class MeshTests(unittest.TestCase):
    def test_services_do_not_share_storage(self):
        client = TestClient(app)
        created = client.post(
            "/v1/projects",
            json={"name": "Malha", "purpose": "isolamento"},
            headers={"Authorization": TOKEN, "Idempotency-Key": str(uuid.uuid4())},
        )
        project_id = created.json()["id"]
        self.assertIn(project_id, catalog_store.projects)
        self.assertNotIn(project_id, execution_store.projects)
        self.assertNotIn(project_id, evidence_store.projects)

        run = client.post(
            "/v1/runs",
            json={"agent_version": "1", "task": "ler fonte", "idempotency_key": str(uuid.uuid4())},
            headers={"Authorization": TOKEN},
        )
        run_id = run.json()["run_id"]
        self.assertIn(run_id, execution_store.runs)
        self.assertNotIn(run_id, catalog_store.runs)

        executed = client.post(f"/v1/runs/{run_id}/execute", headers={"Authorization": TOKEN})
        self.assertEqual(executed.status_code, 200, executed.text)
        evidence_id = executed.json()["evidence_id"]
        self.assertIn(evidence_id, evidence_store.evidence)
        self.assertNotIn(evidence_id, execution_store.evidence)

    def test_architecture_has_no_shared_database(self):
        body = TestClient(app).get("/v1/architecture").json()
        self.assertEqual(body["style"], "microservices")
        self.assertFalse(body["shared_database"])
        self.assertFalse(body["production_authorized"])
        names = {item["name"] for item in body["services"]}
        self.assertEqual(names, {"identity", "catalog", "execution", "approvals", "evidence", "tools"})
        self.assertTrue(all(item["status"] == "live" for item in body["services"]))
        self.assertIn("execution -> evidence", body["calls"])


if __name__ == "__main__":
    unittest.main()

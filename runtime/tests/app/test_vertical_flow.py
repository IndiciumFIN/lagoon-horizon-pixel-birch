"""Testes da aplicação integrada P01–P15 (escopo local)."""
import unittest
from fastapi.testclient import TestClient
from app.auth.identity import bearer
from app.main import app

TOKEN = bearer("user-a", "tenant-a", ["admin", "author", "auditor"])
OTHER = bearer("user-b", "tenant-b", ["admin"])
BAD = "Bearer bad|token"


class AppFlowTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health(self):
        r = self.client.get("/health/live")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["production_authorized"])
        self.assertFalse(r.json()["formal_approval"])

    def test_unauthenticated(self):
        r = self.client.post("/v1/projects", json={"name": "x", "purpose": "y"})
        self.assertEqual(r.status_code, 401)

    def test_invalid_token(self):
        r = self.client.post("/v1/projects", json={"name": "x", "purpose": "y"}, headers={"Authorization": BAD})
        self.assertEqual(r.status_code, 401)

    def test_vertical_read_flow(self):
        c = self.client
        p = c.post("/v1/projects", json={"name": "Projeto A", "purpose": "leitura"}, headers={"Authorization": TOKEN})
        self.assertEqual(p.status_code, 200)
        pid = p.json()["id"]
        a = c.post(f"/v1/projects/{pid}/agents", json={"spec": "read-agent"}, headers={"Authorization": TOKEN})
        self.assertEqual(a.status_code, 200)
        run = c.post("/v1/runs", json={"agent_version": "1", "task": "ler fonte", "idempotency_key": "k1"}, headers={"Authorization": TOKEN})
        self.assertEqual(run.status_code, 202)
        rid = run.json()["run_id"]
        ex = c.post(f"/v1/runs/{rid}/execute", headers={"Authorization": TOKEN})
        self.assertEqual(ex.status_code, 200)
        self.assertEqual(ex.json()["state"], "COMPLETED")
        self.assertFalse(ex.json()["result"]["external"])
        ev = c.get(f"/v1/evidence?run_id={rid}", headers={"Authorization": TOKEN})
        self.assertEqual(ev.status_code, 200)
        self.assertGreaterEqual(len(ev.json()["items"]), 1)

    def test_tenant_isolation(self):
        c = self.client
        p = c.post("/v1/projects", json={"name": "Isolado", "purpose": "teste"}, headers={"Authorization": TOKEN})
        pid = p.json()["id"]
        cross = c.get(f"/v1/projects/{pid}", headers={"Authorization": OTHER})
        self.assertEqual(cross.status_code, 404)

    def test_observations_hold(self):
        r = self.client.post("/v1/observations")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "RECORDED_HOLD")
        self.assertFalse(r.json()["dispatch"])

    def test_idempotency_conflict(self):
        c = self.client
        body = {"agent_version": "1", "task": "a", "idempotency_key": "same"}
        r1 = c.post("/v1/runs", json=body, headers={"Authorization": TOKEN})
        body2 = dict(body, task="diferente")
        r2 = c.post("/v1/runs", json=body2, headers={"Authorization": TOKEN})
        self.assertEqual(r1.status_code, 202)
        self.assertEqual(r2.status_code, 409)


if __name__ == "__main__":
    unittest.main()

"""P03: token assinado, recusa do token antigo e revogação."""
import unittest
from fastapi.testclient import TestClient
from app.auth.identity import IdentityAdapter, issue_token
from app.main import app


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_pipe_token_is_rejected_and_revocation_sticks(self):
        issued = self.client.post(
            "/v1/tokens",
            json={"subject": "user-a", "tenant_id": "tenant-a", "roles": ["admin"]},
        )
        self.assertEqual(issued.status_code, 200, issued.text)
        token = issued.json()["token"]
        jti = issued.json()["jti"]
        created = self.client.post(
            "/v1/projects",
            json={"name": "assinado", "purpose": "p03"},
            headers={"Authorization": "Bearer " + token},
        )
        self.assertEqual(created.status_code, 200, created.text)
        pipe = self.client.post(
            "/v1/projects",
            json={"name": "velho", "purpose": "p03"},
            headers={"Authorization": "Bearer user-a|tenant-a|admin|agents-cko|9999999999"},
        )
        self.assertEqual(pipe.status_code, 401)
        parts = token.split(".")
        forged = parts[0] + "." + parts[1] + "." + ("A" if not parts[2].startswith("A") else "B") + parts[2][1:]
        tampered = self.client.post(
            "/v1/projects",
            json={"name": "forjado", "purpose": "p03"},
            headers={"Authorization": "Bearer " + forged},
        )
        self.assertEqual(tampered.status_code, 401)
        expired, _claims = issue_token("user-a", "tenant-a", ["admin"], ttl=-10)
        self.assertIsNone(IdentityAdapter().authenticate("Bearer " + expired))
        revoked = self.client.post(
            "/v1/tokens/revoke",
            json={"jti": jti},
            headers={"Authorization": "Bearer " + token},
        )
        self.assertEqual(revoked.status_code, 200, revoked.text)
        again = self.client.post(
            "/v1/projects",
            json={"name": "revogado", "purpose": "p03"},
            headers={"Authorization": "Bearer " + token},
        )
        self.assertEqual(again.status_code, 401)


if __name__ == "__main__":
    unittest.main()

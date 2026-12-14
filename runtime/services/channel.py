"""Canal para um serviço: HTTP se houver URL, senão a aplicação em processo."""
import os
import httpx
from starlette.testclient import TestClient


class Channel:
    def __init__(self, env_name: str, app) -> None:
        self.env_name = env_name
        self.app = app
        self._local: TestClient | None = None

    @property
    def base_url(self) -> str:
        return os.getenv(f"AGCKO_{self.env_name}_URL", "").rstrip("/")

    @property
    def mode(self) -> str:
        return "http" if self.base_url else "in-process"

    def request(self, method: str, path: str, json: dict | None = None, headers: dict | None = None):
        headers = headers or {}
        if self.base_url:
            response = httpx.request(method, f"{self.base_url}{path}", json=json, headers=headers, timeout=3.0)
        else:
            if self._local is None:
                self._local = TestClient(self.app)
            response = self._local.request(method, path, json=json, headers=headers)
        try:
            body = response.json()
        except Exception:
            body = {"code": "BAD_GATEWAY", "message": "resposta inválida do serviço"}
        return response.status_code, body

    def health(self) -> dict:
        try:
            status, body = self.request("GET", "/health")
        except Exception:
            return {"service": self.env_name.lower(), "status": "down", "mode": self.mode}
        if status != 200 or not isinstance(body, dict):
            return {"service": self.env_name.lower(), "status": "down", "mode": self.mode}
        body["mode"] = self.mode
        return body

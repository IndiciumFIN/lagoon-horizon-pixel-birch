"""Configuração validada por ambiente. Sem segredos embutidos."""
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    oidc_issuer: str
    oidc_audience: str
    allow_external_effects: bool

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.getenv("AGCKO_ENV", "local")
        if env not in ("local", "staging", "test"):
            raise ValueError("unsupported environment")
        return cls(
            environment=env,
            database_url=os.getenv("AGCKO_DATABASE_URL", "sqlite:///agcko_local.db"),
            oidc_issuer=os.getenv("AGCKO_OIDC_ISSUER", ""),
            oidc_audience=os.getenv("AGCKO_OIDC_AUDIENCE", "agents-cko"),
            allow_external_effects=os.getenv("AGCKO_ALLOW_EXTERNAL", "0") == "1",
        )

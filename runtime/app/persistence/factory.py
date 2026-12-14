"""Abre memória ou PostgreSQL conforme o ambiente do processo."""
import os
from app.persistence.store import TenantStore


def open_store():
    url = os.getenv("AGCKO_DATABASE_URL", "")
    if not url:
        return TenantStore()
    from app.persistence.postgres_store import PostgresStore
    store = PostgresStore(url)
    script = os.getenv("AGCKO_MIGRATION", "")
    if script:
        store.migrate(script)
    return store

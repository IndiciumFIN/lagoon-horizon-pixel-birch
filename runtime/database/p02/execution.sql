CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.runs (
    run_id           text PRIMARY KEY,
    tenant_id        text NOT NULL,
    agent_version    text NOT NULL,
    task             text NOT NULL,
    idempotency_key  text NOT NULL,
    body_hash        text NOT NULL,
    state            text NOT NULL DEFAULT 'NEW',
    version          integer NOT NULL DEFAULT 1,
    result           jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_runs_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS app.outbox (
    outbox_id      text PRIMARY KEY,
    tenant_id      text NOT NULL,
    run_id         text NOT NULL,
    kind           text NOT NULL,
    payload        jsonb NOT NULL,
    dispatched_at  timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agcko_app') THEN
        CREATE ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    ELSE
        ALTER ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;

GRANT USAGE ON SCHEMA app TO agcko_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.runs, app.outbox TO agcko_app;

ALTER TABLE app.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.runs FORCE ROW LEVEL SECURITY;
ALTER TABLE app.outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.outbox FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_iso ON app.runs;
DROP POLICY IF EXISTS tenant_iso ON app.outbox;
CREATE POLICY tenant_iso ON app.runs
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY tenant_iso ON app.outbox
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

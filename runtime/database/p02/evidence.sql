CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.evidence (
    evidence_id  text PRIMARY KEY,
    tenant_id    text NOT NULL,
    run_id       text NOT NULL,
    kind         text NOT NULL,
    digest       text NOT NULL,
    payload      jsonb NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agcko_app') THEN
        CREATE ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    ELSE
        ALTER ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;

GRANT USAGE ON SCHEMA app TO agcko_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.evidence TO agcko_app;

ALTER TABLE app.evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.evidence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_iso ON app.evidence;
CREATE POLICY tenant_iso ON app.evidence
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

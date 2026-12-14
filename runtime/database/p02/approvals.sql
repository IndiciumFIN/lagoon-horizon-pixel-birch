CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.approvals (
    approval_id  text PRIMARY KEY,
    tenant_id    text NOT NULL,
    requester    text NOT NULL,
    subject_ref  text NOT NULL,
    digest       text NOT NULL,
    state        text NOT NULL DEFAULT 'PENDING',
    decision     text,
    reason       text,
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
GRANT SELECT, INSERT, UPDATE, DELETE ON app.approvals TO agcko_app;

ALTER TABLE app.approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.approvals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_iso ON app.approvals;
CREATE POLICY tenant_iso ON app.approvals
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.projects (
    project_id      text PRIMARY KEY,
    tenant_id       text NOT NULL,
    name            text NOT NULL,
    classification  text NOT NULL,
    purpose         text NOT NULL,
    state           text NOT NULL DEFAULT 'DRAFT',
    version         integer NOT NULL DEFAULT 1,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_projects_state CHECK (state IN ('DRAFT','ACTIVE','RETIRED'))
);

CREATE TABLE IF NOT EXISTS app.agent_versions (
    agent_id     text NOT NULL,
    version      text NOT NULL,
    tenant_id    text NOT NULL,
    project_id   text NOT NULL,
    spec_digest  text NOT NULL,
    state        text NOT NULL DEFAULT 'DRAFT',
    PRIMARY KEY (agent_id, version)
);

CREATE TABLE IF NOT EXISTS app.idempotency (
    tenant_id   text NOT NULL,
    operation   text NOT NULL,
    idem_key    text NOT NULL,
    body_hash   text NOT NULL,
    response    jsonb NOT NULL,
    PRIMARY KEY (tenant_id, operation, idem_key)
);

CREATE TABLE IF NOT EXISTS app.audit_events (
    event_id     text PRIMARY KEY,
    tenant_id    text NOT NULL,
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
GRANT SELECT, INSERT, UPDATE, DELETE ON app.projects, app.agent_versions, app.idempotency, app.audit_events TO agcko_app;

ALTER TABLE app.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.projects FORCE ROW LEVEL SECURITY;
ALTER TABLE app.agent_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.agent_versions FORCE ROW LEVEL SECURITY;
ALTER TABLE app.idempotency ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.idempotency FORCE ROW LEVEL SECURITY;
ALTER TABLE app.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.audit_events FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_iso ON app.projects;
DROP POLICY IF EXISTS tenant_iso ON app.agent_versions;
DROP POLICY IF EXISTS tenant_iso ON app.idempotency;
DROP POLICY IF EXISTS tenant_iso ON app.audit_events;

CREATE POLICY tenant_iso ON app.projects
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY tenant_iso ON app.agent_versions
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY tenant_iso ON app.idempotency
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY tenant_iso ON app.audit_events
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

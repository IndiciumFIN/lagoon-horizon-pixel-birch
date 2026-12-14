-- Agents-CKO operational foundation (candidate).
-- Não altera DAT-005 canônico. Aplica somente em banco isolado.
-- formal_approval = false; production_authorized = false.

BEGIN;

CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.tenants (
    tenant_id   uuid PRIMARY KEY,
    name        text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.projects (
    project_id      uuid PRIMARY KEY,
    tenant_id       uuid NOT NULL REFERENCES app.tenants(tenant_id),
    name            text NOT NULL,
    classification  text NOT NULL,
    purpose         text NOT NULL,
    state           text NOT NULL DEFAULT 'DRAFT',
    version         integer NOT NULL DEFAULT 1,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_projects_state CHECK (state IN ('DRAFT','ACTIVE','RETIRED'))
);

CREATE TABLE IF NOT EXISTS app.agent_versions (
    agent_id     uuid NOT NULL,
    version      text NOT NULL,
    tenant_id    uuid NOT NULL REFERENCES app.tenants(tenant_id),
    project_id   uuid NOT NULL REFERENCES app.projects(project_id),
    spec_digest  text NOT NULL,
    state        text NOT NULL DEFAULT 'DRAFT',
    PRIMARY KEY (agent_id, version)
);

CREATE TABLE IF NOT EXISTS app.runs (
    run_id            uuid PRIMARY KEY,
    tenant_id         uuid NOT NULL REFERENCES app.tenants(tenant_id),
    agent_version     text NOT NULL,
    task              text NOT NULL,
    idempotency_key   text NOT NULL,
    body_hash         text NOT NULL,
    state             text NOT NULL DEFAULT 'NEW',
    result            jsonb,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_runs_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS app.evidence (
    evidence_id  uuid PRIMARY KEY,
    tenant_id    uuid NOT NULL REFERENCES app.tenants(tenant_id),
    run_id       uuid NOT NULL REFERENCES app.runs(run_id),
    kind         text NOT NULL,
    digest       text NOT NULL,
    payload      jsonb NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.audit_events (
    event_id         text PRIMARY KEY,
    tenant_id        uuid NOT NULL,
    correlation_id   text NOT NULL,
    kind             text NOT NULL,
    digest           text NOT NULL,
    payload          jsonb NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE app.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.evidence ENABLE ROW LEVEL SECURITY;

COMMIT;

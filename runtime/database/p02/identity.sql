CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.revocations (
    jti         text PRIMARY KEY,
    revoked_at  timestamptz NOT NULL DEFAULT now()
);

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agcko_app') THEN
        CREATE ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    ELSE
        ALTER ROLE agcko_app LOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;

GRANT USAGE ON SCHEMA app TO agcko_app;
GRANT SELECT, INSERT ON app.revocations TO agcko_app;

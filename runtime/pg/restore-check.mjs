import { PGlite } from "@electric-sql/pglite";

const dir = process.argv[2];
const table = process.argv[3] || "app.projects";
if (!dir) {
  console.error("uso: restore-check.mjs <dir> [table]");
  process.exit(1);
}
const db = await PGlite.create(dir);
const dump = await db.dumpDataDir();
const bytes = dump instanceof Uint8Array
  ? dump
  : dump?.tarball instanceof Uint8Array
    ? dump.tarball
    : new Uint8Array(await dump.arrayBuffer());
await db.close();
const restored = await PGlite.create({ loadDataDir: new Blob([bytes]) });
await restored.exec("SET ROLE agcko_app");
await restored.exec("SELECT set_config('app.tenant_id', '', false)");
const unset = await restored.query(`SELECT count(*)::int AS n FROM ${table}`);
await restored.exec("SELECT set_config('app.tenant_id', 'tenant-a', false)");
const tenantA = await restored.query(`SELECT count(*)::int AS n FROM ${table}`);
await restored.exec("SELECT set_config('app.tenant_id', 'tenant-b', false)");
const tenantB = await restored.query(`SELECT count(*)::int AS n FROM ${table}`);
await restored.close();
console.log(JSON.stringify({
  bytes: bytes.length,
  unset: unset.rows[0].n,
  tenantA: tenantA.rows[0].n,
  tenantB: tenantB.rows[0].n,
}));

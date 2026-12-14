import { readFileSync } from "node:fs";
import { PGlite } from "@electric-sql/pglite";
import { PGLiteSocketServer } from "@electric-sql/pglite-socket";

const dir = process.argv[2];
const port = Number(process.argv[3]);
const sqlPath = process.argv[4];
if (!dir || !port) {
  console.error("uso: server.mjs <dir> <port> [sql]");
  process.exit(1);
}
const db = await PGlite.create(dir);
if (sqlPath) {
  await db.exec(readFileSync(sqlPath, "utf8"));
}
const server = new PGLiteSocketServer({
  db,
  port,
  host: "127.0.0.1",
  maxConnections: 20,
});
await server.start();
console.log(`listening ${port}`);

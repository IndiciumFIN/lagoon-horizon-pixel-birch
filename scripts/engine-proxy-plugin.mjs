import http from "node:http";

/** Reverse proxy so the console talks to the local FastAPI gateway. */
function proxyEngine(req, res, next) {
  const raw = req.url ?? "";
  const pathOnly = raw.split("?", 1)[0] ?? "";
  if (!pathOnly.startsWith("/engine")) {
    next();
    return;
  }
  const targetPath = raw.slice("/engine".length) || "/";
  const proxyReq = http.request(
    {
      hostname: "127.0.0.1",
      port: 8090,
      path: targetPath,
      method: req.method,
      headers: { ...req.headers, host: "127.0.0.1:8090" },
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode ?? 502, proxyRes.headers);
      proxyRes.pipe(res);
    },
  );
  proxyReq.on("error", () => {
    if (!res.headersSent) {
      res.writeHead(503, { "content-type": "application/json" });
    }
    res.end(JSON.stringify({ code: "ENGINE_DOWN" }));
  });
  req.pipe(proxyReq);
}

export function engineProxyPlugin() {
  return {
    name: "app-builder:engine-proxy",
    configureServer(server) {
      server.middlewares.use(proxyEngine);
    },
    configurePreviewServer(server) {
      server.middlewares.use(proxyEngine);
    },
  };
}

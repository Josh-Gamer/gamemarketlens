// Task-only loopback server. Never loads project environment or provider configuration.
import { createServer } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, configFile: false, envDir: false, plugins: [react(), tailwindcss(), {
    name: "loading-acceptance-only",
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        const path = (req.url || "").split("?")[0];
        if (path === "/" || ["/account", "/login", "/library", "/research", "/methodology"].includes(path) ||
            /^\/reports\/report-[0-9a-f]{12}$/.test(path)) req.url = "/tools/stable-loading-smoke.html";
        next();
      });
    }
  }],
  server: { host: "127.0.0.1", port: 19785, strictPort: true, hmr: false }, clearScreen: false
});
await server.listen();
console.log("OFFLINE_LOADING_URL=http://127.0.0.1:19785/account");
process.on("SIGINT", async () => { await server.close(); process.exit(0); });
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });

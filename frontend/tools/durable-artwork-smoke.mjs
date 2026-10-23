// Loopback fixture only. Never loads project environment or production config.
import { createServer } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
const port = Number(process.argv[2] ?? "19805");
if (!Number.isSafeInteger(port) || port < 1024 || port > 65535) throw new Error("Invalid loopback port");
const server = await createServer({
  root: fileURLToPath(new URL("../", import.meta.url)), configFile: false, envDir: false,
  optimizeDeps: { entries: ["tools/durable-artwork-smoke.html"] },
  plugins: [react(), tailwindcss(), {
    name: "durable-artwork-offline-only",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if ((req.url || "").split("?")[0] === "/artwork-review") {
          req.url = "/tools/durable-artwork-smoke.html";
          res.setHeader("Cache-Control", "no-store");
        }
        next();
      });
    }
  }],
  server: { host: "127.0.0.1", port, strictPort: true, hmr: false }, clearScreen: false
});
await server.listen();
console.log(`OFFLINE_ARTWORK_URL=http://127.0.0.1:${port}/artwork-review`);
process.on("SIGINT", async () => { await server.close(); process.exit(0); });
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });

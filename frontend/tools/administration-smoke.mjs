// Task-only, loopback-only management fixture. No environment or production config.
import { createServer } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
const server = await createServer({
  root: fileURLToPath(new URL("../", import.meta.url)), configFile: false, envDir: false,
  optimizeDeps: { entries: ["tools/administration-smoke.html"] },
  plugins: [react(), tailwindcss()],
  server: { host: "127.0.0.1", port: process.argv.includes("--port=5173") ? 5173 : 19785,
    strictPort: true, hmr: false }, clearScreen: false
});
await server.listen();
console.log("MANAGEMENT_FIXTURE_URL=" + new URL("tools/administration-smoke.html", server.resolvedUrls.local[0]));
process.on("SIGINT", async () => { await server.close(); process.exit(0); });
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });

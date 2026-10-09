// Explicit localhost fixture server. No project config or .env loading.
import { createServer } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../", import.meta.url));
const server = await createServer({
  root, configFile: false, envDir: false,
  optimizeDeps: { entries: ["tools/r5-account-smoke.html"] }, plugins: [react()],
  server: { host: "127.0.0.1", port: 0, strictPort: true, hmr: false },
  clearScreen: false
});
await server.listen();
const address = server.httpServer.address();
console.log("R5_FIXTURE_URL=http://127.0.0.1:" + address.port + "/tools/r5-account-smoke.html");
process.on("SIGINT", async () => { await server.close(); process.exit(0); });
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });

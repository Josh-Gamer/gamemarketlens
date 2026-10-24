// Loopback-only; no project environment, proxy or production configuration.
import { createServer } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
const port = Number(process.argv[2] ?? "19811");
if (!Number.isSafeInteger(port) || port < 1024 || port > 65535) throw new Error("Invalid port");
const server = await createServer({
  root: fileURLToPath(new URL("../", import.meta.url)), configFile: false, envDir: false,
  optimizeDeps: { entries: ["tools/news-reader-smoke.html"] },
  plugins: [react(), tailwindcss()], server: { host: "127.0.0.1", port, strictPort: true, hmr: false }, clearScreen: false
});
await server.listen();
console.log("OFFLINE_NEWS_URL=http://127.0.0.1:" + port + "/tools/news-reader-smoke.html");
process.on("SIGINT", async () => { await server.close(); process.exit(0); });
process.on("SIGTERM", async () => { await server.close(); process.exit(0); });

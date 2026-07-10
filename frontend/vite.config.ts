import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendOrigin = env.VITE_GMI_BACKEND_ORIGIN || "http://127.0.0.1:8000";

  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        "/api": {
          target: backendOrigin,
          changeOrigin: true
        }
      }
    },
    test: {
      css: true,
      environment: "jsdom",
      setupFiles: "./src/test/setup.ts"
    }
  };
});

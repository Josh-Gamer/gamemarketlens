import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vitest/config";
import { loadEnv } from "vite";
import { webBundlePlugin } from "./src/build/webBundle";

// All retained frontend tests belong to the supported report application.
export default defineConfig(({ mode }) => {
  // Explicit startup profiles and tests consume only their supplied public values.
  const explicitProfile = Object.hasOwn(process.env, "VITE_GMI_APP_PROFILE");
  const isolated = mode === "test" || explicitProfile;
  const env = isolated ? process.env : loadEnv(mode, process.cwd(), "VITE_");
  const backendOrigin = env.VITE_GMI_BACKEND_ORIGIN || "http://127.0.0.1:8000";

  return {
    envDir: isolated ? false : undefined,
    plugins: [react(), tailwindcss(), webBundlePlugin()],
    build: { manifest: true, assetsInlineLimit: 0 },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: env.VITE_GMI_APP_PROFILE === "protected" ? undefined : {
        "/api": {
          target: backendOrigin,
          changeOrigin: true
        }
      }
    },
    test: {
      css: true,
      environment: "jsdom",
      setupFiles: "./src/test/setup.ts",
      projects: [
        {
          extends: true,
          test: {
            name: "reports"
          }
        }
      ]
    }
  };
});

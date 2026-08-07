import { copyFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";

import { defineConfig } from "vite";

export default defineConfig(({ mode }) => {
  const acceptance = mode === "acceptance";
  const outDir = acceptance ? "dist/chromium-test" : "dist/chromium";
  return {
    publicDir: false,
    resolve: {
      alias: {
        "#page-identity": resolve(
          __dirname,
          acceptance
            ? "src/adapters/offlineAcceptanceEntry.ts"
            : "src/adapters/productionIdentity.ts"
        )
      }
    },
    define: {
      __GMI_OFFLINE_ACCEPTANCE__: JSON.stringify(acceptance)
    },
    build: {
      modulePreload: { polyfill: false },
      emptyOutDir: true,
      outDir,
      sourcemap: false,
      rollupOptions: {
        input: {
          popup: resolve(__dirname, "popup.html"),
          worker: resolve(__dirname, "src/background/worker.ts")
        },
        output: {
          entryFileNames: "assets/[name].js",
          chunkFileNames: "assets/[name].js",
          assetFileNames: "assets/[name][extname]"
        }
      }
    },
    plugins: [{
      name: "gmi-extension-static-files",
      closeBundle() {
        mkdirSync(outDir, { recursive: true });
        copyFileSync(
          acceptance ? "manifests/chromium-test/manifest.json" : "manifests/chromium/manifest.json",
          `${outDir}/manifest.json`
        );
        if (acceptance) {
          copyFileSync("test-fixtures/steam-product.html", `${outDir}/offline-acceptance.html`);
        }
      }
    }]
  };
});
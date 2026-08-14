import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

import { defineConfig } from "vite";

const iconFileNames = [
  "gmi-mark-16.png",
  "gmi-mark-32.png",
  "gmi-mark-48.png",
  "gmi-mark-128.png"
] as const;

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
        mkdirSync(`${outDir}/icons`, { recursive: true });
        copyFileSync(
          acceptance ? "manifests/chromium-test/manifest.json" : "manifests/chromium/manifest.json",
          `${outDir}/manifest.json`
        );
        for (const iconFileName of iconFileNames) {
          copyFileSync(
            `icons/${iconFileName}`,
            `${outDir}/icons/${iconFileName}`
          );
        }
        const popupPath = `${outDir}/popup.html`;
        const popupHtml = readFileSync(popupPath, "utf8");
        const inlineMark = `src="data:image/png;base64,${readFileSync("icons/gmi-mark-48.png").toString("base64")}"`;
        if (popupHtml.split(inlineMark).length !== 2) {
          throw new Error("Expected exactly one canonical inline popup mark.");
        }
        writeFileSync(
          popupPath,
          popupHtml.replace(inlineMark, 'src="icons/gmi-mark-48.png"'),
          "utf8"
        );
        if (acceptance) {
          copyFileSync("test-fixtures/steam-product.html", `${outDir}/offline-acceptance.html`);
        }
      }
    }]
  };
});

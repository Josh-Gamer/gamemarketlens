import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { configDefaults, defineConfig } from "vitest/config";
import { loadEnv } from "vite";
import { webBundlePlugin } from "./src/build/webBundle";

// Only reviewed legacy suites leave the reports/compatibility group. New suites
// stay in reports by default until their ownership is explicitly reviewed.
const legacyTests = [
  "src/App.test.tsx",
  "src/AppAutomaticReportAnnouncement.test.tsx",
  "src/CompletedResultPanel.test.tsx",
  "src/CustomAnalysis.test.tsx",
  "src/HistoricalDecisionContextView.test.tsx",
  "src/ManualIntakeBlockerNavigation.test.tsx",
  "src/ManualIntakeCandidateCards.test.tsx",
  "src/ManualIntakeCandidateFind.test.tsx",
  "src/ManualIntakeCandidateSorting.test.tsx",
  "src/ManualIntakeSelectedReviewActions.test.tsx",
  "src/ManualIntakeSteamNewsLifecycle.test.tsx",
  "src/ManualIntakeWorkspace.test.tsx",
  "src/ProjectRecordsWorkspace.test.tsx",
  "src/SavedWorkWorkspace.test.tsx",
  "src/SteamNewsSourceCandidatePanel.test.tsx",
  "src/StructuredResultReview.test.tsx",
  "src/analystDecisionBrief.test.ts",
  "src/api.custom.test.ts",
  "src/decisionContinuity.test.ts",
  "src/historicalDecisionContext.test.ts",
  "src/manualIntake.test.ts",
  "src/manualIntakeDraft.test.ts",
  "src/manualIntakeFileImport.test.ts",
  "src/manualIntakeSorting.test.ts",
  "src/manualIntakeWorkspaceScope.test.ts",
  "src/resultDecisionTriage.test.ts",
  "src/resultReview.test.ts",
  "src/resultShortlist.test.ts",
  "src/savedContextHandoff.test.ts",
  "src/steamNewsSourceCandidates.test.ts"
];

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
            name: "reports",
            exclude: [...configDefaults.exclude, ...legacyTests]
          }
        },
        {
          extends: true,
          test: {
            name: "legacy",
            include: legacyTests
          }
        }
      ]
    }
  };
});

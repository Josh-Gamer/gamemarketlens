import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { AppThemeProvider } from "./theme/AppThemeProvider";
import "./styles/tokens.css";
import "./styles/global.css";
import "./styles.css";
// Shared primitives are scoped; this stylesheet deliberately omits Preflight.
import "./styles/game-market-lens.css";

if (!import.meta.env.DEV) {
  throw new Error("Legacy workbench is available only in local development.");
}

const root = document.getElementById("root");
if (!root) throw new Error("React root element was not found.");

if (import.meta.env.DEV) {
  const { default: LegacyWorkbenchApp } = await import("./LegacyWorkbenchApp");
  createRoot(root).render(
    <StrictMode>
      <AppThemeProvider>
        <p role="note">
          Legacy workbench — local development and historical-data access.
          Not part of hosted v1.0.
        </p>
        <LegacyWorkbenchApp />
      </AppThemeProvider>
    </StrictMode>
  );
}

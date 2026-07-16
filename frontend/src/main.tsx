import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import { AppThemeProvider } from "./theme/AppThemeProvider";
import "./styles/tokens.css";
import "./styles/global.css";
import "./styles.css";

const root = document.getElementById("root");

if (!root) {
  throw new Error("React root element was not found.");
}

createRoot(root).render(
  <StrictMode>
    <AppThemeProvider>
      <App />
    </AppThemeProvider>
  </StrictMode>
);

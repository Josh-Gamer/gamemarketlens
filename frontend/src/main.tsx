import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import { resolveApplicationProfile } from "./applicationProfile";
import { BffTransport } from "./bffTransport";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AppThemeProvider } from "./theme/AppThemeProvider";
import "./styles/tokens.css";
import "./styles/global.css";
import "./styles.css";

const root = document.getElementById("root");

if (!root) {
  throw new Error("React root element was not found.");
}

function startupContent() {
  try {
    const profile = resolveApplicationProfile(
      import.meta.env.VITE_GMI_APP_PROFILE, import.meta.env.VITE_GMI_API_BASE, window.location
    );
    if (profile.kind === "local") return <App />;
    const account = new AccountSession(new BffTransport(profile));
    return <AccountSessionBoundary account={account}><App /></AccountSessionBoundary>;
  } catch {
    return <main><h1>Application configuration unavailable</h1>
      <p role="alert">The application could not start with this configuration. No API request was made.</p></main>;
  }
}

const content = startupContent();
createRoot(root).render(
  <StrictMode>
    <AppThemeProvider>{content}</AppThemeProvider>
  </StrictMode>
);

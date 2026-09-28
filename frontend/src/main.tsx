import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import { resolveApplicationProfile } from "./applicationProfile";
import { BffTransport } from "./bffTransport";
import { AccountSession } from "./accountSession";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import "./styles/game-market-lens.css";
import "./styles/workspaces.css";
import { InterfaceLanguageProvider, UiText } from "./i18n/InterfaceLanguage";
import "./styles/interface-language.css";
import { AppearanceProvider, initializeAppearance } from "./appearance/Appearance";
import "./styles/appearance.css";

initializeAppearance();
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
    return <AccountSessionProvider account={account}><App /></AccountSessionProvider>;
  } catch {
    return <main><h1><UiText text={"Application configuration unavailable"} /></h1>
      <p role="alert"><UiText text={"The application could not start with this configuration. No API request was made."} /></p></main>;
  }
}

const content = startupContent();
createRoot(root).render(
  <StrictMode><AppearanceProvider><InterfaceLanguageProvider>{content}</InterfaceLanguageProvider></AppearanceProvider></StrictMode>
);

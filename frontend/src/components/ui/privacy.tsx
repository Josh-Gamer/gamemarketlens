import { createContext } from "react";
import type { AccountSession } from "../../accountSession";

// Presentation-only subscription to the existing owner. This never creates a session.
export const PortalSessionContext = createContext<AccountSession | null>(null);

export const GMI_ORIGIN = "http://127.0.0.1:5173" as const;
export const GMI_TARGETS = [
  { id: "local", name: "Local GameMarketLens (development)", origin: GMI_ORIGIN },
  { id: "protected-local", name: "Protected local GameMarketLens (development)", origin: "https://g18f.localhost:8443" },
  { id: "hosted", name: "GameMarketLens official website", origin: "https://gamemarketlens.com" }
] as const;
export type GmiTarget = typeof GMI_TARGETS[number];
export const LOCAL_GMI_TAB_PATTERNS = [
  "http://127.0.0.1:5173/*", "https://g18f.localhost:8443/*"
] as const;
export const GMI_TAB_PATTERNS = GMI_TARGETS.map((target) => `${target.origin}/*`);
export function gmiTarget(id: unknown): GmiTarget | null {
  return GMI_TARGETS.find((target) => target.id === id) ?? null;
}
export const HANDOFF_PROTOCOL = "gmi_steam_page_handoff_v1" as const;
export const CAPTURE_PROTOCOL = "steam_store_browser_parser_capsule_v1" as const;
export const BRIDGE_MESSAGE_TYPE = "gmi.steam-page-handoff.capture.v1" as const;

export interface PageIdentity {
  appId: number;
  pageUrl: string;
}

export interface PairingMarker {
  handoff_protocol: typeof HANDOFF_PROTOCOL;
  capture_protocol: typeof CAPTURE_PROTOCOL;
  pairing_id: string;
  bridge_nonce: string;
  steam_app_id: number;
  research_object_revision: number;
  expires_at: string;
}

export interface CaptureSuccess {
  ok: true;
  inside_before_url: string;
  inside_after_url: string;
  page_html: string;
}

export interface CaptureFailure {
  ok: false;
  code: "capture_structure_unavailable" | "capture_too_large" | "page_navigated" | "page_not_english";
}

export type CaptureAttempt = CaptureSuccess | CaptureFailure;

export interface BridgeMessage {
  type: typeof BRIDGE_MESSAGE_TYPE;
  handoff_protocol: typeof HANDOFF_PROTOCOL;
  capture_protocol: typeof CAPTURE_PROTOCOL;
  pairing_id: string;
  bridge_nonce: string;
  steam_app_id: number;
  research_object_revision: number;
  page_url: string;
  page_html: string;
}

export type SendCode =
  | "sent"
  | "ready"
  | "delivery_unconfirmed"
  | "login_required"
  | "verification_required"
  | "access_failed"
  | "unsupported_page"
  | "age_check_incomplete"
  | "wrong_app_id"
  | "no_paired_gmi_tab"
  | "multiple_paired_gmi_tabs"
  | "pairing_expired"
  | "capture_too_large"
  | "capture_structure_unavailable"
  | "page_not_english"
  | "page_navigated"
  | "worker_interrupted";

export interface SendResult {
  ok: boolean;
  code: SendCode;
  message: string;
}

export interface TabReference {
  id: number;
  url: string;
}

export type PageCheck = { ok: true; appId: number; pageUrl: string } | {
  ok: false; code: "unsupported_page" | "age_check_incomplete" | "wrong_app_id" |
    "login_required" | "verification_required" | "access_failed" |
    "capture_structure_unavailable" | "page_not_english" | "page_navigated";
};

export interface HandoffPort {
  activeTab(): Promise<TabReference | null>;
  inspect(tabId: number): Promise<PageCheck>;
  capture(tabId: number): Promise<CaptureAttempt>;
  gmiTabs(): Promise<Array<Pick<TabReference, "id">>>;
  marker(tabId: number): Promise<unknown>;
  post(tabId: number, message: BridgeMessage): Promise<boolean>;
}

export interface PageIdentityAdapter {
  resolve(rawUrl: string): PageIdentity | null;
}

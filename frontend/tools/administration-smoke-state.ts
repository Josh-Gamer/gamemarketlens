// Synthetic local acceptance only. No database, provider, Auth0 or TLS claim.
import { notificationFixture, notificationData } from "./administration-notifications-smoke";
import { riskData, riskEnabled } from "./administration-risk-smoke";
import { webAccountingFixture, webAccountingData } from "./administration-web-smoke";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, Guard } from "../src/bffWire";
import type { AllowanceSubmission } from "../src/administrationAllowanceWire";
import type { AccountQuery } from "../src/administrationAccountWire";
import { accountPage } from "../src/test/administrationAccountFixture";
import type { ManualRequest } from "../src/administrationRecoveryWire";
import { adminAllowance,
  adminAllowanceReceipt } from "../src/test/administrationAllowanceFixture";
import { assessedAdmission } from "../src/test/administrationAssessedFixture";
import { ADMIN_NOW, ADMIN_OWNER, adminSession, adminIncident, adminAttention, adminOperation,
  adminAdmission, adminTimeline } from "../src/test/administrationFixtures";

export const fixture = {
  calls: [] as string[], listeners: new Set<() => void>(), readFailure: false, denied: false,
  fresh: true, manual: false, read: false, noticeRead: false, loseNextWrite: false, signedIn: true,
  sensitiveUntil: Date.now() + 300_000, legacyAccess: false,
  allowances: new Map<string, typeof adminAllowance>(),
  receipts: new Map<string, ReturnType<typeof adminAllowanceReceipt>>(),
  manualRequest: null as ManualRequest | null
};
export const notify = () => fixture.listeners.forEach(listener => listener());
function allowanceFor(owner: string) {
  const now = Date.now(), day = new Date(now).toISOString().slice(0, 10);
  const starts_at = day + "T00:00:00Z";
  const resets_at = new Date(Date.parse(starts_at) + 86_400_000).toISOString();
  return fixture.allowances.get(owner) ?? { ...structuredClone(adminAllowance), target_user_id: owner,
    day, observed_at: new Date(now).toISOString(), usage: { ...structuredClone(adminAllowance.usage),
      owner_user_id: owner, window: { day, starts_at, resets_at } } };
}
const failure = (code: string, status: number | null, uncertain = false) =>
  ({ ok: false, failure: { code, status, outcomeUncertain: uncertain } } as const);
export class AdministrationFixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal);
    fixture.calls.push(operation); notify();
    const managementData = operation.startsWith("administration") &&
      operation !== "administrationAccess" && operation !== "administrationReauthenticate";
    if ((fixture.denied && operation.startsWith("administration")) || (!fixture.fresh && managementData)) {
      permit.deny?.(403); return failure("access_denied", 403);
    }
    if (fixture.readFailure && ["administrationAccounts", "administrationAdmission", "allowanceNotices", "administrationNotifications", "administrationNotificationStatus"].includes(operation))
      return failure("service_unavailable", 503);
    if (["administrationAllowancePreview", "administrationAllowanceChange", "administrationRecoveryCheck",
      "administrationWebMoneyRecover", "administrationWebQuoteApply", "administrationRiskReview"].includes(operation) &&
      (fixture.legacyAccess || Date.now() >= fixture.sensitiveUntil)) return failure("access_denied", 403);
    let data: unknown = webAccountingFixture.enabled ? webAccountingData(operation, options.body) : undefined;
    if (data === undefined && riskEnabled) data = riskData(operation, options.body);
    if (data === undefined && notificationFixture.enabled) data = notificationData(operation, options.body);
    if (data !== undefined && ["administrationNotificationApply", "administrationRiskReview", "administrationWebMoneyRecover",
      "administrationWebQuoteApply"].includes(operation) && fixture.loseNextWrite) {
      fixture.loseNextWrite = false; return failure("network_unavailable", null, true);
    }
    if (data === undefined) switch (operation) {
      case "session": data = fixture.signedIn ? { ...adminSession, session_policy: "r5-research-idle3600-absolute14400-v3",
        revocation_intents_enabled: false, account_email: "admin@synthetic.example.invalid" }
        : { authenticated: false, session: null, csrf_token: null }; break;
      case "capabilities": data = { public_sign_up_enabled: false }; break;
      case "sessions": data = { sessions: [{ ...adminSession.session, is_current: true, browser_family: "chrome", operating_system_family: "windows" }] }; break;
      case "administrationAccess": {
        const now = Date.now();
        data = { capabilities: ["adjust_allowance", "manual_recovery", "observe"],
          reauthenticated: fixture.fresh, notifications_enabled: notificationFixture.enabled,
          web_accounting_enabled: webAccountingFixture.enabled,
          ...(riskEnabled ? { risk_inventory_enabled: true } : {}),
          ...(!fixture.legacyAccess ? { observed_at: new Date(now).toISOString(),
            sensitive_expires_at: fixture.fresh && fixture.sensitiveUntil > now
              ? new Date(fixture.sensitiveUntil).toISOString() : null } : {}) };
        break;
      }
      case "administrationSummary": data = { observed_at: ADMIN_NOW, has_unread: !fixture.read }; break;
      case "administrationIncidents": data = { observed_at: ADMIN_NOW, items: [{ ...adminIncident, acknowledged_revision: fixture.read ? 1 : 0 }], next_cursor: null }; break;
      case "administrationOperation": data = adminOperation; break;
      case "administrationAdmission": data = webAccountingFixture.mode.startsWith("assessed") ? assessedAdmission() : { ...adminAdmission, long_term_exempt: false,
        observed_at: new Date().toISOString(),
        daily: { window: allowanceFor(ADMIN_OWNER).usage.window, policy: allowanceFor(ADMIN_OWNER).policy, usage: allowanceFor(ADMIN_OWNER).usage,
          allowance: allowanceFor(ADMIN_OWNER).revision ? { revision: allowanceFor(ADMIN_OWNER).revision, values: allowanceFor(ADMIN_OWNER).current } : null },
        cooldown: { ...adminAdmission.cooldown, personal_basis: "public_product_failures" } }; break;
      case "administrationTimeline": data = adminTimeline; break;
      case "administrationAttention": data = { ...adminAttention, acknowledged_revision: fixture.read ? 1 : 0,
        acknowledged_mask: fixture.read ? 3 : 0, unread: !fixture.read }; break;
      case "administrationAcknowledge":
        fixture.read = true; data = { incident_id: adminIncident.incident_id, acknowledged_revision: 1, acknowledged_mask: 3 }; break;
      case "administrationAccounts": data = accountPage(options.body as AccountQuery); break;
      case "administrationAllowanceRead": {
        const owner = (options.body as { target_user_id: string }).target_user_id;
        data = allowanceFor(owner); break;
      }
      case "administrationAllowancePreview": data = adminAllowanceReceipt(options.body as AllowanceSubmission); break;
      case "administrationAllowanceChange": {
        const packet = options.body as AllowanceSubmission;
        const owner = packet.change.target_user_id;
        if (!fixture.receipts.has(packet.change.request_id)) {
          const current = allowanceFor(owner), receipt = adminAllowanceReceipt(packet);
          fixture.receipts.set(packet.change.request_id, receipt);
          fixture.allowances.set(owner, { ...current, current: receipt.proposed,
            revision: receipt.next_revision, snapshot_sha256: "b".repeat(64) });
        }
        data = fixture.receipts.get(packet.change.request_id);
        if (fixture.loseNextWrite) { fixture.loseNextWrite = false; return failure("network_unavailable", null, true); }
        break;
      }
      case "administrationRecoveryPreview": data = {
        target: options.body, owner_user_id: ADMIN_OWNER, policy_version: "manual-response-review-v1", enabled: fixture.manual,
        observed_at: ADMIN_NOW, held_units: 287076000, slot_released: true, response_available: true,
        automatic_active: false, manual_requests: fixture.manualRequest ? 1 : 0, pending_request: false,
        next_allowed_at: fixture.manualRequest ? "2026-10-11T02:00:00Z" : null, snapshot_sha256: "a".repeat(64)
      }; break;
      case "administrationRecoveryCheck": fixture.manualRequest = options.body as ManualRequest;
        if (fixture.loseNextWrite) { fixture.loseNextWrite = false; return failure("network_unavailable", null, true); }
        data = manualResult(); break;
      case "administrationRecoveryStatus": data = manualResult(); break;
      case "allowanceNotices": data = { observed_at: ADMIN_NOW, unread_count: fixture.noticeRead ? 0 : 1,
        items: [{ notification_id: "00000000-0000-0000-0000-000000000051", created_at: ADMIN_NOW,
          acknowledged_at: fixture.noticeRead ? ADMIN_NOW : null, day: "2026-10-11",
          policy_version: adminAllowance.policy.version, previous: adminAllowance.current,
          proposed: { successful_reports: 6, paid_attempts: 9, risk_units: 11000000000 },
          expires_at: "2026-10-12T00:00:00Z", revision: 1, reason: "service_incident" }], next_cursor: null }; break;
      case "allowanceNoticeAcknowledge": fixture.noticeRead = true; data = {
        notification_id: "00000000-0000-0000-0000-000000000051", acknowledged_at: ADMIN_NOW
      }; break;
      case "logout": fixture.signedIn = false; data = { outcome: "completed", operation: "logout" }; break;
      case "administrationReauthenticate": return failure("service_unavailable", 503);
      default: return failure("not_found", 404);
    }
    requireCurrent(permit, options.signal);
    const envelope = { data, errors: [], warnings: [] };
    if (!guard(envelope) || envelope.data === null) throw new Error("Synthetic administration envelope rejected: " + operation);
    return { ok: true, data: envelope.data, warnings: [] };
  }
}
function manualResult() {
  const packet = fixture.manualRequest;
  if (!packet) return null;
  return { receipt: { request_id: packet.request_id, target: packet.target, owner_user_id: ADMIN_OWNER,
    policy_version: "manual-response-review-v1", reason: packet.reason, attempt: 1, held_units: 287076000,
    requested_at: ADMIN_NOW, expires_at: "2026-10-11T01:05:00Z" },
    observed_at: ADMIN_NOW, state: "finished", outcome: "transport_unavailable" };
}

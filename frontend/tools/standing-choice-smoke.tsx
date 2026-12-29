// Vite-only synthetic transport. Start at the confirmed list and exercise real selection and profile receipts.
import { useLayoutEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { AccountSession } from "../src/accountSession";
import { BffTransport, requireCurrent, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import { keys, type BffEnvelope, type Guard } from "../src/bffWire";
import { InterfaceLanguageProvider } from "../src/i18n/InterfaceLanguage";
import ProfileReview from "../src/ProfileReview";
import { beginProfileSearch, nameReceipt, orderedProfileFor, profileReceipt } from "../src/standingDelivery";
import { createRankedGameIdentityMatches } from "../src/test/gameIdentityMatchFixture";
import styles from "../src/GameMatchTechnicalPreviewWorkspace.module.css";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const params = new URLSearchParams(location.search);
const language = params.get("lang");
const scenario = params.get("state");
const matches = createRankedGameIdentityMatches();
const longTitle = "Synthetic Lantern Two — The Expedition Beyond the Northern Archipelago · " +
  "LighthouseObservatoryCollectorsEditionWithAnUnbrokenSubtitle";
matches.provider_records[2].display_title = matches.matches[0].display_title = longTitle;
const input = { game_name: matches.requested_name, language: matches.requested_language };
const namePin = "0" + "a".repeat(63), profilePin = "1" + "b".repeat(63);

class OfflineTransport extends BffTransport {
  private stage: "session" | "profile" | "receipt" | "done" = "session";
  private expected = "";

  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    { body, signal }: { body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, signal);
    const reply = (data: unknown, resultChallenge?: string): BffReply<T> => {
      const packet: unknown = { data, warnings: [], errors: [] };
      if (!guard(packet) || packet.data === null) throw Error("Invalid synthetic response");
      return { ok: true, data: packet.data, warnings: packet.warnings, resultChallenge };
    };
    if (operation === "session" && this.stage === "session") {
      this.stage = "profile";
      const now = Date.now(), date = (offset: number) => new Date(now + offset).toISOString();
      return reply({ authenticated: true, csrf_token: "c1.test." + "x".repeat(43),
        session: { session_id: "00000000-0000-0000-0000-000000000001", created_at: date(-1000),
          last_seen_at: date(0), idle_expires_at: date(300000), absolute_expires_at: date(300000) } });
    }
    if (operation !== "prepareTrial") throw Error("Unexpected fixture operation");
    if (this.stage === "profile" && keys(body, ["action", "igdb_id", "selected_title", "selection"]) &&
        body.action === "review_profile" && keys(body.selection, ["challenge", "candidate"])) {
      const row = matches.provider_records.find(item => item.provider_record_id === body.igdb_id);
      if (row?.provider !== "igdb" || body.selected_title !== row.display_title ||
          body.selection.challenge !== namePin || body.selection.candidate !== row.source_candidate_id)
        throw Error("Selection does not match the original list");
      this.stage = "receipt";
      const data = { action: "review_profile", title: row.display_title, igdb_id: row.provider_record_id,
        game_type: "Main Game", game_status: "Released", has_parent_or_version: false, requests: 4,
        windows_dates: [1609459200], has_past_windows_full_release_row: true, truncated: false,
        release_assessment: { version: "windows-release-v1", verdict: "supported", source: "igdb",
          kind: "Main Game", overall: "Released", checked: 1, retained: 1, windows_full: 1, conflicts: 0, coverage: "complete" } };
      this.expected = await profileReceipt(profilePin, data, data.igdb_id, data.title);
      return reply(data, profilePin);
    }
    if (this.stage === "receipt" && keys(body, ["action", "challenge", "receipt"]) &&
        body.action === "confirm_delivery" && body.receipt === this.expected && body.challenge === profilePin) {
      this.stage = "done";
      if (scenario === "lost") throw Error("Synthetic confirmation lost");
      return reply({ action: "confirm_delivery", challenge: body.challenge });
    }
    throw Error("Unexpected fixture request");
  }
}

function Widths() {
  const [label, setLabel] = useState("");
  useLayoutEffect(() => {
    const page = document.documentElement;
    const observer = new ResizeObserver(() =>
      setLabel(`Viewport ${page.clientWidth} px · Content ${page.scrollWidth} px`));
    observer.observe(page);
    observer.observe(document.querySelector("main > div")!);
    return () => observer.disconnect();
  }, []);
  return <p lang="en">Offline · {label}</p>;
}

const root = createRoot(document.getElementById("root")!);
async function start() {
  const width = Number(params.get("width"));
  if ([320, 390, 640].includes(width)) {
    params.delete("width");
    root.render(<iframe width={width} height={1300} title="Offline ordered selection" src={"?" + params} />);
    return;
  }
  const account = new AccountSession(new OfflineTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
  await account.check();
  await nameReceipt(namePin, matches, input);
  beginProfileSearch(account)(matches, namePin);
  const ordered = orderedProfileFor(account, matches);
  if (!ordered || ordered.rows.length !== 2) throw Error("Missing ordered selection");
  if (scenario === "expired") ordered.discard();
  root.render(<InterfaceLanguageProvider initialLanguage={language === "zh-CN" || language === "zh-TW" ? language : "en"}>
    <main className="gml-root">
      <Widths />
      <div className={styles.results}><ProfileReview account={account} ordered={ordered} /></div>
    </main>
  </InterfaceLanguageProvider>);
}
void start().catch(() => root.render(<p role="alert">Offline fixture failed to initialize.</p>));

import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { envelopeGuard, HISTORY_ERRORS, keys } from "./bffWire";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { seal } from "./studyProgress";
import styles from "./study-commands.module.css";

const labels = {
  en: {
    title: "Single IGDB lookup", file: "Reviewed plan (.lookup.json)", run: "Run one exact lookup",
    hint: "Check the title and ID against the approved plan. No automatic retry.",
    busy: "Checking the request and cleanup…", ok: "Match confirmed. Cleanup and closure confirmed.",
    stop: "Unconfirmed. Do not resubmit. Check the ledger independently.", invalid: "Plan or digest mismatch."
  },
  "zh-CN": {
    title: "单次 IGDB 检索", file: "已复核计划（.lookup.json）", run: "执行一次精确检索",
    hint: "请按已批准的计划核对名称和编号。不会自动重试。",
    busy: "正在核对请求和清理结果…", ok: "本体匹配，已确认清理和关闭。",
    stop: "结果未确认。请勿重复提交，请独立核对账本。", invalid: "计划或摘要不符。"
  },
  "zh-TW": {
    title: "單次 IGDB 檢索", file: "已複核計畫（.lookup.json）", run: "執行一次精確檢索",
    hint: "請按已核准的計畫核對名稱和編號。不會自動重試。",
    busy: "正在核對請求和清理結果…", ok: "本體相符，已確認清理和關閉。",
    stop: "結果未確認。請勿重複提交，請獨立核對帳本。", invalid: "計畫或摘要不符。"
  }
};

async function read(file: File) {
  if (!file.size || file.size > 65_536 || !/^[0-9a-f]{64}\.lookup\.json$/.test(file.name)) throw Error();
  const raw = await file.arrayBuffer();
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", raw));
  if (Array.from(hash, n => n.toString(16).padStart(2, "0")).join("") !== file.name.slice(0, 64)) throw Error();
  const source = new TextDecoder("utf-8", { fatal: true }).decode(raw);
  const body: unknown = JSON.parse(source);
  if (!keys(body, ["manifest", "review", "title"]) || typeof body.title !== "string" ||
      !keys(body.manifest, ["order", "assignment", "clearance", "turn"]) ||
      typeof body.manifest.order !== "object" || !body.manifest.order ||
      !("subject" in body.manifest.order) || !("clearance" in body.manifest.order) ||
      typeof body.manifest.order.subject !== "number" || !Number.isSafeInteger(body.manifest.order.subject) ||
      !seal(body.manifest.order.clearance) || JSON.stringify(body) !== source) throw Error();
  return { body, title: body.title, id: body.manifest.order.subject, receipt: body.manifest.order.clearance };
}

export default function LookupCommand({ account }: { account: AccountSession }) {
  const t = labels[useWebsiteLanguage()];
  const [plan, setPlan] = useState<Awaited<ReturnType<typeof read>>>();
  const [state, setState] = useState<"hint" | "invalid" | "busy" | "ok" | "stop">("hint");
  const turn = useRef(0);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => { turn.current++; request.current?.abort(); }, []);
  async function prepare(file?: File) {
    const n = ++turn.current;
    setPlan(undefined);
    setState("hint");
    if (!file) return;
    try {
      const value = await read(file);
      if (n === turn.current) setPlan(value);
    } catch { if (n === turn.current) setState("invalid"); }
  }
  async function submit() {
    if (!plan || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setState("busy");
    try {
      const permit = account.lease();
      const closed = (v: unknown): v is { status: "closed"; clearance: string } =>
        keys(v, ["status", "clearance"]) && v.status === "closed" && v.clearance === plan.receipt;
      const reply = await account.transport.request("exactLookup", envelopeGuard(closed, HISTORY_ERRORS),
        permit, { body: plan.body, signal: controller.signal });
      if (!reply.ok || !permit.current() || !reply.data) throw Error();
      if (!controller.signal.aborted) setState("ok");
    } catch { if (!controller.signal.aborted) setState("stop"); }
  }
  const locked = state !== "hint" && state !== "invalid";
  return <section className={styles.study}>
    <h2>{t.title}</h2>
    <label>{t.file}<input type="file" accept=".json" disabled={locked}
      onChange={event => void prepare(event.currentTarget.files?.[0])} /></label>
    {plan && <p><bdi>{plan.title}</bdi> · IGDB {plan.id}</p>}
    <button type="button" disabled={!plan || locked} onClick={() => void submit()}>{t.run}</button>
    <p role="status">{t[state]}</p>
  </section>;
}

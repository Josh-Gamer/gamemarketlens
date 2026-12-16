import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { keys, researchEnvelopeGuard } from "./bffWire";
import { IDENTITY_MAX_LIST_ITEMS, isReleaseAssessment, type ReleaseAssessment } from "./gameIdentity";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { ReleaseEvidence } from "./ReleaseEvidence";

import styles from "./study-commands.module.css";

const copy = {
  en: {
    next: "Check another game", heading: "Review IGDB game details", name: "Exact title", id: "IGDB game ID",
    hint: "Use the approved game only. This checks the profile without starting a report.",
    run: "Check game details", busy: "Checking IGDB…", ok: "Profile received.",
    stop: "Result unconfirmed. Do not resubmit. Have the ledger checked.",
    used: "Already submitted in this session. Check the ledger before continuing.",
    type: "Game type", state: "Game status", main: "Main game", released: "Released", early: "Early access",
    other: "Other", unknown: "Not reported", version: "Parent or version indicated", yes: "Yes", no: "No",
    dates: "Windows dates (UTC)", full: "Past Windows Full Release entry",
    limit: "Only the first 12 release entries were retained.",
    note: "A release entry alone cannot confirm the edition or overall release status."
  },
  "zh-CN": {
    next: "核对另一款游戏", heading: "核对 IGDB 游戏资料", name: "准确游戏名", id: "IGDB 游戏编号",
    hint: "仅核对已批准的游戏，不会启动报告生成。",
    run: "核对游戏资料", busy: "正在核对 IGDB…", ok: "已收到游戏资料。",
    stop: "结果未确认。请勿重复提交，请独立核对账本。",
    used: "本次登录期间已提交。请先核对账本。",
    type: "游戏类型", state: "游戏状态", main: "本体", released: "已发行", early: "抢先体验",
    other: "其他", unknown: "未提供", version: "含父游戏或版本信息", yes: "是", no: "否",
    dates: "Windows 日期（UTC）", full: "含过去的 Windows 正式发行记录",
    limit: "仅保留前 12 条发行记录。", note: "单条发行记录无法独立确认游戏版本或整体发行状态。"
  },
  "zh-TW": {
    next: "核對另一款遊戲", heading: "核對 IGDB 遊戲資料", name: "準確遊戲名稱", id: "IGDB 遊戲編號",
    hint: "僅核對已核准的遊戲，不會啟動報告產生作業。",
    run: "核對遊戲資料", busy: "正在核對 IGDB…", ok: "已收到遊戲資料。",
    stop: "結果未確認。請勿重複提交，請獨立核對帳本。",
    used: "本次登入期間已提交。請先核對帳本。",
    type: "遊戲類型", state: "遊戲狀態", main: "本體", released: "已發行", early: "搶先體驗",
    other: "其他", unknown: "未提供", version: "含父遊戲或版本資訊", yes: "是", no: "否",
    dates: "Windows 日期（UTC）", full: "含過去的 Windows 正式發行紀錄",
    limit: "僅保留前 12 條發行紀錄。", note: "單條發行紀錄無法獨立確認遊戲版本或整體發行狀態。"
  }
};

type Evidence = {
  game_type: string | null; game_status: string | null; windows_dates: number[];
  has_past_windows_full_release_row: boolean; has_parent_or_version: boolean; truncated: boolean;
  release_assessment?: ReleaseAssessment;
};

function plain(value: unknown): value is string {
  return typeof value === "string" && value.trim() === value && value.length > 0 &&
    Array.from(value).length <= 180 && !/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/u.test(value);
}

function evidence(id: number, title: string) {
  const fields = ["action", "igdb_id", "title", "game_type", "game_status", "windows_dates",
    "has_past_windows_full_release_row", "has_parent_or_version", "truncated", "requests"];
  return researchEnvelopeGuard((v: unknown): v is Evidence => {
    if (!keys(v, fields) && !keys(v, [...fields, "release_assessment"])) return false;
    if (v.action !== "review_profile" || v.igdb_id !== id || v.title !== title || v.requests !== 4 ||
        !(v.game_type === null || plain(v.game_type)) || !(v.game_status === null || plain(v.game_status)) ||
        typeof v.truncated !== "boolean" || typeof v.has_parent_or_version !== "boolean" ||
        typeof v.has_past_windows_full_release_row !== "boolean" || !Array.isArray(v.windows_dates) ||
        !v.windows_dates.every(d => Number.isSafeInteger(d) && d > 0 && d <= 253402300799)) return false;
    if (!("release_assessment" in v)) return v.windows_dates.length <= IDENTITY_MAX_LIST_ITEMS &&
      (!v.has_past_windows_full_release_row || v.windows_dates.length > 0);
    const a = v.release_assessment;
    return isReleaseAssessment(a) && v.truncated === (a.coverage === "limited") &&
      v.has_past_windows_full_release_row === (a.windows_full > 0) &&
      v.windows_dates.length <= a.retained && a.windows_full <= v.windows_dates.length + (a.checked - a.retained) &&
      (a.verdict !== "supported" || (!v.has_parent_or_version && v.game_type === a.kind && v.game_status === a.overall));
  });
}

// Preserve only the per-session submission barrier across soft revalidation.
// Persistent metering, withdrawal and replay protection remain server-owned.
const sent = new WeakMap<AccountSession, { epoch: number; ids: Set<number> }>();

export default function ProfileReview({ account }: { account: AccountSession }) {
  const { status, epoch } = useSyncExternalStore(account.subscribe, account.snapshot);
  const [scope, setScope] = useState({ account, epoch, key: 0 });
  if (account !== scope.account || epoch !== scope.epoch) {
    setScope({ account, epoch, key: scope.key + 1 });
    return null;
  }
  return status === "authenticated" ? <ReviewForm key={scope.key} account={account} epoch={epoch} /> : null;
}

function ReviewForm({ account, epoch }: { account: AccountSession; epoch: number }) {
  const t = copy[useWebsiteLanguage()];
  const [target, setTarget] = useState({ name: "", id: "" });
  const [phase, setPhase] = useState<"hint" | "busy" | "stop" | "ok">("hint");
  const [result, setResult] = useState<Evidence>();
  const nameField = useRef<HTMLInputElement>(null);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), [account, epoch]);

  const id = Number(target.id);
  const valid = /^[1-9][0-9]{0,9}$/.test(target.id) && id <= 2147483647 && plain(target.name);
  const used = () => {
    const prior = sent.get(account);
    return prior?.epoch === epoch && prior.ids.has(id);
  };
  async function check() {
    if (!valid || used() || pending.current || account.snapshot().epoch !== epoch) return;
    const controller = new AbortController();
    pending.current = controller;
    setPhase("busy");
    try {
      const permit = account.lease();
      const prior = sent.get(account);
      const ids = prior?.epoch === epoch ? prior.ids : new Set<number>();
      ids.add(id);
      sent.set(account, { epoch, ids });
      const reply = await account.transport.request("prepareTrial", evidence(id, target.name), permit, {
        body: { action: "review_profile", igdb_id: id, selected_title: target.name },
        signal: controller.signal
      });
      if (!reply.ok || reply.warnings.length || !reply.data || !permit.current()) throw Error();
      if (!controller.signal.aborted) {
        setResult(reply.data);
        setPhase("ok");
      }
    } catch {
      if (!controller.signal.aborted) setPhase("stop");
    }
  }

  const locked = phase !== "hint";
  const flag = (value: boolean) => value ? t.yes : t.no;
  return <section className={styles.study}>
    <h2>{t.heading}</h2>
    <label>{t.name}<input ref={nameField} autoComplete="off" maxLength={360} disabled={locked} value={target.name}
      onChange={event => setTarget({ ...target, name: event.currentTarget.value })} /></label>
    <label>{t.id}<input autoComplete="off" maxLength={10} inputMode="numeric" disabled={locked} value={target.id}
      onChange={event => setTarget({ ...target, id: event.currentTarget.value })} /></label>
    <button type="button" disabled={locked || !valid || used()} onClick={() => void check()}>{t.run}</button>
    <p role="status">{!locked && used() ? t.used : t[phase]}</p>
    {result && <>
      <dl>
        <dt>{t.type}</dt><dd>{result.game_type === null ? t.unknown :
          result.game_type === "Main Game" ? t.main : result.game_type === "DLC" ? "DLC" : t.other}</dd>
        <dt>{t.state}</dt><dd>{result.game_status === null ? t.unknown :
          result.game_status === "Released" ? t.released : result.game_status === "Early Access" ? t.early : t.other}</dd>
        <dt>{t.version}</dt><dd>{flag(result.has_parent_or_version)}</dd>
        <dt>{t.dates}</dt><dd>{result.windows_dates.map(d => new Date(d * 1000).toISOString().slice(0, 10)).join(", ") || t.unknown}</dd>
        <dt>{t.full}</dt><dd>{flag(result.has_past_windows_full_release_row)}</dd>
      </dl>
      {result.release_assessment
        ? <ReleaseEvidence assessment={result.release_assessment} profile />
        : result.truncated && <p>{t.limit}</p>}
      <p>{t.note}</p>
      <button type="button" onClick={() => {
        pending.current = null;
        setTarget({ name: "", id: "" });
        setResult(undefined);
        setPhase("hint");
        requestAnimationFrame(() => nameField.current?.focus());
      }}>{t.next}</button>
    </>}
  </section>;
}

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { AccountSession } from "./accountSession";
import { researchEnvelopeGuard } from "./bffWire";
import { requireCurrent } from "./bffTransport";
import { confirmDelivery, profilePending, subscribeProfile, type OrderedProfile, type ProfileRow } from "./standingDelivery";
import { isProfileEvidence, plain, type ProfileEvidence as Evidence } from "./profileEvidence";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { ReleaseEvidence } from "./ReleaseEvidence";
import { PrivateSessionGate } from "./PrivateSessionGate";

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

function evidence(id: number, title: string) {
  return researchEnvelopeGuard((v: unknown): v is Evidence => isProfileEvidence(v, id, title));
}

// Preserve only the per-session submission barrier across soft revalidation.
// Persistent metering, withdrawal and replay protection remain server-owned.
const sent = new WeakMap<AccountSession, { epoch: number; ids: Set<number> }>();

const orderedCopy = {
  en: { choose: "Choose the approved game to check its details once. This will not start a report.",
    closed: "This selection is no longer available. Check the original request before continuing.",
    bind: "Choose once to wait for the service. The profile check will start automatically when it is ready.",
    waiting: "Waiting for the service. No profile request sent yet.", submitting: "Service ready. Checking game details.",
    fields: "IGDB search fields", title: "Version title", version: "Version parent", parent: "Parent game",
    m: "Field missing", n: "Explicitly empty", v: "Value present", u: "Unknown" },
  "zh-CN": { choose: "请选择已批准的游戏，核对一次资料。不会生成报告。",
    closed: "本次选择已失效。请先核对原请求。",
    bind: "选择一次即可。服务就绪后将自动核对资料。", waiting: "正在等待服务就绪，尚未提交资料请求。", submitting: "服务已就绪，正在核对资料。",
    fields: "IGDB 搜索字段", title: "版本标题", version: "版本所属游戏", parent: "父游戏",
    m: "字段缺失", n: "明确为空", v: "有值", u: "未知" },
  "zh-TW": { choose: "請選擇已核准的遊戲，核對一次資料。不會產生報告。",
    closed: "本次選擇已失效。請先核對原請求。",
    bind: "選擇一次即可。服務就緒後將自動核對資料。", waiting: "正在等待服務就緒，尚未提交資料請求。", submitting: "服務已就緒，正在核對資料。",
    fields: "IGDB 搜尋欄位", title: "版本標題", version: "版本所屬遊戲", parent: "父遊戲",
    m: "欄位缺失", n: "明確為空", v: "有值", u: "未知" }
};

type ReviewProps = { account: AccountSession; ordered?: OrderedProfile };

export default function ProfileReview({ account, ordered }: ReviewProps) {
  const { session, epoch } = useSyncExternalStore(account.subscribe, account.snapshot);
  const language = useWebsiteLanguage();
  const [scope, setScope] = useState({ account, epoch, ordered, key: 0 });
  if (account !== scope.account || epoch !== scope.epoch || ordered !== scope.ordered) {
    setScope({ account, epoch, ordered, key: scope.key + 1 });
    return null;
  }
  // A foreground check hides this operation without cancelling its single receipt.
  return session ? <PrivateSessionGate key={scope.key} account={account} label={copy[language].heading}>
    <ReviewForm account={account} epoch={epoch} ordered={ordered} />
  </PrivateSessionGate> : null;
}

function useExpired(expiry?: AbortSignal) {
  const [expired, setExpired] = useState(expiry?.aborted ?? false);
  useEffect(() => {
    if (!expiry) return;
    const close = () => setExpired(true);
    if (expiry.aborted) close();
    else expiry.addEventListener("abort", close);
    return () => expiry.removeEventListener("abort", close);
  }, [expiry]);
  return expired || expiry?.aborted;
}

function ReviewForm({ account, epoch, ordered }: ReviewProps & { epoch: number }) {
  const language = useWebsiteLanguage();
  const t = copy[language];
  const prompt = orderedCopy[language];
  const closed = useExpired(ordered?.closed);
  const fieldsExpired = useExpired(ordered?.relations?.expires);
  const states = fieldsExpired ? undefined : ordered?.relations?.read(account);
  const [target, setTarget] = useState({ name: "", id: "" });
  const [phase, setPhase] = useState<"hint" | "busy" | "stop" | "ok">("hint");
  const [result, setResult] = useState<Evidence>();
  const nameField = useRef<HTMLInputElement>(null);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), [account, epoch]);

  const id = Number(target.id);
  const valid = /^[1-9][0-9]{0,9}$/.test(target.id) && id <= 2147483647 && plain(target.name);
  const used = (game = id) => {
    const prior = sent.get(account);
    return prior?.epoch === epoch && prior.ids.has(game);
  };
  const selectable = (row: ProfileRow) => row.id <= 2147483647 && plain(row.name) && !used(row.id);
  async function check(row?: ProfileRow) {
    const active = account.snapshot();
    if (pending.current || profilePending(account) || active.epoch !== epoch || active.status !== "authenticated") return;
    if (ordered ? !row || !selectable(row) : row || !valid || used()) return;
    const selection = ordered && row ? ordered.take(account, row) : null;
    if (ordered && !selection) return;
    const game = row?.id ?? id, title = row?.name ?? target.name;
    const controller = new AbortController();
    pending.current = controller;
    setPhase("busy");
    try {
      const permit = account.lease();
      const prior = sent.get(account);
      const ids = prior?.epoch === epoch ? prior.ids : new Set<number>();
      ids.add(game);
      sent.set(account, { epoch, ids });
      const reply = await account.transport.request("prepareTrial", evidence(game, title), permit, {
        body: { action: "review_profile", igdb_id: game, selected_title: title, ...(selection && { selection }) },
        signal: controller.signal
      });
      if (!reply.ok || reply.warnings.length || !reply.data) throw Error();
      if (!permit.current()) await permit.confirmed?.(controller.signal);
      requireCurrent(permit, controller.signal);
      const confirmed = reply.resultChallenge === undefined ? !ordered :
        (!selection || (reply.resultChallenge !== selection.challenge && /^[01]/.test(reply.resultChallenge))) &&
        await confirmDelivery(account, permit, controller.signal, reply.resultChallenge,
          { lane: "profile", data: reply.data, id: game, title, ordered });
      if (!permit.current()) await permit.confirmed?.(controller.signal);
      requireCurrent(permit, controller.signal);
      if (pending.current === controller) {
        setResult(reply.data);
        setPhase(confirmed ? "ok" : "stop");
      }
    } catch {
      if (!controller.signal.aborted) setPhase("stop");
    }
  }

  const held = useSyncExternalStore(subscribeProfile, () => profilePending(account));
  const locked = phase !== "hint" || held;
  const notice = ordered?.ready?.notice;
  const stage = useSyncExternalStore(notice?.subscribe ?? subscribeProfile, notice?.snapshot ?? (() => undefined));
  const flag = (value: boolean) => value ? t.yes : t.no;
  return <section className={styles.study}>
    <h2>{t.heading}</h2>
    {ordered ? <>
      <p role="status">{phase === "busy" && notice ? prompt[stage ?? "waiting"]
        : locked ? t[phase] : closed ? prompt.closed : !ordered.rows.some(selectable) ? t.used
        : notice ? prompt.bind : prompt.choose}</p>
      {states && <dl aria-label={prompt.fields}>
        <dt>{prompt.title}</dt><dd>{prompt[states[0]]}</dd>
        <dt>{prompt.version}</dt><dd>{prompt[states[1]]}</dd>
        <dt>{prompt.parent}</dt><dd>{prompt[states[2]]}</dd>
      </dl>}
      {!closed && ordered.rows.map(row => <button type="button" key={row.id}
        disabled={locked || !selectable(row)} onClick={() => void check(row)}>
        {t.run} · <bdi>{row.name}</bdi> · {t.id} {row.id}
      </button>)}
      {result && <p><bdi>{result.title}</bdi> · {t.id} {result.igdb_id}</p>}
    </> : <>
      <label>{t.name}<input ref={nameField} autoComplete="off" maxLength={360} disabled={locked} value={target.name}
        onChange={event => setTarget({ ...target, name: event.currentTarget.value })} /></label>
      <label>{t.id}<input autoComplete="off" maxLength={10} inputMode="numeric" disabled={locked} value={target.id}
        onChange={event => setTarget({ ...target, id: event.currentTarget.value })} /></label>
      <button type="button" disabled={locked || !valid || used()} onClick={() => void check()}>{t.run}</button>
      <p role="status">{!locked && used() ? t.used : t[phase]}</p>
    </>}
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
      {!ordered && <button type="button" disabled={phase !== "ok"} onClick={() => {
        const active = account.snapshot();
        if (active.epoch !== epoch || active.status !== "authenticated") return;
        pending.current = null;
        setTarget({ name: "", id: "" });
        setResult(undefined);
        setPhase("hint");
        requestAnimationFrame(() => nameField.current?.focus());
      }}>{t.next}</button>}
    </>}
  </section>;
}

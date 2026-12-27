import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { ControlledReader } from "./StudyReader";
import { UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { RequestReference } from "./components/RequestReference";
import { command, identifier, locateStudy, panelReadOnly, seal, StudyHalt, StudyRefusal, type Instruction,
  type Position, type StudyCheck } from "./studyProgress";
import type { CheckResult } from "./studyCollection";
import styles from "./study-commands.module.css";

const collectionLabels = {
  en: {
    ready: "Confirm the independent observer is ready before starting comparison data collection.",
    collect: "Start comparison data collection", submitting: "Submitting the collection request once.",
    checking: "Acceptance unconfirmed. Checking the original request without resubmitting.",
    observing: "Waiting for a new independent observation before collection can continue. Do not resubmit.",
    resumable: "The service is taking over the original collection. Do not resubmit.",
    running: "Collection accepted. Checking progress in the background.",
    proposed: "Data collected. Waiting for independent sign-off.",
    approved: "Independent sign-off confirmed. Continue to seal the collection and run the next step.",
    serverUnconfirmed: "The service could not confirm the result. Checking the original task without resubmitting.",
    checkTimeout: "Progress check timed out. Checking the original task again.",
    autoRecovery: "The service can resume accepted tasks after verification. Checking status never restarts a task.",
    lookupFailed: "Automatic lookup failed. The task was not resubmitted. Once connected, refresh this page to find the original task.",
    reconnecting: "Connection or reply lost. Checking the original request. It will not be resent.",
    stopChecking: "Stop checking progress", ending: "Stopping progress checks.",
    checkStopped: "Progress checks stopped. This does not cancel collection or blind review. Check status to reconnect.",
    absent: "No blind review acceptance recorded yet. Once accepted, it can continue with this page closed.",
    recovering: "Start request recorded. The service is checking whether it can accept the review. Check status later. Do not resubmit.",
    panelTimeout: "Timed out waiting for a start receipt. Checking the original task without resubmitting.",
    panelRefused: "Start returned HTTP 403. Checking the original task without resubmitting.",
    startPanel: "Start background review", startingPanel: "Submitting the blind review request once.",
    accepted: "Blind review accepted. You can close this page. Check status later for progress.",
    inactive: "Blind review is inactive. Check authorization and the original record. Do not resubmit.",
    reconcile: "Blind review may still be running. Verify dispatch and charges independently. Do not resubmit.",
    panelUnconfirmed: "Blind review status unconfirmed. Check the original record independently. Do not resubmit.",
    checkExpired: "Progress checks timed out. Check status to confirm collection and sign-off. Do not resubmit.",
    unconfirmed: "Collection status unconfirmed. Verify the original request and usage independently. Do not resubmit."
  },
  "zh-CN": {
    ready: "开始采集竞品资料前，请确认独立观察程序已就绪。",
    collect: "开始采集竞品资料", submitting: "正在提交采集请求，仅提交一次。",
    checking: "尚未确认受理，正在核对原请求，不会重复提交。",
    observing: "采集正在等待新的独立观察，请勿重复提交。",
    resumable: "服务正在接手原采集任务，请勿重复提交。",
    running: "采集请求已受理，正在核对后台进度。",
    proposed: "资料已采集，正在等待独立签核。",
    approved: "已确认独立签核。继续执行将封存采集结果并进入下一步。",
    serverUnconfirmed: "服务未能确认执行结果，正在核对原任务，不会重复提交。",
    checkTimeout: "本次进度查询超时，正在重新核对原任务。",
    autoRecovery: "已受理的任务通过复核后可由服务自动续跑。核对状态不会重启任务。",
    lookupFailed: "自动查找失败，未重新提交任务。恢复连接后，请刷新本页找回原任务。",
    reconnecting: "连接中断或未收到回执，正在核对原请求，不会重复提交。",
    stopChecking: "停止查询进度", ending: "正在停止查询进度。",
    checkStopped: "已停止查询进度，未取消采集或盲评。请核对状态以重新连接。",
    absent: "尚未查到盲评受理记录。受理后即使关闭页面，后台也可继续执行。",
    recovering: "已登记盲评启动请求，后台正在核实受理条件。请稍后核对状态，勿重复提交。",
    panelTimeout: "等待盲评启动回执超时，正在核对原任务，不会重复提交。",
    panelRefused: "启动请求收到 HTTP 403，正在核对原任务，不会重复提交。",
    startPanel: "启动后台盲评", startingPanel: "正在提交盲评请求，仅提交一次。",
    accepted: "盲评已受理。可以关闭页面，稍后核对状态查看进度。",
    inactive: "盲评当前未运行。请核查授权及原记录，勿重复提交。",
    reconcile: "盲评结果尚未确认，任务可能仍在运行。请独立核对派发和费用记录，勿重复提交。",
    panelUnconfirmed: "盲评状态未确认。请独立核对原记录，勿重复提交。",
    checkExpired: "进度查询超时。请核对采集和签核状态，勿重复提交。",
    unconfirmed: "采集状态未确认。请独立核对原请求及用量，勿重复提交。"
  },
  "zh-TW": {
    ready: "開始擷取競品資料前，請確認獨立觀察程式已就緒。",
    collect: "開始擷取競品資料", submitting: "正在送出擷取請求，僅送出一次。",
    checking: "尚未確認受理，正在核對原請求，不會重複送出。",
    observing: "擷取正在等待新的獨立觀察，請勿重複送出。",
    resumable: "服務正在接手原擷取任務，請勿重複送出。",
    running: "擷取請求已受理，正在核對背景進度。",
    proposed: "已取得資料，正在等待獨立簽核。",
    approved: "已確認獨立簽核。繼續執行將封存擷取結果並進入下一步。",
    serverUnconfirmed: "服務未能確認執行結果，正在核對原任務，不會重複送出。",
    checkTimeout: "本次進度查詢逾時，正在重新核對原任務。",
    autoRecovery: "已受理的任務通過複核後可由服務自動繼續。核對狀態不會重新啟動任務。",
    lookupFailed: "自動查找失敗，未重新送出任務。恢復連線後，請重新整理本頁找回原任務。",
    reconnecting: "連線中斷或未收到回執，正在核對原請求，不會重複送出。",
    stopChecking: "停止查詢進度", ending: "正在停止查詢進度。",
    checkStopped: "已停止查詢進度，未取消擷取或盲評。請核對狀態以重新連線。",
    absent: "尚未查到盲評受理記錄。受理後即使關閉頁面，仍可在背景繼續執行。",
    recovering: "已登記盲評啟動請求，服務正在核實受理條件。請稍後核對狀態，勿重複送出。",
    panelTimeout: "等待盲評啟動回執逾時，正在核對原任務，不會重複送出。",
    panelRefused: "啟動請求收到 HTTP 403，正在核對原任務，不會重複送出。",
    startPanel: "啟動背景盲評", startingPanel: "正在送出盲評請求，僅送出一次。",
    accepted: "盲評已受理。可以關閉頁面，稍後核對狀態查看進度。",
    inactive: "盲評目前未執行。請核對授權及原記錄，請勿重複送出。",
    reconcile: "盲評結果尚未確認，任務可能仍在執行。請獨立核對派發和費用記錄，請勿重複送出。",
    panelUnconfirmed: "盲評狀態未確認。請獨立核對原記錄，請勿重複送出。",
    checkExpired: "進度查詢逾時。請核對擷取和簽核狀態，請勿重複送出。",
    unconfirmed: "擷取狀態未確認。請獨立核對原請求和用量，請勿重複送出。"
  }
};

const labels = {
  en: {
    release: "Closed window. Release only the verified unsent reservation. Earlier charges stay unchanged. This will not restart the study.",
    unresolved: "Release unconfirmed. Verify the ledger independently. Do not resubmit.",
    releaseButton: "Release unsent reservation", released: "Release recorded. Verify the ledger independently.",
    heading: "Controlled comparison",
    registration: "Registration digest (SHA-256)", stage: "Submit plan",
    register: "Register approved plan", read: "Check status", permission: "Operator decision ID",
    enter: "Open approved window", inventory: "Apply approved scoring list", advance: "Run this window",
    stop: "Pause after this step", stopping: "Finishing the current step", contacts: "Model contacts",
    active: "Checking this step", stopped: "Paused. Check status before continuing.",
    staged: "Plan submitted. Registration requires separate approval.",
    awaitingLink: "Plan registered. Waiting for the sealed research to be linked. Check status later. Do not resubmit.",
    previewed: "Request checks passed. No review window opened or model request sent.",
    error: "Result unconfirmed. Check the record independently before continuing.",
    unknown: "Result unconfirmed. Dispatch or outcome is uncertain. Check activity and charges before continuing. Do not resubmit.",
    failed: "Result unconfirmed. This step failed. Check activity and charges before continuing. Do not resubmit.",
    invalidResult: "Result unconfirmed. The result did not pass verification. Check activity and charges. Do not resubmit.",
    boundary: "Execution paused. Check status to confirm the next step. Do not resubmit.",
    invalid: "Enter 64 lowercase hexadecimal characters.", study: "Research", panel: "Blind review",
    hint: "Running a window may incur charges. It stops at a new approval or a change of window.",
    start: "Use a new plan only once. For an existing registration, check its status.",
    enterState: "Awaiting permission", inventoryState: "Apply the scoring list after independent approval.", advanceState: "Ready",
    prepare: "Start independent check", prepareState: "Confirm the reviewer is ready before starting.",
    waiting: "Awaiting independent sign-off. Check status after approval.",
    handoff: "Before collecting game or comparison data, confirm the independent observer is ready. After collection, wait for sign-off.",
    blocked: "Stopped for verification", complete: "Review recorded"
  },
  "zh-CN": {
    release: "本时段已关闭。仅可释放已核实未派发的费用预留。既往结算不变，实验不会重启。",
    unresolved: "释放结果未确认，请独立核对账目，勿重复提交。",
    releaseButton: "释放未派发预留", released: "已记录释放，请独立核对账目。",
    heading: "受控对照实验", registration: "登记摘要（SHA-256）", stage: "提交计划", register: "登记已批准的计划",
    read: "核对状态", permission: "操作方批准编号", enter: "开启获准时段", inventory: "应用已批准的评分清单",
    advance: "执行当前时段", stop: "本步完成后暂停", stopping: "正在完成当前步骤", contacts: "模型请求及查询次数",
    active: "正在核对本步", stopped: "已暂停。请先核对状态再继续。", staged: "已提交计划。登记前须另行批准。",
    previewed: "请求预检通过。未开启盲评时段，也未发送模型请求。",
    awaitingLink: "计划已登记，正在等待关联已封存的研究成果。请稍后核对状态，勿重复提交。",
    error: "结果未确认。请先独立核对记录，再决定下一步。",
    unknown: "请求是否发出或结果仍待确认。请先核对执行及费用记录，勿重复提交。",
    failed: "本步执行失败。请先核对执行及费用记录，勿重复提交。",
    invalidResult: "本步结果未通过核验。请核对执行及费用记录，勿重复提交。",
    boundary: "执行已暂停。请核对状态，确认下一步，勿重复提交。",
    invalid: "请输入 64 位小写十六进制字符。",
    study: "研究", panel: "独立盲评", hint: "执行可能产生费用。遇到新审批或时段切换时会停下。",
    start: "新计划只提交一次。已有登记请先核对状态。", enterState: "等待授权", inventoryState: "独立签核完成后，请应用已批准的评分清单。",
    prepare: "开始独立核验", prepareState: "请确认核验人已就绪，再开始核验。",
    waiting: "等待独立签核。签核完成后，请核对状态。",
    handoff: "采集游戏或竞品资料前，请确认独立观察已就绪。采集后请等待独立签核再继续。",
    advanceState: "可以执行", blocked: "已停止，待核查", complete: "已记录评审结果"
  },
  "zh-TW": {
    release: "本時段已關閉。僅可釋放已核實未送出的費用預留。既往結算不變，實驗不會重啟。",
    unresolved: "釋放結果未確認，請獨立核對帳目，勿重複提交。",
    releaseButton: "釋放未送出預留", released: "已記錄釋放，請獨立核對帳目。",
    heading: "受控對照實驗", registration: "登記摘要（SHA-256）", stage: "提交計畫", register: "登記已核准的計畫",
    read: "核對狀態", permission: "操作方核准編號", enter: "開啟獲准時段", inventory: "套用已核准的評分清單",
    advance: "執行目前時段", stop: "完成這一步後暫停", stopping: "正在完成目前步驟", contacts: "模型請求及查詢次數",
    active: "正在核對這一步", stopped: "已暫停。請先核對狀態再繼續。", staged: "已提交計畫。登記前須另行核准。",
    previewed: "請求預檢通過。未開啟盲評時段，也未送出模型請求。",
    awaitingLink: "計畫已登記，正在等待連結已封存的研究成果。請稍後核對狀態，請勿重複送出。",
    error: "結果尚未確認。請先獨立核對記錄，再決定下一步。",
    unknown: "請求是否已送出或結果仍待確認。請先核對執行及費用記錄，請勿重複提交。",
    failed: "這一步執行失敗。請先核對執行及費用記錄，請勿重複提交。",
    invalidResult: "這一步的結果未通過核驗。請核對執行及費用記錄，請勿重複提交。",
    boundary: "執行已暫停。請核對狀態，確認下一步，請勿重複提交。",
    invalid: "請輸入 64 位小寫十六進位字元。",
    study: "研究", panel: "獨立盲評", hint: "執行可能產生費用。需要新核准或切換時段時會停止。",
    start: "新計畫只提交一次。已有登記請先核對狀態。", enterState: "等待授權", inventoryState: "獨立簽核完成後，請套用已核准的評分清單。",
    prepare: "開始獨立核驗", prepareState: "請確認核驗人已就緒，再開始核驗。",
    waiting: "等待獨立簽核。簽核完成後，請核對狀態。",
    handoff: "擷取遊戲或競品資料前，請確認獨立觀察已就緒。擷取後請等待獨立簽核再繼續。",
    advanceState: "可以執行", blocked: "已停止，待核查", complete: "已記錄評審結果"
  }
};

export default function StudyCommands({ account, restore = false }: { account: AccountSession; restore?: boolean }) {
  const language = useWebsiteLanguage();
  const t = { ...labels[language], ...collectionLabels[language] };
  const [registration, setRegistration] = useState("");
  const [permission, setPermission] = useState("");
  const [position, setPosition] = useState<Position>();
  const [status, setStatus] = useState<"start" | "staged" | "previewed" | "awaitingLink" | "stopped" | CheckResult |
    "error" | "accepted" | "recovering" | "panelUnconfirmed" | "failed" | "invalidResult" |
    "released" | "unresolved" | "boundary">("start");
  const [checking, setChecking] = useState<StudyCheck>();
  const attempts = useRef(new Map<string, "released" | "unresolved">());
  const [busy, setBusy] = useState<Instruction["action"] | "startingPanel">();
  const [refusal, setRefusal] = useState<StudyRefusal["display"]>();
  const [pausing, setPausing] = useState(false);
  const request = useRef<AbortController | null>(null);
  const stop = useRef(false);
  const review = useRef<{ registration: string; position: Position } | null>(null);
  const message = useRef<HTMLParagraphElement>(null);
  useEffect(() => () => { request.current?.abort(); }, []);
  useEffect(() => account.subscribe(() => {
    if (account.snapshot().status !== "authenticated") setPermission("");
  }), [account]);

  const valid = seal(registration);
  const touched = useRef(false);
  const discovery = useRef<AbortController | null>(null);
  useEffect(() => {
    if (!restore || touched.current) return;
    const controller = new AbortController();
    discovery.current = controller;
    const epoch = account.snapshot().epoch;
    let started = false;
    const find = async () => {
      if (account.snapshot().epoch !== epoch) controller.abort();
      if (controller.signal.aborted || started || touched.current || request.current ||
          account.snapshot().status !== "authenticated") return;
      started = true;
      try {
        const found = await locateStudy(account, controller.signal);
        if (found && !controller.signal.aborted && !request.current && !touched.current) {
          touched.current = true;
          setRegistration(found);
          await run({ action: "read", restoring: true }, found);
        }
      } catch (error) {
        if (!controller.signal.aborted && !touched.current) {
          if (error instanceof StudyRefusal) setRefusal(error.display);
          setStatus("error");
        }
      }
    };
    // A foreground session check may already be in progress at mount.
    const unsubscribe = account.subscribe(() => { void find(); });
    void find();
    return () => {
      unsubscribe();
      controller.abort();
      discovery.current = null;
    };
  }, [account, restore]);

  async function run(instruction: Instruction, registrationOverride = registration) {
    const registration = registrationOverride;
    if (!seal(registration) || request.current || account.snapshot().status !== "authenticated") return;
    const controller = new AbortController();
    request.current = controller;
    stop.current = false;
    setRefusal(undefined);
    setPausing(false);
    setPermission("");
    setBusy(instruction.action === "advance" && instruction.position.panel === "absent" ? "startingPanel" : instruction.action);
    setPosition(undefined);
    message.current?.focus();
    try {
      if (instruction.action === "inventory" && instruction.position.review === "prepare") {
        review.current = { registration, position: instruction.position };
      }
      const releaseKey = (p: Position) => [registration, p.ticket, p.head].join("/");
      const releasing = instruction.action === "release" ? releaseKey(instruction.position) : undefined;
      if (releasing) {
        const previous = attempts.current.get(releasing);
        if (previous) { setStatus(previous); return; }
        attempts.current.set(releasing, "unresolved");
      }
      let priorRelease: "released" | "unresolved" | undefined;
      const observe = (next: Position) => {
        if (next.status === "release") {
          priorRelease = attempts.current.get(releaseKey(next));
          if (priorRelease) return;
        }
        const held = review.current?.registration === registration ? review.current.position : null;
        if (held && next.status === "inventory") {
          const unchanged = next.cursor === held.cursor;
          if (next.lane !== held.lane || next.ticket !== held.ticket ||
            next.head !== held.head || next.contacts !== held.contacts ||
            next.review === "prepare" || (next.review === "waiting") !== unchanged) {
            throw new Error("Independent review position changed.");
          }
        }
        if (next.review === "waiting") review.current = { registration, position: next };
        if (held && instruction.action === "inventory" && !instruction.position.review &&
          next.status === "advance" && next.lane === held.lane && next.ticket === held.ticket &&
          next.head !== held.head && next.cursor !== held.cursor) review.current = null;
        setPosition(next);
      };
      const outcome = await command(account, registration, instruction, controller.signal, observe,
        () => stop.current, setChecking);
      if (!controller.signal.aborted) {
        if (releasing && outcome === "released") attempts.current.set(releasing, outcome);
        setStatus(priorRelease ?? outcome);
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        setPosition(undefined);
        if (error instanceof StudyRefusal) setRefusal(error.display);
        if (error instanceof StudyHalt) {
          const code = error.reason;
          setStatus(code === "invalid" ? "invalidResult" :
            code === "admission" || code === "complete" ? "boundary" : code);
        } else if (panelReadOnly(account, registration)) setStatus("panelUnconfirmed");
        else setStatus(instruction.action === "release" ? "unresolved" : "error");
      }
    } finally {
      if (!controller.signal.aborted) {
        request.current = null;
        setChecking(undefined);
        setBusy(undefined);
      }
    }
  }

  const phase = position?.status;
  const collection = position?.collection;
  const progress = position && (position.lane === 0 ? t.panel : t.study + " " + position.lane);
  const inventory = position?.review === "prepare" ? t.prepareState :
    position?.review === "waiting" ? t.waiting : t.inventoryState;
  const advance = position?.lane === 2 ? t.handoff : t.advanceState;
  const summary = position?.panel ? t[position.panel] : collection ? t[collection] :
    phase === "enter" ? t.enterState : phase === "inventory" ? inventory :
    phase === "advance" ? advance : phase ? t[phase] : "";
  const active = checking ? pausing ? t.ending : t[checking] :
    busy === "startingPanel" ? t.startingPanel : pausing ? t.stopping : t.active;
  const note = busy ? active : status === "observed" ? summary :
    status === "stopped" && position?.lane === 2 && phase === "advance" ? t.stopped + " " + t.handoff : t[status];
  return <><section className={styles.study} aria-labelledby="controlled-title">
    <h2 id="controlled-title">{t.heading}</h2>
    <label>{t.registration}
      <input maxLength={64} autoComplete="off" spellCheck={false} disabled={!!busy} value={registration}
        aria-invalid={!!registration && !valid} aria-describedby="study-note"
        onChange={event => {
          touched.current = true;
          discovery.current?.abort();
          const next = event.target.value.trim();
          setRegistration(next);
          setPosition(undefined);
          setPermission("");
          setRefusal(undefined);
          setStatus(panelReadOnly(account, next) ? "panelUnconfirmed" : "start");
        }} />
    </label>
    <p id="study-note" ref={message} tabIndex={-1} role="status">
      {registration && !valid ? t.invalid : refusal?.lookupFailed ? t.lookupFailed :
        refusal?.notice ? <UiText text={refusal.notice} /> : note}
      {refusal?.detail && <span><UiText text={refusal.detail} /></span>}
      <RequestReference id={refusal?.requestId} />
      {refusal?.notice && (status === "unresolved" || status === "panelUnconfirmed") && <span>{t[status]}</span>}
      {position && phase !== "release" && <span>{progress} · {t.contacts} {position.contacts}</span>}
    </p>
    {status !== "previewed" && <>
      <p>{t.autoRecovery}</p>
      <div className={styles.commands}>
        <button type="button" disabled={!valid || !!busy} onClick={() => void run({ action: "read" })}>{t.read}</button>
        {!busy && status === "start" &&
          <button type="button" disabled={!valid} onClick={() => void run({ action: "stage" })}>{t.stage}</button>}
        {!busy && (status === "start" || status === "staged") &&
          <button type="button" disabled={!valid} onClick={() => void run({ action: "register" })}>{t.register}</button>}
      </div>
    </>}
    {!busy && status === "observed" && position && phase === "release" &&
      <button type="button" aria-describedby="study-note"
        onClick={() => void run({ action: "release", position })}>{t.releaseButton}</button>}
    {!busy && status === "observed" && phase === "enter" && position && <>
      <label>{t.permission}
        <input type="password" autoComplete="off" maxLength={36} value={permission}
          onChange={event => setPermission(event.target.value)} />
      </label>
      <button type="button" disabled={!identifier(permission)}
        onClick={() => void run({ action: "enter", position, permission })}>{t.enter}</button>
    </>}
    {!busy && status === "observed" && position && phase === "inventory" && position.review !== "waiting" &&
      <button type="button" onClick={() => void run({ action: "inventory", position })}>
        {position.review === "prepare" ? t.prepare : t.inventory}
      </button>}
    {!busy && status === "observed" && position && phase === "advance" &&
      (!collection || collection === "ready" || collection === "approved") && <>
      <p id="study-cost">{t.hint}</p>
      <button type="button" aria-describedby="study-note study-cost"
        onClick={() => void run({ action: "advance", position })}>
        {position.panel === "absent" ? t.startPanel : collection === "ready" ? t.collect : t.advance}
      </button>
    </>}
    {(busy === "advance" || checking) && <button type="button" disabled={pausing} onClick={() => {
      stop.current = true;
      message.current?.focus();
      // Only the read after a failed start or a later status check is stoppable.
      if (checking && (busy === "startingPanel" || busy === "read") && panelReadOnly(account, registration)) {
        request.current?.abort();
        request.current = null;
        setChecking(undefined);
        setBusy(undefined);
        setStatus("checkStopped");
      } else setPausing(true);
    }}>{checking ? t.stopChecking : t.stop}</button>}
  </section>
    {!busy && status === "observed" && position?.status === "complete" && !!position.subjects &&
      <ControlledReader account={account} registration={registration} expected={position.cursor} subjects={position.subjects} />}
  </>;
}

import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import { ControlledReader } from "./StudyReader";
import { UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { RequestReference } from "./components/RequestReference";
import { command, identifier, seal, StudyHalt, StudyRefusal, type Instruction, type Position } from "./studyProgress";
import styles from "./study-commands.module.css";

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

export default function StudyCommands({ account }: { account: AccountSession }) {
  const t = labels[useWebsiteLanguage()];
  const [registration, setRegistration] = useState("");
  const [permission, setPermission] = useState("");
  const [position, setPosition] = useState<Position>();
  const [status, setStatus] = useState<"start" | "staged" | "stopped" | "observed" | "error" |
    "unknown" | "failed" | "invalidResult" | "released" | "unresolved" | "boundary">("start");
  const attempts = useRef(new Map<string, "released" | "unresolved">());
  const [busy, setBusy] = useState<Instruction["action"]>();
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
  async function run(instruction: Instruction) {
    if (!valid || request.current || account.snapshot().status !== "authenticated") return;
    const controller = new AbortController();
    request.current = controller;
    stop.current = false;
    setRefusal(undefined);
    setPausing(false);
    setPermission("");
    setBusy(instruction.action);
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
      const outcome = await command(account, registration, instruction, controller.signal, observe, () => stop.current);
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
        } else setStatus(instruction.action === "release" ? "unresolved" : "error");
      }
    } finally {
      if (!controller.signal.aborted) {
        request.current = null;
        setBusy(undefined);
      }
    }
  }

  const phase = position?.status;
  const progress = position && (position.lane === 0 ? t.panel : t.study + " " + position.lane);
  const inventory = position?.review === "prepare" ? t.prepareState :
    position?.review === "waiting" ? t.waiting : t.inventoryState;
  const advance = position?.lane === 2 ? t.handoff : t.advanceState;
  const summary = phase === "enter" ? t.enterState : phase === "inventory" ? inventory :
    phase === "advance" ? advance : phase ? t[phase] : "";
  const note = busy ? pausing ? t.stopping : t.active : status === "observed" ? summary :
    status === "stopped" && position?.lane === 2 && phase === "advance" ? t.stopped + " " + t.handoff : t[status];
  return <><section className={styles.study} aria-labelledby="controlled-title">
    <h2 id="controlled-title">{t.heading}</h2>
    <label>{t.registration}
      <input maxLength={64} autoComplete="off" spellCheck={false} disabled={!!busy} value={registration}
        aria-invalid={!!registration && !valid} aria-describedby="study-note"
        onChange={event => {
          setRegistration(event.target.value.trim());
          setPosition(undefined);
          setPermission("");
          setRefusal(undefined);
          setStatus("start");
        }} />
    </label>
    <p id="study-note" ref={message} tabIndex={-1} role="status">
      {registration && !valid ? t.invalid : refusal?.notice ? <UiText text={refusal.notice} /> : note}
      {refusal?.detail && <span><UiText text={refusal.detail} /></span>}
      <RequestReference id={refusal?.requestId} />
      {refusal?.notice && status === "unresolved" && <span>{t.unresolved}</span>}
      {position && phase !== "release" && <span>{progress} · {t.contacts} {position.contacts}</span>}
    </p>
    <div className={styles.commands}>
      <button type="button" disabled={!valid || !!busy} onClick={() => void run({ action: "read" })}>{t.read}</button>
      {!busy && status === "start" &&
        <button type="button" disabled={!valid} onClick={() => void run({ action: "stage" })}>{t.stage}</button>}
      {!busy && (status === "start" || status === "staged") &&
        <button type="button" disabled={!valid} onClick={() => void run({ action: "register" })}>{t.register}</button>}
    </div>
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
    {!busy && status === "observed" && position && phase === "advance" && <>
      <p id="study-cost">{t.hint}</p>
      <button type="button" aria-describedby="study-cost"
        onClick={() => void run({ action: "advance", position })}>{t.advance}</button>
    </>}
    {busy === "advance" && <button type="button" disabled={pausing} onClick={() => {
      stop.current = true;
      setPausing(true);
      message.current?.focus();
    }}>{t.stop}</button>}
  </section>
    {!busy && status === "observed" && position?.status === "complete" && !!position.subjects &&
      <ControlledReader account={account} registration={registration} expected={position.cursor} subjects={position.subjects} />}
  </>;
}

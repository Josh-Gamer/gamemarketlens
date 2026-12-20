"""One local, fail-closed question. Never used by normal report generation."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic

from game_market_intel.research_reports.quality_pair.claim_graph import (
    Link,
    Relation,
    wording,
)
from tools.experiment_common_review import Decision, Question

FIXED: dict[str, Relation] = {
    "observation": "observation",
    "quotation": "testimony",
    "recommendation": "action",
    "scenario_assumption": "scenario",
}
ANALYSIS: dict[str, Relation] = {
    "对证据的解释": "interpretation",
    "不同产品的体验对照": "experience_contrast",
    "市场排名": "market_rank",
    "产品替代关系": "substitution",
    "受众重合": "audience_overlap",
    "商业竞争关系": "commercial_rivalry",
}


@dataclass(frozen=True, repr=False)
class View:
    statement: str
    evidence: tuple[str, ...]
    candidates: tuple[str, ...]


def project(q: Question, clear: Callable[[str], str | None]) -> View:
    """Project only locally approved excerpts, never source metadata or URLs."""
    q.check()

    def excerpt(value: str) -> str:
        # Redaction is a separate custody decision. Never truncate a possible
        # qualification or silently omit a long premise to force a decision.
        part = clear(value)
        if (
            not part
            or not part.strip()
            or len(part) > 480
            or re.search(r"[@\\]|://|[\x00-\x1f\u202a-\u202e]|[\w-]{40,}", part)
        ):
            raise PermissionError("No cleared local excerpt.")
        return part

    main = " · ".join(excerpt(w.text) for w in wording(q.unit["draft"]))
    rows = tuple(excerpt(x["statement"]) for x in q.evidence)
    choices = tuple(
        " · ".join(excerpt(w.text) for w in wording(x["draft"])) for x in q.candidates
    )
    q.check()
    return View(main, rows, choices)


def decide(q: Question, role: Relation, selected: tuple[int, ...]) -> Decision:
    q.check()
    fixed = FIXED.get(q.unit["classification"])
    if (
        role not in ((fixed,) if fixed else tuple(ANALYSIS.values()))
        or role == "experience_contrast"
        and len(q.unit.get("subject_ids", ())) < 2
        or role == "action"
        and not selected
        or len(set(selected)) != len(selected)
        or any(type(i) is not int or not 0 <= i < len(q.candidates) for i in selected)
    ):
        raise ValueError("Incompatible role or dependency.")
    link = Link(
        unit_id=q.unit["unit_id"],
        relation=role,
        depends_on=tuple(q.candidates[i]["unit_id"] for i in selected),
    )
    return Decision(q.key, link, True, True)


def ask(q: Question, clear: Callable[[str], str | None]) -> Decision | None:
    """Run only in the dedicated custody process with a local revocation guard."""
    from tkinter import BooleanVar, Canvas, Event, Misc, StringVar, Tk, ttk

    view = project(q, clear)
    end = monotonic() + (q.until - datetime.now(UTC)).total_seconds()
    window = Tk()
    window.withdraw()
    window.title("GameMarketLens · 共同草稿核对")
    result: Decision | None = None
    failed = False
    timer: str | None = None

    def close() -> None:
        window.withdraw()
        window.quit()

    def failed_callback(*_: object) -> None:
        nonlocal failed
        failed = True
        close()

    window.report_callback_exception = failed_callback
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda _: close())
    try:
        remaining = StringVar(window)
        ttk.Label(window, textvariable=remaining, padding=8).pack(anchor="w")
        actions = ttk.Frame(window, padding=8)
        actions.pack(side="bottom", fill="x")
        height = min(580, int(window.winfo_screenheight() * 0.58))
        width = min(790, int(window.winfo_screenwidth() * 0.78))
        canvas = Canvas(window, width=width, height=height, takefocus=True)
        scroll = ttk.Scrollbar(window, command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        wrapper = ttk.Frame(canvas, padding=12)
        frame = canvas.create_window(0, 0, anchor="nw", window=wrapper)
        wrap = width - 95
        labels: list[ttk.Label] = []

        def label(parent: ttk.Frame, content: str) -> None:
            item = ttk.Label(parent, text=content, wraplength=wrap, justify="left")
            item.pack(anchor="w", pady=4)
            labels.append(item)

        label(wrapper, "核对这条主张")
        label(wrapper, view.statement)
        for i, row in enumerate(view.evidence):
            kind = "支持" if i < len(q.unit["support"]) else "反证"
            label(wrapper, f"{kind} {i + 1}    {row}")
        role = StringVar(window)
        fixed = FIXED.get(q.unit["classification"])
        choices = {
            k: value
            for k, value in ANALYSIS.items()
            if value != "experience_contrast" or len(q.unit.get("subject_ids", ())) >= 2
        }
        if fixed is None:
            label(wrapper, "这条主张描述了什么关系？")
            ttk.Combobox(
                wrapper, state="readonly", values=tuple(choices), textvariable=role
            ).pack(anchor="w")
        else:
            meaning = dict(
                observation="事实观察",
                testimony="引述",
                scenario="情景假设",
                action="行动建议，至少需要一个前提",
            )
            label(wrapper, meaning[fixed])
        if q.advice is not None:
            label(wrapper, "另有辅助意见，请依据材料独立核对。")
        if view.candidates:
            label(wrapper, "勾选全部必要的直接前提。仅共享引用时不要勾选。")
        flags: list[BooleanVar] = []
        for i, statement in enumerate(view.candidates, 1):
            line = ttk.Frame(wrapper)
            line.pack(fill="x")
            checked = BooleanVar(window)
            flags.append(checked)
            item = ttk.Checkbutton(line, text=str(i), variable=checked)
            item.pack(side="left", anchor="n", pady=4)
            label(line, statement)

        def fit(event: Event[Canvas]) -> None:
            canvas.itemconfigure(frame, width=event.width)
            for item in labels:
                item.configure(wraplength=max(100, event.width - 95))

        def reveal(event: Event[Misc]) -> None:
            parent = event.widget.master
            if parent is wrapper or parent in wrapper.winfo_children():
                y = event.widget.winfo_rooty() - wrapper.winfo_rooty()
                size = max(1, wrapper.winfo_height())
                top, bottom = canvas.yview()
                if y < top * size or y > bottom * size - 35:
                    canvas.yview_moveto(max(0, y - 20) / size)

        def scroll_by(delta: int) -> None:
            canvas.yview_scroll(delta, "units")

        canvas.bind("<Configure>", fit)
        wrapper.bind(
            "<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        window.bind("<MouseWheel>", lambda e: scroll_by(-1 if e.delta > 0 else 1))
        window.bind("<Prior>", lambda _: scroll_by(-7))
        window.bind("<Next>", lambda _: scroll_by(7))
        window.bind("<FocusIn>", reveal)
        message = StringVar(window)
        ttk.Label(actions, textvariable=message, wraplength=width - 40).pack(anchor="w")

        def accept() -> None:
            nonlocal result
            selected = tuple(i for i, flag in enumerate(flags) if flag.get())
            if not (fixed or role.get()) or canvas.yview()[1] < 0.999:
                message.set("请先核对至末尾并选定关系，无法确认请暂停。")
                return
            try:
                result = decide(q, fixed or choices[role.get()], selected)
            except ValueError:
                message.set("主张关系与所选前提不符，无法确认请暂停。")
                return
            close()

        ttk.Button(actions, text="暂停，不提交", command=close).pack(side="left")
        ttk.Button(actions, text="确认支持范围与直接前提", command=accept).pack(
            side="right"
        )

        def heartbeat() -> None:
            nonlocal timer
            timer = None
            q.check()
            seconds = end - monotonic()
            if seconds <= 0:
                failed_callback()
                return
            remaining.set(f"仅本机核对 · 最多剩余 {int(seconds)} 秒 · Esc 暂停")
            timer = window.after(min(250, max(1, int(seconds * 1000))), heartbeat)

        q.check()
        if monotonic() >= end:
            return None
        heartbeat()
        if failed or monotonic() >= end:
            return None
        window.deiconify()
        window.mainloop()
    finally:
        try:
            if timer is not None:
                window.after_cancel(timer)
        finally:
            window.destroy()
    q.check()
    return None if failed or monotonic() >= end else result

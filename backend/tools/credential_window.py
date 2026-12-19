"""Interactive Windows management only. Never opens a connection or issues a ticket."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

if __name__ == "__main__":
    if (
        not (
            len(sys.argv) == 3
            or len(sys.argv) == 4
            and sys.argv[1] == "--render"
            or len(sys.argv) == 6
            and sys.argv[1] == "--all"
        )
        or not sys.flags.isolated
        or not sys.dont_write_bytecode
        or sys.platform != "win32"
    ):
        raise SystemExit(2)
    logging.disable(sys.maxsize)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import render_credential, render_window
from tools.database_diagnostics import Denied, Role
from tools.database_plan import _unique, checksum
from tools.database_session import Target
from tools.database_window import Parent, PrivateRoot
from tools.project_credentials import SLOTS, Api, Slot, Unavailable, clear, save, status


def mapping(path: Path, pin: str) -> Target:
    """A trusted launcher verifies this non-secret mapping. It grants no data access."""
    if (
        not path.is_absolute()
        or not path.is_file()
        or path.is_symlink()
        or path.stat().st_size > 4096
        or not checksum(pin)
    ):
        raise Denied
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise Denied
    record = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    target = Target(**record.pop("target"))
    if record != {
        "version": "GameMarketLens/credentials/v1",
        "environment": "neon-production",
        "provider": "original-project-responses-read",
    }:
        raise Denied
    return target


class Manager:
    def __init__(
        self, root: tk.Tk, target: Target, scope: render_credential.Scope | None = None
    ):
        self.root = root
        self.target = target
        root.title("GameMarketLens  ·  Windows 本机凭据管理")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _: self.close())
        root.report_callback_exception = self.failed
        self.render: render_window.Manager | None = None
        if scope is None:
            box = ttk.Frame(root, padding=18)
        else:
            tabs = ttk.Notebook(root)
            tabs.grid(sticky="nsew")
            database = ttk.Frame(tabs)
            observer = ttk.Frame(tabs)
            tabs.add(database, text="Neon 与 OpenAI")
            tabs.add(observer, text="Render 只读")
            box = ttk.Frame(database, padding=18)
            self.render = render_window.Manager(root, scope, observer)
            tabs.bind("<<NotebookTabChanged>>", lambda _: self.switched())
        box.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)
        ttk.Label(
            box, text="只保存到本机当前 Windows 用户。不会连接数据库或请求供应商。"
        ).grid(row=0, columnspan=3, sticky="w")
        ttk.Label(
            box,
            text=f"Neon    {target.project}    {target.branch}    {target.database}",
        ).grid(row=1, columnspan=3, sticky="w", pady=6)
        self.labels: dict[Slot, ttk.Label] = {}
        for i, slot in enumerate(SLOTS, 2):
            label = (
                target.login(slot)
                if isinstance(slot, Role)
                else "原项目 · Responses 只读"
            )
            ttk.Label(box, text=slot.value).grid(
                row=i, column=0, sticky="w", padx=(0, 10)
            )
            ttk.Label(box, text=label).grid(row=i, column=1, sticky="w", padx=(0, 10))
            self.labels[slot] = ttk.Label(box)
            self.labels[slot].grid(row=i, column=2, sticky="w")
        self.choice = ttk.Combobox(
            box, values=tuple(slot.value for slot in SLOTS), state="readonly", width=24
        )
        self.choice.grid(row=6, column=0, sticky="ew", pady=12)
        self.choice.bind("<<ComboboxSelected>>", lambda _: self.reset())
        self.choice.current(0)
        self.entry = ttk.Entry(box, show="*", exportselection=False, width=60)
        self.entry.grid(row=6, column=1, columnspan=2, sticky="ew", padx=8)
        self.entry.bind("<Return>", lambda _: self.store())
        for action in ("<<Cut>>", "<<Copy>>"):
            self.entry.bind(action, lambda _: "break")
        self.confirm = tk.BooleanVar(master=root)
        self.check = ttk.Checkbutton(
            box,
            text="确认是原项目只读 Key，仅可读取历史回复及输入，非生成或管理密钥",
            variable=self.confirm,
        )
        self.check.grid(row=7, columnspan=3, sticky="w")
        ttk.Button(box, text="保存或替换所选项", command=self.store).grid(
            row=8, column=0, pady=10
        )
        ttk.Button(box, text="清除所选项", command=self.erase).grid(row=8, column=1)
        ttk.Button(
            box,
            text="清除本项目四项" if scope is None else "清除本项目全部五项",
            command=self.erase_all,
        ).grid(row=8, column=2)
        self.note = ttk.Label(box, wraplength=680)
        self.note.grid(row=9, columnspan=3, sticky="w")
        ttk.Button(box, text="刷新状态", command=self.refresh).grid(
            row=10, column=0, pady=(10, 0)
        )
        ttk.Button(box, text="关闭并保留已保存项", command=self.close).grid(
            row=10, column=2, pady=(10, 0)
        )
        self.refresh()
        self.reset()

    def failed(self, *args: object) -> None:
        self.close()

    def switched(self) -> None:
        if self.render is not None:
            self.entry.delete(0, tk.END)
            self.confirm.set(False)
            self.render.reset()
            self.refresh()

    def close(self) -> None:
        if self.render is not None:
            self.render.reset()
        self.entry.delete(0, tk.END)
        self.root.destroy()

    def selected(self) -> Slot:
        pos = self.choice.current()
        if not 0 <= pos < len(SLOTS):
            raise Denied
        return SLOTS[pos]

    def refresh(self) -> None:
        if self.render is not None:
            self.render.note.configure(text=render_credential.status(self.render.scope))
        for slot in tuple(self.labels):
            self.labels[slot].configure(text=status(self.target, slot))

    def reset(self) -> None:
        self.entry.delete(0, tk.END)
        self.confirm.set(False)
        api = self.selected() is Api.HISTORY
        self.check.configure(state="normal" if api else "disabled")
        self.note.configure(
            text="请输入原项目专用只读 Key，并核实上方限制。"
            if api
            else "请输入所选角色的 Neon 直连 URL，回车保存。已保存的项无需重填。"
        )
        self.entry.focus_set()

    def store(self) -> None:
        slot = self.selected()
        replace = status(self.target, slot) != "未保存"
        value = self.entry.get()
        self.entry.delete(0, tk.END)
        if not value:
            self.note.configure(text="输入为空，未更改。")
            return
        if replace and not messagebox.askyesno(
            "替换单项", f"确认替换 {slot.value}？", parent=self.root, default="no"
        ):
            return
        try:
            save(
                self.target,
                slot,
                value,
                replace=replace,
                readonly_project=self.confirm.get(),
            )
        except Unavailable:
            message = "凭据管理器不可用，无法确认保存。未写入其他存储。"
        except Denied:
            message = "未确认保存。请核对角色、直连地址、密钥类型、用途及是否重复。"
        else:
            message = f"{slot.value} 已保存并通过本机读回。远端权限须在获准使用时核实。"
            if not replace:
                for i, next_slot in enumerate(SLOTS):
                    if status(self.target, next_slot) == "未保存":
                        self.choice.current(i)
                        break
        self.reset()
        self.refresh()
        self.note.configure(text=message)

    def erase(self) -> None:
        self.remove((self.selected(),))

    def erase_all(self) -> None:
        self.remove(SLOTS)

    def remove(self, slots: tuple[Slot, ...]) -> None:
        self.reset()
        selected = "、".join(slot.value for slot in slots)
        extra = self.render if slots == SLOTS else None
        if extra is not None:
            extra.reset()
            selected += "、Render 只读"
        if not messagebox.askyesno(
            "删除本机凭据",
            f"确认清除 {selected}？不撤销远端密钥。",
            parent=self.root,
            default="no",
        ):
            return
        try:
            for slot in slots:
                clear(self.target, slot)
            if extra is not None:
                render_credential.clear(extra.scope)
        except Denied:
            self.note.configure(text="清除中断，逐项核对当前状态。")
        else:
            self.note.configure(text="已核实所选本机条目不存在。")
        self.refresh()


def main() -> None:
    if any(
        key in os.environ
        for key in ("TCL_LIBRARY", "TK_LIBRARY", "TCLLIBPATH", "SSLKEYLOGFILE")
    ):
        raise Denied
    parent = Parent()
    try:
        window: Manager | render_window.Manager
        if len(sys.argv) == 4 and sys.argv[1] == "--render":
            scope = render_window.mapping(Path(sys.argv[2]), sys.argv[3])
            root = PrivateRoot()
            window = render_window.Manager(root, scope)
        else:
            combined = len(sys.argv) == 6
            index = 2 if combined else 1
            target = mapping(Path(sys.argv[index]), sys.argv[index + 1])
            extra = (
                render_window.mapping(Path(sys.argv[4]), sys.argv[5])
                if combined
                else None
            )
            root = PrivateRoot()
            window = Manager(root, target, extra)

        def watch() -> None:
            if parent.alive():
                root.after(200, watch)
            else:
                window.close()

        watch()
        root.mainloop()
    finally:
        parent.close()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        os._exit(1)

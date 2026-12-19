"""Render-only view of the local credential manager. No access to the other slots."""

from __future__ import annotations

import hashlib
import json
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import render_credential as vault
from .database_diagnostics import Denied
from .database_plan import _unique, checksum
from .project_credentials import Invalid, Missing, Unavailable


def mapping(path: Path, pin: str) -> vault.Scope:
    if not (
        path.is_absolute()
        and path.is_file()
        and not path.is_symlink()
        and path.stat().st_size <= 1024
        and checksum(pin)
    ):
        raise Denied
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise Denied
    fields = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if type(fields) is not dict or set(fields) != {"workspace", "service", "purpose"}:
        raise Denied
    bound = vault.Scope(**fields)
    bound.name()
    return bound


class Manager:
    def __init__(self, root: tk.Tk, scope: vault.Scope, host: ttk.Frame | None = None):
        self.root = root
        self.scope = scope
        scope.name()
        if host is None:
            root.title("GameMarketLens · Render 只读凭据")
            root.protocol("WM_DELETE_WINDOW", self.close)
            root.bind("<Escape>", lambda _: self.close())
            root.report_callback_exception = self.failed
        box = ttk.Frame(host if host is not None else root, padding=20)
        box.grid(sticky="nsew")
        self.workspace = tk.BooleanVar(master=root)
        self.permissions = tk.BooleanVar(master=root)
        ttk.Label(
            box,
            text="保存至当前 Windows 用户的本机凭据管理器。不会联网或更改其他四项。",
        ).grid(row=0, columnspan=3, sticky="w")
        ttk.Label(
            box, text=f"工作区   {scope.workspace}     服务   {scope.service}"
        ).grid(row=1, columnspan=3, sticky="w", pady=6)
        ttk.Checkbutton(
            box,
            text="已在 Render 核对上方工作区和服务，这把密钥仅属于该工作区",
            variable=self.workspace,
        ).grid(row=2, columnspan=3, sticky="w")
        ttk.Checkbutton(
            box,
            text="只有 Services 服务信息和 Deploys 部署信息为 Read",
            variable=self.permissions,
        ).grid(row=3, columnspan=3, sticky="w")
        ttk.Label(
            box,
            text="请确认环境变量与机密文件、运行部署及其余权限全部关闭。权限不符请关闭窗口。",
        ).grid(row=4, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(box, text="Render API Key").grid(row=5, column=0, sticky="w")
        self.entry = ttk.Entry(box, show="*", exportselection=False, width=50)
        self.entry.grid(row=5, column=1, columnspan=2, sticky="ew")
        self.entry.bind("<Return>", lambda _: self.store())
        for action in ("<<Cut>>", "<<Copy>>"):
            self.entry.bind(action, lambda _: "break")
        self.note = ttk.Label(box, text=vault.status(scope), wraplength=550)
        self.note.grid(row=6, columnspan=3, sticky="w", pady=10)
        ttk.Button(box, text="保存或替换 Render", command=self.store).grid(
            row=7, column=0, padx=(0, 12)
        )
        ttk.Button(box, text="关闭并保留已保存项", command=self.close).grid(
            row=7, column=1
        )
        ttk.Button(box, text="清除此项", command=self.erase).grid(
            row=7, column=2, sticky="e"
        )

    def failed(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self.entry.delete(0, tk.END)
        self.root.destroy()

    def reset(self) -> None:
        self.entry.delete(0, tk.END)
        self.workspace.set(False)
        self.permissions.set(False)

    def store(self) -> None:
        if not self.workspace.get() or not self.permissions.get():
            self.entry.delete(0, tk.END)
            self.note.configure(text="请先完成工作区和权限核对，再输入密钥。未保存。")
            return
        value = self.entry.get()
        self.reset()
        try:
            replace = True
            try:
                vault.current(self.scope)
            except Missing:
                replace = False
            except Invalid:
                pass
            if replace and not messagebox.askyesno(
                "替换 Render",
                "仅替换当前工作区的只读凭据？",
                parent=self.root,
                default="no",
            ):
                return
            vault.save(self.scope, value, confirmed=vault.READ, replace=replace)
        except Unavailable:
            self.note.configure(text="凭据管理器不可用，未写入其他位置。")
        except Denied:
            self.note.configure(text="未确认保存。请核对工作区、类型和权限。")
        else:
            self.note.configure(text=vault.status(self.scope) + " 可以关闭窗口。")

    def erase(self) -> None:
        self.reset()
        if messagebox.askyesno(
            "仅清除 Render",
            "清除此项本机保存？不会撤销远端密钥。",
            parent=self.root,
            default="no",
        ):
            try:
                vault.clear(self.scope)
            except Denied:
                self.note.configure(text="清除结果未确认，请重新核对状态。")
            else:
                self.note.configure(text=vault.status(self.scope))

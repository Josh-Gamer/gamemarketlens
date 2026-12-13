"""Dedicated local credential window. Use -I -B with a reviewed plan path and digest."""

from __future__ import annotations

import asyncio
import ctypes
import logging
import os
import sys
import threading
import tkinter as tk
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tkinter import ttk

if __name__ == "__main__":
    if (
        len(sys.argv) != 3
        or not sys.flags.isolated
        or not sys.dont_write_bytecode
        or sys.platform != "win32"
    ):
        raise SystemExit(2)
    logging.disable(sys.maxsize)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.database_diagnostics import Denied, Role
from tools.database_plan import Authority, Purpose, launch
from tools.database_session import (
    Permit,
    Reason,
    Session,
    Target,
)


class PrivateRoot(tk.Tk):
    def readprofile(self, baseName: str, className: str) -> None:
        """Do not evaluate local .py or Tcl startup profiles."""
        return


class Parent:
    """Hold the launching shell's process object across PID reuse."""

    _kernel: ctypes.CDLL
    _done: threading.Event
    _monitor: threading.Thread

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise Denied
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel.OpenProcess.restype = ctypes.c_void_p
        self._handles: list[ctypes.c_void_p] = []
        self._done = threading.Event()
        try:
            pid = os.getppid()
            image = self._pin(pid)
            # The Windows venv redirector outlives a closed PowerShell.
            if image == Path(sys.executable):
                image = self._pin(self._launcher_parent(pid))
            if image.name.lower() not in {"pwsh.exe", "powershell.exe"}:
                raise Denied
            self._monitor = threading.Thread(target=self._watch, daemon=True)
            self._monitor.start()
        except BaseException:
            self._release()
            raise

    def _pin(self, pid: int) -> Path:
        if pid <= 0:
            raise Denied
        # SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
        handle = ctypes.c_void_p(self._kernel.OpenProcess(0x101000, False, pid))
        if not handle:
            raise Denied
        self._handles.append(handle)
        name = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint32(len(name))
        if not self._kernel.QueryFullProcessImageNameW(
            handle, 0, name, ctypes.byref(size)
        ):
            raise Denied
        return Path(name.value)

    def _launcher_parent(self, pid: int) -> int:
        class Entry(ctypes.Structure):
            _fields_ = [
                ("size", ctypes.c_uint32),
                ("usage", ctypes.c_uint32),
                ("pid", ctypes.c_uint32),
                ("heap", ctypes.c_size_t),
                ("module", ctypes.c_uint32),
                ("threads", ctypes.c_uint32),
                ("parent", ctypes.c_uint32),
                ("priority", ctypes.c_int32),
                ("flags", ctypes.c_uint32),
                ("name", ctypes.c_wchar * 260),
            ]

        kernel = self._kernel
        kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        snapshot = ctypes.c_void_p(kernel.CreateToolhelp32Snapshot(2, 0))
        if snapshot.value == ctypes.c_void_p(-1).value:
            raise Denied
        try:
            entry = Entry()
            entry.size = ctypes.sizeof(entry)
            found = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while found:
                if entry.pid == pid:
                    return int(entry.parent)
                found = kernel.Process32NextW(snapshot, ctypes.byref(entry))
            raise Denied
        finally:
            kernel.CloseHandle(snapshot)

    def alive(self) -> bool:
        return all(
            self._kernel.WaitForSingleObject(handle, 0) == 258
            for handle in self._handles
        )

    def _watch(self) -> None:
        while not self._done.wait(0.05):
            if not self.alive():
                # Also end a stuck native dialog or driver call.
                if not self._done.wait(0.25):
                    os._exit(3)
                return

    def _release(self) -> None:
        for handle in self._handles:
            self._kernel.CloseHandle(handle)

    def close(self) -> None:
        self._done.set()
        self._monitor.join()
        self._release()


class Window:
    def __init__(self, root: tk.Tk, target: Target, authority: Authority) -> None:
        self.target = target
        self.authority = authority
        self.root = root
        self.session: Session | None = None
        self.pending: asyncio.Task[str] | None = None
        self.closed = False
        root.protocol("WM_DELETE_WINDOW", self.stop)
        root.bind("<Escape>", lambda _: self.stop())
        root.report_callback_exception = self._failed
        box = ttk.Frame(root, padding=16)
        box.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)
        ttk.Label(
            box, text="1    已绑定本次计划的直连目标和登录名。目标不可切换。"
        ).grid(row=0, columnspan=3, sticky="w", pady=6)
        self.fields: list[ttk.Entry] = []
        for i, label in enumerate(
            (
                "项目 ID",
                "分支 ID",
                "直连主机",
                "数据库",
                "Migration 登录名",
                "Operator 登录名",
                "Owner 审计登录名",
            ),
            1,
        ):
            ttk.Label(box, text=label).grid(row=i, column=0, sticky="w")
            item = ttk.Entry(
                box,
                width=54,
                exportselection=False,
                validate="key",
                validatecommand=(root.register(self.plain), "%P"),
            )
            item.grid(row=i, column=1, columnspan=2, sticky="ew", pady=2)
            self.fields.append(item)
        for field, value in zip(self.fields, vars(target).values(), strict=True):
            field.insert(0, value)
            field.configure(state="disabled")
        ttk.Label(
            box, text="2    设置建连等待时间。调整需有实测依据，其他时限不变。"
        ).grid(row=9, columnspan=3, sticky="w", pady=6)
        self.wait = ttk.Combobox(
            box, values=("15", "20", "25", "30"), state="readonly", width=10
        )
        self.wait.current(0)
        self.wait.grid(row=10, column=0, sticky="w")
        self.reason = ttk.Combobox(
            box, values=tuple(r.value for r in Reason), state="readonly", width=24
        )
        self.reason.current(0)
        self.reason.grid(row=10, column=1, sticky="w")
        ttk.Label(
            box, text="3    选择角色，首次输入该角色直连 URL。仅保留在此窗口。"
        ).grid(row=11, columnspan=3, sticky="w", pady=6)
        self.role = ttk.Combobox(
            box,
            values=tuple(r.value for r in authority.scope.roles),
            state="readonly",
            width=14,
        )
        self.role.current(0)
        self.role.grid(row=12, column=0, sticky="w")
        self.role.bind("<<ComboboxSelected>>", lambda _: self.reset_input())
        self.entry = ttk.Entry(box, show="*", exportselection=False)
        self.entry.bind("<Return>", lambda _: self.run())
        self.entry.grid(row=12, column=1, sticky="ew")
        self.entry.bind("<<Copy>>", lambda _: "break")
        self.entry.bind("<<Cut>>", lambda _: "break")
        ttk.Button(box, text="清除此角色", command=self.forget).grid(row=12, column=2)
        self.loaded = ttk.Label(box, text="未保存凭据")
        self.loaded.grid(row=13, columnspan=3, sticky="w")
        self.deadline = ttk.Label(box)
        self.deadline.grid(row=14, columnspan=3, sticky="w")
        self.show_deadline()
        ttk.Label(box, text="后续只读计划 SHA-256").grid(row=15, column=0, sticky="w")
        self.pin = ttk.Entry(
            box,
            exportselection=False,
            validate="key",
            validatecommand=(root.register(self.valid_pin), "%P"),
        )
        self.pin.grid(row=15, column=1, sticky="ew")
        ttk.Button(box, text="载入已核计划", command=self.adopt).grid(row=15, column=2)
        self.start = ttk.Button(box, text="只读核验或手动重连", command=self.run)
        self.start.grid(row=16, column=0, sticky="w", pady=10)
        ttk.Button(box, text="取消本次操作", command=self.cancel).grid(row=16, column=1)
        ttk.Button(box, text="清除并关闭", command=self.stop).grid(row=16, column=2)
        self.events = tk.Text(box, width=82, height=8, state="disabled", wrap="word")
        self.events.grid(row=17, columnspan=3, sticky="ew", pady=2)
        self.session = Session(target, authority)
        self.note("输入对应角色的直连 URL 后按回车。每次操作自动核对范围。")

    @staticmethod
    def plain(value: str) -> bool:
        return len(value) <= 253 and not any(c in value for c in "/@?%")

    @staticmethod
    def valid_pin(value: str) -> bool:
        return len(value) <= 64 and all(c in "0123456789abcdef" for c in value)

    def show_deadline(self) -> None:
        scope = self.authority.scope
        self.root.title(
            "GameMarketLens  ·  Goal 3  ·  两项历史存档元数据  ·  Owner 只读"
            if scope.purpose is Purpose.ARCHIVE
            else "GameMarketLens  ·  Goal 3  ·  两项原件与来源许可  ·  Owner 只读"
            if scope.purpose is Purpose.ORIGIN
            else "GameMarketLens  ·  数据库独立只读核验"
        )
        self.deadline.configure(
            text=f"截止 UTC  {scope.valid_until:%Y-%m-%d %H:%M:%S}  {scope.purpose}"
        )

    def adopt(self) -> None:
        if not self.session or self.pending or self.entry.get():
            self.note("请等待操作结束，并清空未提交的登录输入。")
            return
        try:
            self.authority = self.session.adopt(self.pin.get())
        except (Denied, ValueError, OSError, TypeError, KeyError, RecursionError):
            self.note("计划未切换。请核对目标、范围、有效期和已核对的摘要。")
        else:
            self.show_deadline()
            self.note("已切换只读计划。未连接数据库，已载入角色保留。")
        finally:
            self.pin.delete(0, tk.END)

    def _failed(self, *_args: object) -> None:
        self.stop()

    def note(self, text: str) -> None:
        """Display only local status messages and redacted diagnostic codes."""
        self.events.configure(state="normal")
        self.events.insert("end", f"{datetime.now(UTC):%H:%M:%S} UTC    {text}\n")
        self.events.see("end")
        self.events.configure(state="disabled")

    def reset_input(self) -> None:
        self.entry.delete(0, tk.END)
        if self.session:
            roles = [r.value for r in Role if self.session.loaded(r)]
            self.loaded.configure(text="窗口内已载入    " + ("   ".join(roles) or "无"))

    def forget(self) -> None:
        if self.session:
            self.session.forget(Role(self.role.get()))
            self.reset_input()

    def cancel(self) -> None:
        if self.pending:
            self.pending.cancel()
        self.reset_input()
        self.note("本次操作已取消。已载入角色仍可按授权复用。")

    def run(self) -> None:
        if not self.session or self.pending:
            self.note("请等待上次操作结束。")
            return
        try:
            role = Role(self.role.get())
            permit = Permit(
                self.target,
                role,
                min(
                    self.authority.scope.valid_until,
                    datetime.now(UTC) + timedelta(seconds=100),
                ),
                int(self.wait.get()),
                Reason(self.reason.get()),
            )
            if permit.remaining() <= permit.wait:
                raise Denied
            if self.entry.get():
                self.session.supply(role, self.entry.get())
            if not self.session.loaded(role):
                raise Denied
            self.pending = asyncio.create_task(self.session.run(permit))
            self.start.configure(state="disabled")
            self.note(f"{role}    独立只读连接    {permit.wait}s    {permit.reason}")
        except (Denied, ValueError):
            self.note("未连接。请核对授权、UTC 截止时间、等待依据及该角色的输入。")
        finally:
            self.reset_input()

    def update(self) -> None:
        if self.pending and self.pending.done():
            try:
                self.note(self.pending.result())
            except asyncio.CancelledError:
                self.note("cancelled")
            except Denied:
                self.note("denied")
            self.pending = None
            self.start.configure(state="normal")
            self.reset_input()
        self.root.update()

    def stop(self) -> None:
        if not self.closed:
            self.closed = True
            if self.session:
                self.session.close()
            if self.pending:
                self.pending.cancel()
            self.root.destroy()


async def serve(target: Target, authority: Authority) -> None:
    parent = Parent()
    try:
        if any(
            name in os.environ
            for name in ("TCL_LIBRARY", "TK_LIBRARY", "TCLLIBPATH", "SSLKEYLOGFILE")
        ):
            raise Denied
        window = Window(PrivateRoot(), target, authority)
        try:
            while not window.closed and parent.alive():
                window.update()
                await asyncio.sleep(0.035)
        finally:
            window.stop()
    finally:
        parent.close()


if __name__ == "__main__":
    # No child process or detached secret keeper. The OS closes any active
    # read-only socket on exit, even if an async driver cancellation stalls.
    loop = asyncio.SelectorEventLoop()
    try:
        scope = launch(Path(sys.argv[1]), sys.argv[2])
        loop.run_until_complete(serve(*scope))
    except BaseException:
        os._exit(1)
    os._exit(0)

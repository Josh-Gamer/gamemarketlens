"""Windows aggregate job limits for the two measured task-owned workers only."""

from __future__ import annotations

import ctypes as c
import os
from ctypes import wintypes as w


class BasicLimits(c.Structure):
    _fields_ = [
        ("process_time", c.c_int64),
        ("job_time", c.c_int64),
        ("flags", w.DWORD),
        ("min_ws", c.c_size_t),
        ("max_ws", c.c_size_t),
        ("active", w.DWORD),
        ("affinity", c.c_size_t),
        ("priority", w.DWORD),
        ("scheduling", w.DWORD),
    ]


class Io(c.Structure):
    _fields_ = [(name, c.c_uint64) for name in ("ro", "wo", "oo", "rb", "wb", "ob")]


class Limits(c.Structure):
    _fields_ = [
        ("basic", BasicLimits),
        ("io", Io),
        ("process_memory", c.c_size_t),
        ("job_memory", c.c_size_t),
        ("peak_process", c.c_size_t),
        ("peak_job", c.c_size_t),
    ]


class Accounting(c.Structure):
    _fields_ = [
        ("user", c.c_int64),
        ("kernel", c.c_int64),
        ("period_user", c.c_int64),
        ("period_kernel", c.c_int64),
        ("faults", w.DWORD),
        ("total", w.DWORD),
        ("active", w.DWORD),
        ("terminated", w.DWORD),
    ]


class Job:
    def __init__(self):
        assert os.name == "nt"
        self.api = c.WinDLL("kernel32", use_last_error=True)
        self.api.CreateJobObjectW.argtypes = [c.c_void_p, w.LPCWSTR]
        self.api.CreateJobObjectW.restype = w.HANDLE
        self.api.SetInformationJobObject.argtypes = [
            w.HANDLE,
            c.c_int,
            c.c_void_p,
            w.DWORD,
        ]
        self.api.QueryInformationJobObject.argtypes = [
            w.HANDLE,
            c.c_int,
            c.c_void_p,
            w.DWORD,
            c.c_void_p,
        ]
        self.api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        self.api.CloseHandle.argtypes = [w.HANDLE]
        self.handle = self.api.CreateJobObjectW(None, None)
        assert self.handle
        limits = Limits()
        limits.basic.flags = 0x200 | 0x2000  # Aggregate commit; kill on job close.
        limits.job_memory = 512 * 1024 * 1024
        assert self.api.SetInformationJobObject(
            self.handle, 9, c.byref(limits), c.sizeof(limits)
        )
        self.cpu_rate = max(1, round(10000 * 0.5 / os.cpu_count()))
        rate = (w.DWORD * 2)(0x1 | 0x4, self.cpu_rate)
        assert self.api.SetInformationJobObject(
            self.handle, 15, c.byref(rate), c.sizeof(rate)
        )

    def assign(self, process):
        assert self.api.AssignProcessToJobObject(self.handle, int(process._handle))

    def sample(self):
        limits, accounting = Limits(), Accounting()
        assert self.api.QueryInformationJobObject(
            self.handle, 9, c.byref(limits), c.sizeof(limits), None
        )
        assert self.api.QueryInformationJobObject(
            self.handle, 1, c.byref(accounting), c.sizeof(accounting), None
        )
        return {
            "cpu_seconds": (accounting.user + accounting.kernel) / 10000000,
            "peak_commit_mib": limits.peak_job / 1024 / 1024,
            "active_processes": accounting.active,
            "cpu_rate_10000": self.cpu_rate,
            "logical_cpus": os.cpu_count(),
        }

    def close(self):
        assert self.api.CloseHandle(self.handle)

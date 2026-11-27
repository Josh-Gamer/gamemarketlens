"""G17Y's fixed Windows offline Auth0 contract verifier; never provisions resources."""

from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import importlib
import json
import os
import re
import stat
import struct
import subprocess
import sys
import time
import uuid
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, NoReturn

# Direct-file invocation resolves this worktree's existing tools namespace.
_BACKEND = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(_BACKEND))

from game_market_intel.authentication.auth0_profile import (  # noqa: E402
    Auth0ProviderProfileConfiguration,
)
from tools.auth0_post_login_action import render_auth0_post_login_action  # noqa: E402

_REPO = _BACKEND.parent
_SOURCE = _REPO / "infrastructure" / "auth0"
_ADDRESS = "registry.terraform.io/auth0/auth0"
_ENGINE = "1.15.9"
_PROVIDER = "1.56.0"
_LOCK_HASH = "684321b36551b1fa879b45862199ec4089d9672a7687af4cbf0a5489006dcace"
_SOURCE_DIGESTS = {
    "offline/main.tf": (
        "a6e8412b3a4f430b4cf7b960b8026c60632eddb2b28d945631ad8c317d8c70cb"
    ),
    "modules/post_login_action/main.tf": (
        "d81835c5120519eeb74810e423bc4935cb128957ffe84c72ba291835134e23db"
    ),
    "offline/tests/offline.tftest.hcl": (
        "efe132fb5870bf1d1ff0a268c409a94eabe2077f210796357ffcc859490befc6"
    ),
}
_RENDERER_HASH = "abadd669a931073f1b8b753127c1cf8f0dd57ac766c9a56755b2e43dbbae3b52"
_BODY_HASH = "1df71cbc69fd05e211c3c859b80ba8492b0279ea425817a09c2f4e91fbc7b913"
_ENGINE_HASH = "4e66e3d07cc765e69cdafe7b5b8b95bdf83a9f246746ede347353d42f489fda7"
_PROVIDER_HASH = "f812c54e7bdeea99cf3c729e65861f0a7f22bf66743f4e2f2057fb5994d892ee"
_ARCHIVES = {
    "windows_amd64": (
        "9cc9f2113fb4b06ddd4a51af7f3d0afe7efcf50f496fc2c4ce581ceccd2c96e9",
        "sI7TR+r59/fnOUNsYW7JVCREGy17OZLNkjnc6m6WcNQ=",
        _PROVIDER_HASH,
        "terraform-provider-auth0_v1.56.0.exe",
    ),
    "linux_amd64": (
        "917d48ee0666a1d49c875901fb37cdfd9f6f826aea598ed260271fb66d589d40",
        "63iVrTRd6MI+ms1rBbea0VZ+RUwOGpZU5fbADKliTw4=",
        "e90d4c9f3f41da8c1645f18e62164bcb992cdcdfc7c84624c02b293279414559",
        "terraform-provider-auth0_v1.56.0",
    ),
}
_PROFILE = {
    "client_identity": "gmi-offline-client",
    "connection_id": "con_gmi_offline",
    "connection_name": "Gmi-Offline",
    "attestation_claim_name": "https://gmi.example/claims/auth0-session-attestation",
}
_TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<comment>\#[^\n]*|//[^\n]*|/\*[\s\S]*?\*/)"
    r'|(?P<string>"(?:[^"\\\r\n]|\\(?:["\\nrt]|u[0-9a-fA-F]{4}))*")'
    r"|(?P<word>[A-Za-z_][A-Za-z_0-9-]*|[0-9]+)"
    r"|(?P<op>==|!=|>=|<=|&&|\|\||[{}()[\].,=?:+*/<>-])"
)
_FORBIDDEN_PREFIXES = (
    "AUTH0_",
    "GMI_",
    "AWS_",
    "AZURE_",
    "ARM_",
    "GOOGLE_",
    "GCLOUD_",
    "TF_",
    "TFE_",
    "TFC_",
    "OPENAI_",
    "IGDB_",
    "STEAM_",
    "WIKIDATA_",
)
_FORBIDDEN = {
    "PYTHONHOME",
    "PYTHONPATH",
    "GNUPGHOME",
    "GPG_AGENT_INFO",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "CLOUDSDK_CONFIG",
    "BOTO_CONFIG",
    "NETRC",
    "SSLKEYLOGFILE",
}
_OS_KEYS = ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT")
_POLICY_PROBE = r"""
$ErrorActionPreference = 'Stop'
$p = New-Object -ComObject HNetCfg.FwPolicy2
$r = $p.Rules.Item('codex_sandbox_offline_block_outbound')
$i = [Security.Principal.WindowsIdentity]::GetCurrent()
$w = [Security.Principal.WindowsPrincipal]::new($i)
[pscustomobject]@{
 Account = $i.Name.EndsWith(
   '\CodexSandboxOffline',[StringComparison]::OrdinalIgnoreCase)
 Administrator = $w.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
 SameUser = ($r.LocalUserAuthorizedList -eq ('O:LSD:(A;;CC;;;' + $i.User.Value + ')'))
 Enabled = $r.Enabled
 Direction = $r.Direction
 Action = $r.Action
 Profiles = $r.Profiles
 Protocol = $r.Protocol
 AllPrograms = [string]::IsNullOrEmpty($r.ApplicationName)
 RemoteAddresses = $r.RemoteAddresses
 FirewallProfiles = @($p.FirewallEnabled(1),$p.FirewallEnabled(2),$p.FirewallEnabled(4))
} | ConvertTo-Json -Compress
"""
_REMOTE_RANGES = (
    "0.0.0.0-126.255.255.255,128.0.0.0-255.255.255.255,"
    "::-::,::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff"
)


class ContractError(Exception):
    """A closed, non-sensitive failure classification."""


def _require(condition: bool, check: str) -> None:
    if not condition:
        raise ContractError(check)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read(path: Path, limit: int) -> bytes:
    _require(path.stat().st_size <= limit, "file-size")
    with path.open("rb") as stream:
        result = stream.read(limit + 1)
    _require(len(result) <= limit, "file-size")
    return result


def _path(path: Path, *, directory: bool) -> Path:
    _require(path.is_absolute() and ".." not in path.parts, "absolute-path")
    _require(not str(path).startswith(("\\\\", "//")), "local-path")
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        _require(
            not stat.S_ISLNK(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & 0x400,
            "reparse-path",
        )
    _require(path.is_dir() if directory else path.is_file(), "path-kind")
    return path.resolve(strict=True)


def _inventory(root: Path, expected: set[str]) -> None:
    found: set[str] = set()
    # Every directory is checked before descending, including Windows junctions.
    pending = [root]
    while pending:
        directory = _path(pending.pop(), directory=True)
        for child in directory.iterdir():
            is_directory = stat.S_ISDIR(child.lstat().st_mode)
            _path(child, directory=is_directory)
            if is_directory:
                _require(
                    any(
                        p.startswith(child.relative_to(root).as_posix() + "/")
                        for p in expected
                    ),
                    "extra-directory",
                )
                pending.append(child)
            else:
                found.add(child.relative_to(root).as_posix())
            _require(len(found) <= len(expected), "extra-file")
    _require(found == expected, "file-inventory")


def _tokens(data: bytes) -> tuple[str, ...]:
    _require(len(data) <= 32768 and b"\r" not in data, "source-encoding")
    source = data.decode("utf-8", "strict")
    tokens: list[str] = []
    stack: list[str] = []
    offset = 0
    while offset < len(source):
        _require(not source.startswith("<<", offset), "source-token")
        match = _TOKEN.match(source, offset)
        _require(match is not None, "source-token")
        assert match is not None
        offset = match.end()
        if match.lastgroup in {"space", "comment"}:
            continue
        token = match.group()
        if token in {"{", "(", "["}:
            stack.append(token)
        elif token in {"}", ")", "]"}:
            _require(
                bool(stack) and stack.pop() == {"}": "{", ")": "(", "]": "["}[token],
                "source-block",
            )
        tokens.append(token)
    _require(not stack, "source-block")
    return tuple(tokens)


def _source_digest(data: bytes) -> str:
    return _sha(json.dumps(_tokens(data), separators=(",", ":")).encode("ascii"))


def _sources(root: Path) -> dict[str, bytes]:
    expected = set(_SOURCE_DIGESTS) | {
        "offline/.terraform.lock.hcl",
        "offline/README.md",
    }
    _inventory(root, expected)
    result = {name: _read(root / name, 32768) for name in expected}
    for name, digest in _SOURCE_DIGESTS.items():
        _require(_source_digest(result[name]) == digest, "source-shape")
    _require(_sha(result["offline/.terraform.lock.hcl"]) == _LOCK_HASH, "lock-identity")
    return result


def _profile(value: Mapping[str, object]) -> Auth0ProviderProfileConfiguration:
    _require(set(value) == set(_PROFILE), "profile-keys")
    _require(all(type(v) is str for v in value.values()), "profile-types")
    _require(dict(value) == _PROFILE, "synthetic-profile")
    return Auth0ProviderProfileConfiguration(**_PROFILE)


def _artifact(value: bytes) -> None:
    expected = render_auth0_post_login_action(profile=_profile(_PROFILE))
    _require(type(value) is bytes and value == expected, "complete-artifact")
    _require(1 <= len(value) <= 65536, "artifact-bytes")


def _environment_keys(keys: Sequence[str]) -> None:
    # Values are deliberately neither retrieved nor included in any diagnostic.
    for key in keys:
        upper = key.upper()
        _require(
            upper not in _FORBIDDEN
            and not upper.startswith(_FORBIDDEN_PREFIXES)
            and not any(
                word in upper for word in ("CREDENTIAL", "PASSWORD", "SECRET", "TOKEN")
            ),
            "incoming-authority",
        )


def _system_directory() -> Path:
    if sys.platform != "win32":
        raise ContractError("unsupported-isolation")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetSystemDirectoryW.argtypes = (ctypes.c_wchar_p, ctypes.c_uint32)
    kernel.GetSystemDirectoryW.restype = ctypes.c_uint32
    buffer = ctypes.create_unicode_buffer(32768)
    size = int(kernel.GetSystemDirectoryW(buffer, len(buffer)))
    _require(0 < size < len(buffer), "system-directory")
    return Path(buffer.value)


def _minimal_environment(home: Path) -> dict[str, str]:
    result = {key: os.environ[key] for key in _OS_KEYS if key in os.environ}
    _require("SystemRoot" in result, "windows-environment")
    system = _system_directory()
    _require(
        result["SystemRoot"].rstrip("\\/").casefold() == str(system.parent).casefold(),
        "system-directory",
    )
    result["PATH"] = str(system)
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        result[key] = str(home)
    result["CHECKPOINT_DISABLE"] = "1"
    return result


def _kernel_isolation() -> None:
    if sys.platform != "win32":
        raise ContractError("unsupported-isolation")
    _require(struct.calcsize("P") == 8, "unsupported-isolation")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    process = kernel.GetCurrentProcess()
    token = ctypes.c_void_p()
    advapi.OpenProcessToken.argtypes = (
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_void_p),
    )
    _require(
        bool(advapi.OpenProcessToken(process, 8, ctypes.byref(token))), "token-read"
    )
    try:
        advapi.IsTokenRestricted.argtypes = (ctypes.c_void_p,)
        _require(bool(advapi.IsTokenRestricted(token)), "restricted-token")
        in_job = ctypes.c_int()
        kernel.IsProcessInJob.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int),
        )
        _require(
            bool(kernel.IsProcessInJob(process, None, ctypes.byref(in_job)))
            and bool(in_job.value),
            "official-job",
        )
    finally:
        kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel.CloseHandle(token)


@dataclass(frozen=True)
class _Command:
    name: str
    args: tuple[str, ...]
    seconds: float
    stdout_limit: int = 1024 * 1024


def _commands() -> tuple[_Command, ...]:
    return (
        _Command("version", ("version",), 30),
        _Command(
            "fmt",
            (
                "fmt",
                "-check",
                "main.tf",
                "../modules/post_login_action/main.tf",
                "tests/offline.tftest.hcl",
            ),
            30,
        ),
        _Command(
            "init",
            ("init", "-backend=false", "-input=false", "-lockfile=readonly"),
            180,
        ),
        _Command("validate", ("validate", "-no-color"), 180),
        _Command("schema", ("providers", "schema", "-json"), 180, 16 * 1024 * 1024),
        _Command(
            "test", ("test", "-filter=tests\\offline.tftest.hcl", "-no-color"), 300
        ),
    )


class _OwnedProcess:
    """One suspended Windows child assigned to its own Job before it can execute."""

    def __init__(
        self,
        exe: Path,
        args: tuple[str, ...],
        cwd: Path,
        env: dict[str, str],
        out: BinaryIO,
        err: BinaryIO,
    ) -> None:
        if sys.platform != "win32":
            raise ContractError("unsupported-isolation")
        import msvcrt

        api = importlib.import_module("_winapi")
        self._api = api
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        k = self._kernel
        k.CreateJobObjectW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p)
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.SetInformationJobObject.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_uint32,
        )
        k.AssignProcessToJobObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        k.TerminateJobObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        k.QueryInformationJobObject.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
        )
        k.ResumeThread.argtypes = (ctypes.c_void_p,)
        k.ResumeThread.restype = ctypes.c_uint32
        k.CloseHandle.argtypes = (ctypes.c_void_p,)
        self._job = k.CreateJobObjectW(None, None)
        _require(bool(self._job), "child-job")
        self._process = 0
        try:
            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on this admitted 64-bit host.
            limits = ctypes.create_string_buffer(144)
            struct.pack_into("<I", limits, 16, 0x2000)  # KILL_ON_JOB_CLOSE
            _require(
                bool(k.SetInformationJobObject(self._job, 9, limits, 144)), "child-job"
            )
            with open(os.devnull, "rb") as inp:
                handles = [msvcrt.get_osfhandle(f.fileno()) for f in (inp, out, err)]
                startup = subprocess.STARTUPINFO()
                startup.dwFlags = 0x100  # STARTF_USESTDHANDLES
                startup.hStdInput, startup.hStdOutput, startup.hStdError = handles
                startup.lpAttributeList = {"handle_list": handles}
                for handle in handles:
                    os.set_handle_inheritable(handle, True)
                try:
                    process, thread, _, _ = api.CreateProcess(
                        str(exe),
                        subprocess.list2cmdline([str(exe), *args]),
                        None,
                        None,
                        True,
                        0x08000404,
                        env,
                        str(cwd),
                        startup,
                    )
                finally:
                    for handle in handles:
                        os.set_handle_inheritable(handle, False)
            self._process = int(process)
            try:
                _require(
                    bool(k.AssignProcessToJobObject(self._job, process)), "child-job"
                )
                _require(k.ResumeThread(thread) != 0xFFFFFFFF, "child-resume")
            finally:
                api.CloseHandle(thread)
        except BaseException:
            if self._process:
                api.TerminateProcess(self._process, 1)
                api.WaitForSingleObject(self._process, 5000)
                api.CloseHandle(self._process)
                self._process = 0
            k.CloseHandle(self._job)
            raise

    def poll(self) -> int | None:
        if sys.platform != "win32":
            raise ContractError("unsupported-isolation")
        if self._api.WaitForSingleObject(self._process, 0) == 258:
            return None
        return int(self._api.GetExitCodeProcess(self._process))

    def close(self) -> None:
        if sys.platform != "win32":
            raise ContractError("unsupported-isolation")
        try:
            _require(
                bool(self._kernel.TerminateJobObject(self._job, 1)), "child-terminate"
            )
            _require(
                self._api.WaitForSingleObject(self._process, 5000) == 0, "child-reap"
            )
            deadline = time.monotonic() + 5
            accounting = ctypes.create_string_buffer(48)
            while True:
                _require(
                    bool(
                        self._kernel.QueryInformationJobObject(
                            self._job, 1, accounting, 48, None
                        )
                    ),
                    "plugin-reap",
                )
                if struct.unpack_from("<I", accounting, 40)[0] == 0:
                    break
                _require(time.monotonic() < deadline, "plugin-reap")
                time.sleep(0.01)
        finally:
            self._api.CloseHandle(self._process)
            self._kernel.CloseHandle(self._job)


def _run(
    exe: Path, command: _Command, cwd: Path, env: dict[str, str], logs: Path
) -> bytes:
    out_path = logs / (command.name + ".stdout")
    err_path = logs / (command.name + ".stderr")
    with out_path.open("xb") as out, err_path.open("xb") as err:
        child = _OwnedProcess(exe, command.args, cwd, env, out, err)
        try:
            deadline = time.monotonic() + command.seconds
            while True:
                _require(
                    out_path.stat().st_size <= command.stdout_limit
                    and err_path.stat().st_size <= 512 * 1024,
                    command.name + "-overflow",
                )
                code = child.poll()
                if code is not None:
                    _require(code == 0, command.name + "-exit")
                    break
                _require(time.monotonic() < deadline, command.name + "-timeout")
                time.sleep(0.01)
        finally:
            # Terminate/reap the whole owned Job even after the main child exits.
            child.close()
    _require(
        out_path.stat().st_size <= command.stdout_limit
        and err_path.stat().st_size <= 512 * 1024,
        command.name + "-overflow",
    )
    return _read(out_path, command.stdout_limit)


def _policy_isolation(home: Path, env: dict[str, str]) -> None:
    exe = _path(
        _system_directory() / "WindowsPowerShell" / "v1.0" / "powershell.exe",
        directory=False,
    )
    command = _Command(
        "isolation",
        ("-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _POLICY_PROBE),
        30,
        8192,
    )
    result = json.loads(_run(exe, command, home, env, home))
    _require(
        result
        == {
            "Account": True,
            "Administrator": False,
            "SameUser": True,
            "Enabled": True,
            "Direction": 2,
            "Action": 0,
            "Profiles": 2147483647,
            "Protocol": 256,
            "AllPrograms": True,
            "RemoteAddresses": _REMOTE_RANGES,
            "FirewallProfiles": [True, True, True],
        },
        "offline-firewall",
    )


def _mirror(root: Path, lock: bytes, requested_hash: str) -> None:
    relative = "registry.terraform.io/auth0/auth0/"
    names = {
        relative + f"terraform-provider-auth0_{_PROVIDER}_{p}.zip" for p in _ARCHIVES
    }
    _inventory(root, names)
    for platform, (archive_hash, h1, executable_hash, executable) in _ARCHIVES.items():
        path = root / relative / f"terraform-provider-auth0_{_PROVIDER}_{platform}.zip"
        archive = _read(path, 32 * 1024 * 1024)
        _require(
            _sha(archive) == archive_hash
            and ('"zh:' + archive_hash + '"').encode() in lock
            and ('"h1:' + h1 + '"').encode() in lock,
            "mirror-lock",
        )
        with zipfile.ZipFile(path) as package:
            _require(
                set(package.namelist())
                == {executable, "LICENSE", "README.md", "CHANGELOG.md"}
                and len(package.infolist()) == 4,
                "package-layout",
            )
            lines = []
            for member in sorted(package.infolist(), key=lambda item: item.filename):
                _require(
                    member.file_size <= 64 * 1024 * 1024
                    and not stat.S_ISLNK(member.external_attr >> 16),
                    "package-member",
                )
                data = package.read(member)
                digest = _sha(data)
                lines.append(digest + "  " + member.filename + "\n")
                if member.filename == executable:
                    _require(digest == executable_hash, "provider-identity")
            _require(
                base64.b64encode(
                    hashlib.sha256("".join(lines).encode()).digest()
                ).decode()
                == h1,
                "package-h1",
            )
    _require(requested_hash == _PROVIDER_HASH, "provider-identity")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ContractError("cli-arguments")


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    if list(argv) != ["--help"]:
        expected = {
            "--mode",
            "--terraform-executable",
            "--provider-mirror",
            "--scratch-root",
            "--engine-sha256",
            "--provider-sha256",
        }
        _require(len(argv) == 12 and set(argv[::2]) == expected, "cli-arguments")
    parser = _Parser(
        description="Verify the fixed G17Y offline Action contract.",
        allow_abbrev=False,
    )
    parser.add_argument("--mode", choices=("offline",), required=True)
    for name in (
        "terraform-executable",
        "provider-mirror",
        "scratch-root",
        "engine-sha256",
        "provider-sha256",
    ):
        parser.add_argument("--" + name, required=True)
    return parser.parse_args(argv)


def _check_schema(data: bytes) -> None:
    schema = json.loads(data)
    _require(schema.get("format_version") == "1.0", "schema-format")
    providers = schema.get("provider_schemas", {})
    _require(set(providers) == {_ADDRESS}, "schema-provider")
    selected = providers[_ADDRESS]
    attributes = selected["provider"]["block"]["attributes"]
    _require(
        {"domain", "debug", "cli_login", "dynamic_credentials"} <= set(attributes),
        "schema-provider-fields",
    )
    action = selected["resource_schemas"]["auth0_action"]["block"]
    _require(
        {"name", "runtime", "code", "deploy"} <= set(action["attributes"])
        and "supported_triggers" in action["block_types"],
        "schema-action",
    )


def _execute(options: argparse.Namespace) -> dict[str, object]:
    _require(_PROVIDER != "1.56.0", "native-provider-archived")
    _environment_keys(tuple(os.environ))
    _require(options.mode == "offline", "mode")
    for digest in (options.engine_sha256, options.provider_sha256):
        _require(re.fullmatch("[0-9a-f]{64}", digest) is not None, "hash-shape")
    exe = _path(Path(options.terraform_executable), directory=False)
    mirror = _path(Path(options.provider_mirror), directory=True)
    scratch = _path(Path(options.scratch_root), directory=True)
    _require(
        not scratch.is_relative_to(_REPO) and not _REPO.is_relative_to(scratch),
        "external-scratch",
    )
    _require(not any(scratch.iterdir()), "fresh-scratch")
    _require(
        options.engine_sha256 == _ENGINE_HASH
        and _sha(_read(exe, 192 * 1024 * 1024)) == _ENGINE_HASH,
        "engine-identity",
    )
    sources = _sources(_SOURCE)
    _mirror(mirror, sources["offline/.terraform.lock.hcl"], options.provider_sha256)
    _require(
        _sha(_read(_BACKEND / "tools/auth0_post_login_action.py", 16384))
        == _RENDERER_HASH
        and _sha(_read(_BACKEND / "tools/auth0_post_login_action.cjs", 65536))
        == _BODY_HASH,
        "renderer-identity",
    )
    artifact = render_auth0_post_login_action(profile=_profile(_PROFILE))
    _artifact(artifact)
    _kernel_isolation()
    home = scratch / ("g17y-" + uuid.uuid4().hex)
    home.mkdir()
    environment = _minimal_environment(home)
    _policy_isolation(home, environment)
    # No Terraform or plugin has started before every admission check above.
    snapshot = home / "auth0"
    for name, data in sources.items():
        target = snapshot / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        _require(_read(target, 32768) == data, "snapshot-identity")
    artifact_path = home / "post-login.cjs"
    artifact_path.write_bytes(artifact)
    _artifact(_read(artifact_path, 65536))
    cli = home / "terraform.rc"
    cli.write_text(
        "disable_checkpoint = true\nprovider_installation {\n  filesystem_mirror {\n"
        f"    path = {json.dumps(mirror.as_posix())}\n"
        f'    include = ["{_ADDRESS}"]\n  }}\n}}\n',
        encoding="utf-8",
        newline="\n",
    )
    environment.update(
        {
            "TF_DATA_DIR": str(home / "data"),
            "TF_CLI_CONFIG_FILE": str(cli),
            "TF_INPUT": "0",
            "TF_IN_AUTOMATION": "1",
            "TF_VAR_execution_mode": "offline",
            "TF_VAR_profile": json.dumps(_PROFILE, separators=(",", ":")),
            "TF_VAR_artifact_path": artifact_path.as_posix(),
            "TF_VAR_artifact_sha256": _sha(artifact),
            "TF_VAR_artifact_byte_count": str(len(artifact)),
        }
    )
    checks = [
        "incoming-authority",
        "source-shape",
        "integrity",
        "isolation",
        "artifact",
    ]
    cwd = snapshot / "offline"
    for command in _commands():
        # Detect replacement of reviewed inputs between the fixed commands.
        _inventory(snapshot, set(sources))
        for name, data in sources.items():
            _require(_read(snapshot / name, 32768) == data, "snapshot-identity")
        _artifact(_read(artifact_path, 65536))
        if command.name in {"validate", "schema", "test"}:
            plugin = home / (
                "data/providers/registry.terraform.io/auth0/auth0/1.56.0/windows_amd64/"
                + _ARCHIVES["windows_amd64"][3]
            )
            _path(plugin, directory=False)
            _require(
                _sha(_read(plugin, 64 * 1024 * 1024)) == _PROVIDER_HASH,
                "installed-provider-identity",
            )
        _require(_sha(_read(exe, 192 * 1024 * 1024)) == _ENGINE_HASH, "engine-identity")
        _require(
            _read(cwd / ".terraform.lock.hcl", 32768)
            == sources["offline/.terraform.lock.hcl"],
            "readonly-lock",
        )
        result = _run(exe, command, cwd, environment, home)
        if command.name == "version":
            _require(
                result.startswith(b"Terraform v1.15.9\n")
                and b"on windows_amd64" in result,
                "engine-version",
            )
        elif command.name == "schema":
            _check_schema(result)
        elif command.name == "test":
            _require(
                b"Success! 6 passed, 0 failed." in result and b"... skip" not in result,
                "native-mock-results",
            )
        elif command.name == "init":
            installed = (
                home
                / "data/providers/registry.terraform.io"
                / "auth0/auth0/1.56.0/windows_amd64"
            )
            plugin = _path(installed / _ARCHIVES["windows_amd64"][3], directory=False)
            _require(
                _sha(_read(plugin, 64 * 1024 * 1024)) == _PROVIDER_HASH,
                "installed-provider-identity",
            )
        checks.append(command.name)
    _require(
        _read(cwd / ".terraform.lock.hcl", 32768)
        == sources["offline/.terraform.lock.hcl"],
        "readonly-lock",
    )
    _require(
        not any(cwd.glob("*.tfstate*"))
        and not any(cwd.glob("*.tfplan"))
        and not any(cwd.glob("crash*")),
        "unexpected-state",
    )
    return {
        "outcome": "passed",
        "engine": _ENGINE,
        "provider": _PROVIDER,
        "platform": "windows_amd64",
        "artifact_sha256": _sha(artifact),
        "artifact_byte_count": len(artifact),
        "checks": checks,
        "native_mock_runs": 6,
        "real_secret_exclusion": "not performed",
        "actual_resources": 0,
    }


def main(argv: Sequence[str] | None = None) -> int:
    try:
        options = _parse(sys.argv[1:] if argv is None else argv)
        summary = _execute(options)
    except ContractError as exc:
        print(json.dumps({"outcome": "failed", "check": str(exc)}))
        return 1
    except Exception:
        # Never echo raw provider diagnostics, environment values, or private paths.
        print(
            json.dumps({"outcome": "failed", "check": "unexpected-verification-error"})
        )
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

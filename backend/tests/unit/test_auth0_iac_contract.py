"""G17Y admission, source, artifact, process and evidence tests; no tool acquisition."""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path
from typing import BinaryIO

import pytest

from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration as Profile,
)
from tools import verify_auth0_iac_contract as v
from tools.auth0_post_login_action import render_auth0_post_login_action as render

_SENTINEL = "private-sentinel-never-publish"


@pytest.fixture
def windows_directory_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Pure admission/policy tests need a directory identity, not native Win32 I/O.
    # Windows retains the real API boundary; Linux supplies only this fixture.
    if sys.platform != "win32":
        system_root = tmp_path / "windows"
        powershell = system_root / "System32" / "WindowsPowerShell" / "v1.0"
        powershell.mkdir(parents=True)
        (powershell / "powershell.exe").write_bytes(b"synthetic-never-executed")
        monkeypatch.setenv("SystemRoot", str(system_root))
        monkeypatch.setattr(v, "_system_directory", lambda: system_root / "System32")


def _argv(tmp_path: Path) -> list[str]:
    return [
        "--mode",
        "offline",
        "--terraform-executable",
        str(tmp_path / "terraform.exe"),
        "--provider-mirror",
        str(tmp_path / "mirror"),
        "--scratch-root",
        str(tmp_path / "scratch"),
        "--engine-sha256",
        v._ENGINE_HASH,
        "--provider-sha256",
        v._PROVIDER_HASH,
    ]


@pytest.mark.parametrize(
    "change", ["mode", "extra", "missing", "duplicate", "abbreviated"]
)
def test_exact_cli(
    change: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _argv(tmp_path)
    if change == "mode":
        argv[1] = _SENTINEL
    elif change == "extra":
        argv += ["--command", _SENTINEL]
    elif change == "missing":
        argv = argv[:-2]
    elif change == "duplicate":
        argv[2] = "--mode"
    else:
        argv[0] = "--mo"
    assert v.main(argv) == 1
    result = capsys.readouterr()
    assert json.loads(result.out)["check"] == "cli-arguments"
    assert _SENTINEL not in result.out + result.err


def test_archived_native_provider_stops_before_io(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*_args: object) -> None:
        pytest.fail("Archived provider reached file or process admission")

    monkeypatch.setattr(v, "_path", forbidden)
    monkeypatch.setattr(v, "_run", forbidden)
    assert v.main(_argv(tmp_path)) == 1
    assert json.loads(capsys.readouterr().out)["check"] == "native-provider-archived"
    assert not list(tmp_path.iterdir())


def test_cli_accepts_only_declared_fields(tmp_path: Path) -> None:
    argv = _argv(tmp_path)
    parsed = v._parse(argv)
    assert set(vars(parsed)) == {
        "mode",
        "terraform_executable",
        "provider_mirror",
        "scratch_root",
        "engine_sha256",
        "provider_sha256",
    }


@pytest.mark.parametrize(
    "key",
    [
        "AUTH0_DOMAIN",
        "auth0_client_secret",
        "AWS_PROFILE",
        "AZURE_CONFIG_DIR",
        "ARM_TENANT_ID",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "TF_VAR_profile",
        "TF_CLI_ARGS_test",
        "TF_REATTACH_PROVIDERS",
        "TF_LOG",
        "TF_LOG_PATH",
        "TF_CLI_CONFIG_FILE",
        "TF_PLUGIN_CACHE_DIR",
        "TFE_TOKEN",
        "GNUPGHOME",
        "GPG_AGENT_INFO",
        "OPENAI_API_KEY",
        "GMI_IGDB_CLIENT_SECRET",
        "HTTP_PROXY",
    ],
)
@pytest.mark.parametrize("value", ["", _SENTINEL])
def test_incoming_key_presence_even_empty(
    key: str,
    value: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(v.ContractError, match="^incoming-authority$"):
        v._environment_keys(tuple(os.environ))


def test_minimal_environment_owns_home_and_drops_unrelated_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    windows_directory_boundary: None,
) -> None:
    monkeypatch.setenv("UNRELATED_PRIVATE_VALUE", _SENTINEL)
    child = v._minimal_environment(tmp_path)
    assert set(child) == {
        *[key for key in v._OS_KEYS if key in os.environ],
        "PATH",
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "TEMP",
        "TMP",
        "CHECKPOINT_DISABLE",
    }
    assert all(
        child[key] == str(tmp_path)
        for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP")
    )
    assert _SENTINEL not in json.dumps(child)


def test_fixed_profile_and_artifact() -> None:
    profile = v._profile(v._PROFILE)
    assert type(profile) is Profile
    artifact = render(profile=profile)
    v._artifact(artifact)
    assert len(artifact) == 3476
    assert (
        v._sha(artifact)
        == "4e2e7f806f8e06ce26e3ca4aa6bde1bba32a56b3c99c19b231562ff8042d94d6"
    )


@pytest.mark.parametrize("change", ["extra", "missing", "type", "other-fixture"])
def test_profile_rejected_before_object_conversion(change: str) -> None:
    values: dict[str, object] = dict(v._PROFILE)
    if change == "extra":
        values["secret"] = _SENTINEL
    elif change == "missing":
        del values["connection_id"]
    elif change == "type":
        values["connection_id"] = 12
    else:
        values["client_identity"] = "another-synthetic-client"
    with pytest.raises(v.ContractError, match="profile"):
        v._profile(values)


@pytest.mark.parametrize("change", ["body", "byte", "truncated", "other-fixture"])
def test_complete_artifact_ownership(change: str) -> None:
    good = render(profile=v._profile(v._PROFILE))
    if change == "body":
        bad = (v._BACKEND / "tools/auth0_post_login_action.cjs").read_bytes()
    elif change == "byte":
        bad = good.replace(b"node22", b"node20")
    elif change == "truncated":
        bad = good[:-1]
    else:
        profile = Profile(
            "other-client",
            "con_other",
            "Other-Database",
            "https://other.example/claims/auth0-session-attestation",
        )
        bad = render(profile=profile)
    with pytest.raises(v.ContractError, match="complete-artifact"):
        v._artifact(bad)


def test_lexer_preserves_strings_and_balances_blocks() -> None:
    first = b'block "x" { value = "https://x/#not-a-comment" }'
    second = (
        b'/* pre */ block "x" { # line\n value="https://x/#not-a-comment" } // tail\n'
    )
    assert v._tokens(first) == v._tokens(second)
    assert '"https://x/#not-a-comment"' in v._tokens(first)
    for bad in (b"x {]", b'x="unterminated', b"x = <<EOF\ntext\nEOF", b"x {\r\n}"):
        with pytest.raises(v.ContractError):
            v._tokens(bad)


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        (
            "offline/main.tf",
            b'domain              = "gmi-offline.invalid"',
            b'domain = "real.example"',
        ),
        (
            "offline/main.tf",
            b'"../modules/post_login_action"',
            b'"https://remote.example/module"',
        ),
        ("modules/post_login_action/main.tf", b"deploy  = false", b"deploy  = true"),
        ("modules/post_login_action/main.tf", b'"node22"', b'"node20"'),
        (
            "modules/post_login_action/main.tf",
            b'"post-login"',
            b'"credentials-exchange"',
        ),
        (
            "modules/post_login_action/main.tf",
            b"code    = file(var.artifact_path)",
            b'code = "body-only"',
        ),
        ("offline/tests/offline.tftest.hcl", b"command = plan", b"command = apply"),
        (
            "offline/tests/offline.tftest.hcl",
            b"auth0 = auth0.offline",
            b"auth0 = auth0",
        ),
    ],
)
def test_forbidden_wiring_changes(name: str, old: bytes, new: bytes) -> None:
    original = (v._SOURCE / name).read_bytes()
    assert old in original
    assert v._source_digest(original.replace(old, new, 1)) != v._SOURCE_DIGESTS[name]


@pytest.mark.parametrize(
    "extra",
    [
        b'\ndata "http" "live" {}\n',
        b'\nresource "auth0_trigger_actions" "binding" {}\n',
        b'\nprovider "auth0" { client_secret = "sentinel" }\n',
        b'\nresource "auth0_action" "extra" { secrets { name = "x" value = "y" } }\n',
        (
            b'\nresource "auth0_action" "extra" {'
            b' dependencies { name = "x" version = "1" } }\n'
        ),
        (
            b'\nresource "null_resource" "x" {'
            b' provisioner "local-exec" { command = "x" } }\n'
        ),
        b'\nrun "unmocked" { command = plan }\n',
        b"\noverride_module { target = module.post_login_action }\n",
    ],
)
def test_additional_execution_shapes_are_rejected(extra: bytes) -> None:
    name = "offline/main.tf"
    assert (
        v._source_digest((v._SOURCE / name).read_bytes() + extra)
        != v._SOURCE_DIGESTS[name]
    )


@pytest.mark.parametrize(
    "extra",
    [
        "override.tf",
        "terraform.tfvars",
        "extra.auto.tfvars",
        "main.tf.json",
        "extra.tftest.hcl",
        "nested/extra.tf",
    ],
)
def test_extra_file_inventory(extra: str, tmp_path: Path) -> None:
    (tmp_path / "main.tf").write_text("terraform {}\n")
    target = tmp_path / extra
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("forbidden")
    with pytest.raises(v.ContractError):
        v._inventory(tmp_path, {"main.tf"})


def test_paths_are_absolute_owned_and_bounded(tmp_path: Path) -> None:
    with pytest.raises(v.ContractError, match="absolute-path"):
        v._path(Path("relative"), directory=True)
    with pytest.raises(v.ContractError, match="absolute-path"):
        v._path(tmp_path / "..", directory=True)
    file = tmp_path / "file"
    file.write_bytes(b"12345")
    with pytest.raises(v.ContractError, match="path-kind"):
        v._path(file, directory=True)
    with pytest.raises(v.ContractError, match="file-size"):
        v._read(file, 4)


def test_current_sources_are_exact() -> None:
    assert set(v._sources(v._SOURCE)) == {
        "offline/main.tf",
        "offline/.terraform.lock.hcl",
        "offline/README.md",
        "offline/tests/offline.tftest.hcl",
        "modules/post_login_action/main.tf",
    }


def test_import_has_no_execution_side_effects() -> None:
    tree = ast.parse(Path(v.__file__).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            pytest.fail("Unexpected module-level execution")
    assert ast.get_docstring(tree) is not None


@pytest.mark.parametrize(
    ("result", "size", "limit", "seconds", "expected"),
    [
        (0, 7, 16, 30.0, None),
        (2, 7, 16, 30.0, "version-exit"),
        (None, 7, 16, -1.0, "version-timeout"),
        (None, 17, 16, 30.0, "version-overflow"),
    ],
)
def test_process_partial_output_limits_and_reap(
    result: int | None,
    size: int,
    limit: int,
    seconds: float,
    expected: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []

    class Fake:
        def __init__(
            self,
            exe: Path,
            args: tuple[str, ...],
            cwd: Path,
            env: dict[str, str],
            out: BinaryIO,
            err: BinaryIO,
        ) -> None:
            calls.append((exe, args, cwd, env))
            out.write(b"x" * size)
            out.flush()
            err.write(_SENTINEL.encode())
            err.flush()

        def poll(self) -> int | None:
            return result

        def close(self) -> None:
            calls.append("reaped-all-owned-descendants")

    monkeypatch.setattr(v, "_OwnedProcess", Fake)
    command = v._Command("version", ("version",), seconds, limit)
    if expected:
        with pytest.raises(v.ContractError, match="^" + expected + "$"):
            v._run(
                tmp_path / "engine", command, tmp_path, {"test": "synthetic"}, tmp_path
            )
    else:
        assert (
            v._run(
                tmp_path / "engine", command, tmp_path, {"test": "synthetic"}, tmp_path
            )
            == b"x" * size
        )
    assert calls == [
        (tmp_path / "engine", ("version",), tmp_path, {"test": "synthetic"}),
        "reaped-all-owned-descendants",
    ]


@pytest.fixture
def admitted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    windows_directory_boundary: None,
) -> argparse.Namespace:
    for key in tuple(os.environ):
        try:
            v._environment_keys((key,))
        except v.ContractError:
            monkeypatch.delenv(key)
    exe = tmp_path / "terraform.exe"
    exe.write_bytes(b"synthetic-engine")
    monkeypatch.setattr(v, "_PROVIDER", "synthetic")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "scratch").mkdir()
    monkeypatch.setattr(v, "_ENGINE_HASH", v._sha(exe.read_bytes()))
    monkeypatch.setattr(v, "_PROVIDER_HASH", v._sha(b"synthetic-provider"))
    monkeypatch.setattr(v, "_mirror", lambda *args: None)
    return v._parse(_argv(tmp_path))


@pytest.mark.parametrize("gate", ["kernel", "policy"])
def test_missing_isolation_means_zero_terraform(
    gate: str,
    admitted: argparse.Namespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    starts: list[str] = []

    def fail(*args: object) -> None:
        raise v.ContractError("missing-isolation")

    monkeypatch.setattr(
        v, "_kernel_isolation", fail if gate == "kernel" else lambda: None
    )
    monkeypatch.setattr(v, "_policy_isolation", fail)
    monkeypatch.setattr(v, "_run", lambda *args: starts.append("forbidden"))
    with pytest.raises(v.ContractError, match="missing-isolation"):
        v._execute(admitted)
    assert starts == []


@pytest.mark.parametrize("digest", ["A" * 64, "0" * 63, "no", "0" * 64])
def test_bad_engine_hash_zero_children(
    digest: str,
    admitted: argparse.Namespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admitted.engine_sha256 = digest

    def forbidden(*args: object) -> None:
        pytest.fail("Invalid identity started a child")

    monkeypatch.setattr(v, "_run", forbidden)
    with pytest.raises(v.ContractError, match="hash-shape|engine-identity"):
        v._execute(admitted)


def _schema() -> bytes:
    return json.dumps(
        {
            "format_version": "1.0",
            "provider_schemas": {
                v._ADDRESS: {
                    "provider": {
                        "block": {
                            "attributes": {
                                key: {}
                                for key in (
                                    "domain",
                                    "debug",
                                    "cli_login",
                                    "dynamic_credentials",
                                )
                            }
                        }
                    },
                    "resource_schemas": {
                        "auth0_action": {
                            "block": {
                                "attributes": {
                                    key: {}
                                    for key in ("name", "runtime", "code", "deploy")
                                },
                                "block_types": {"supported_triggers": {}},
                            }
                        }
                    },
                }
            },
        }
    ).encode()


@pytest.mark.parametrize(
    "test_output",
    [
        b"Success! 6 passed, 0 failed.",
        b"Success! 0 passed, 0 failed.",
    ],
)
def test_success_requires_every_check_and_exact_mock_count(
    test_output: bytes,
    admitted: argparse.Namespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(v, "_kernel_isolation", lambda: None)
    monkeypatch.setattr(v, "_policy_isolation", lambda *args: None)

    def run(
        exe: Path, command: v._Command, cwd: Path, env: dict[str, str], logs: Path
    ) -> bytes:
        calls.append(command.name)
        assert exe == Path(admitted.terraform_executable)
        assert cwd == logs / "auth0/offline"
        assert env["TF_INPUT"] == "0"
        assert env["TF_VAR_execution_mode"] == "offline"
        assert json.loads(env["TF_VAR_profile"]) == v._PROFILE
        assert set(key for key in env if key.startswith("TF_VAR_")) == {
            "TF_VAR_execution_mode",
            "TF_VAR_profile",
            "TF_VAR_artifact_path",
            "TF_VAR_artifact_sha256",
            "TF_VAR_artifact_byte_count",
        }
        config = Path(env["TF_CLI_CONFIG_FILE"]).read_text()
        assert "filesystem_mirror" in config
        assert not any(
            word in config for word in ("direct", "dev_overrides", "credentials")
        )
        if command.name == "init":
            plugin = Path(env["TF_DATA_DIR"]) / (
                "providers/registry.terraform.io/auth0/auth0/1.56.0/windows_amd64/"
                + v._ARCHIVES["windows_amd64"][3]
            )
            plugin.parent.mkdir(parents=True)
            plugin.write_bytes(b"synthetic-provider")
        return {
            "version": b"Terraform v1.15.9\non windows_amd64\n",
            "schema": _schema(),
            "test": test_output,
        }.get(command.name, b"")

    monkeypatch.setattr(v, "_run", run)
    if b"0 passed" in test_output:
        with pytest.raises(v.ContractError, match="native-mock-results"):
            v._execute(admitted)
    else:
        summary = v._execute(admitted)
        assert summary["outcome"] == "passed"
        assert summary["actual_resources"] == 0
        assert summary["native_mock_runs"] == 6
        assert summary["real_secret_exclusion"] == "not performed"
        assert _SENTINEL not in json.dumps(summary)
    assert calls == ["version", "fmt", "init", "validate", "schema", "test"]
    assert [command.seconds for command in v._commands()] == [
        30,
        30,
        180,
        180,
        180,
        300,
    ]
    assert v._commands()[-1].args == (
        "test",
        "-filter=tests\\offline.tftest.hcl",
        "-no-color",
    )


def test_unknown_failure_is_redacted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail(_options: argparse.Namespace) -> dict[str, object]:
        raise OSError(_SENTINEL)

    monkeypatch.setattr(v, "_execute", fail)
    assert v.main(_argv(tmp_path)) == 1
    result = capsys.readouterr()
    assert _SENTINEL not in result.out + result.err
    assert json.loads(result.out)["check"] == "unexpected-verification-error"


@pytest.mark.parametrize("defect", ["archive", "h1", "executable", "extra", "cli"])
def test_mirror_rejects_package_lock_and_binary_mismatch(
    defect: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import base64
    import hashlib
    import zipfile

    leaf = tmp_path / "registry.terraform.io/auth0/auth0"
    leaf.mkdir(parents=True)
    archive = leaf / "terraform-provider-auth0_1.56.0_windows_amd64.zip"
    members = {
        "LICENSE": b"synthetic license",
        "README.md": b"synthetic readme",
        "CHANGELOG.md": b"synthetic changes",
        "terraform-provider-auth0_v1.56.0.exe": b"synthetic executable",
    }
    with zipfile.ZipFile(archive, "w") as package:
        for name, data in members.items():
            package.writestr(name, data)
    archive_hash = v._sha(archive.read_bytes())
    digest_lines = "".join(
        v._sha(data) + "  " + name + "\n" for name, data in sorted(members.items())
    )
    h1 = base64.b64encode(hashlib.sha256(digest_lines.encode()).digest()).decode()
    executable_hash = v._sha(members["terraform-provider-auth0_v1.56.0.exe"])
    selected_hash = "0" * 64 if defect == "archive" else archive_hash
    selected_h1 = "x" * 44 if defect == "h1" else h1
    selected_exe = "0" * 64 if defect == "executable" else executable_hash
    monkeypatch.setattr(
        v,
        "_ARCHIVES",
        {
            "windows_amd64": (
                selected_hash,
                selected_h1,
                selected_exe,
                "terraform-provider-auth0_v1.56.0.exe",
            ),
        },
    )
    monkeypatch.setattr(v, "_PROVIDER_HASH", executable_hash)
    lock = (f'"zh:{archive_hash}"\n"h1:{h1}"').encode()
    if defect == "extra":
        (leaf / "unreviewed.zip").write_bytes(b"unreviewed")
    cli_hash = "0" * 64 if defect == "cli" else executable_hash
    with pytest.raises(v.ContractError):
        v._mirror(tmp_path, lock, cli_hash)


@pytest.mark.parametrize(
    "field",
    [
        "Account",
        "SameUser",
        "Enabled",
        "AllPrograms",
        "FirewallProfiles",
    ],
)
def test_effective_policy_is_required(
    field: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    windows_directory_boundary: None,
) -> None:
    values: dict[str, object] = {
        "Account": True,
        "Administrator": False,
        "SameUser": True,
        "Enabled": True,
        "Direction": 2,
        "Action": 0,
        "Profiles": 2147483647,
        "Protocol": 256,
        "AllPrograms": True,
        "RemoteAddresses": v._REMOTE_RANGES,
        "FirewallProfiles": [True, True, True],
    }
    values[field] = False
    monkeypatch.setattr(v, "_run", lambda *args: json.dumps(values).encode())
    with pytest.raises(v.ContractError, match="offline-firewall"):
        v._policy_isolation(tmp_path, v._minimal_environment(tmp_path))


def test_system_directory_cannot_be_redirected_by_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if sys.platform != "win32":
        with pytest.raises(v.ContractError, match="^unsupported-isolation$"):
            v._system_directory()
        with pytest.raises(v.ContractError, match="^unsupported-isolation$"):
            v._kernel_isolation()
        return
    actual = v._system_directory()
    assert actual.is_absolute()
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    with pytest.raises(v.ContractError, match="system-directory"):
        v._minimal_environment(tmp_path)


def test_unc_path_rejected_before_filesystem_access() -> None:
    with pytest.raises(v.ContractError, match="local-path"):
        v._path(Path("//synthetic.invalid/share/terraform.exe"), directory=False)


def test_reparse_ancestor_rejected_before_descendant_lookup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import stat
    from types import SimpleNamespace
    from typing import cast

    junction = tmp_path / "junction"
    child = junction / "unreadable"
    original = Path.lstat
    visited: list[Path] = []

    def lstat(path: Path) -> os.stat_result:
        visited.append(path)
        assert path != child, "A reparse ancestor must be rejected first"
        if path == junction:
            return cast(
                os.stat_result,
                SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400),
            )
        return original(path)

    monkeypatch.setattr(Path, "lstat", lstat)
    with pytest.raises(v.ContractError, match="reparse-path"):
        v._path(child, directory=False)
    assert junction in visited

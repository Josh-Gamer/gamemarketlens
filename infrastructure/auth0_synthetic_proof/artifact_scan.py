"""Bounded original-byte decoders and ALL output inventory; no redaction."""

from __future__ import annotations

import base64
import binascii
import io
import math
import os
import re
import stat
import struct
import time
import urllib.parse
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeAlias, cast

from contract import (
    JSON,
    MIRROR,
    TF_VERSION,
    Invalid,
    Record,
    integer,
    mapping,
    require,
    sequence,
    sha256,
    strict_json,
    string,
)

# Field numbers and nested message identities from pinned planfile.proto.
# "u": varint; "s": UTF-8; "p": SDK private; "h": hash; others: nested messages.
PROTO: dict[str, dict[int, str]] = {
    "Plan": {
        1: "u",
        2: "Variable",
        3: "Resource",
        4: "Output",
        5: "s",
        13: "Backend",
        14: "s",
        15: "Attribute",
        16: "s",
        17: "u",
        18: "Resource",
        19: "Checks",
        20: "u",
        21: "s",
        22: "Hash",
        25: "u",
        26: "u",
        27: "DeferredResource",
        28: "s",
        29: "Store",
        30: "Action",
        31: "DeferredAction",
        32: "s",
    },
    "Variable": {1: "s", 2: "Dynamic"},
    "Backend": {1: "s", 2: "Dynamic", 3: "s"},
    "Store": {1: "s", 2: "Dynamic", 3: "s", 4: "Provider"},
    "Provider": {1: "s", 2: "s", 3: "Dynamic"},
    "Attribute": {1: "s", 2: "Path"},
    "Resource": {
        7: "s",
        8: "s",
        9: "Change",
        10: "p",
        11: "Path",
        12: "u",
        13: "s",
        14: "s",
    },
    "Change": {
        1: "u",
        2: "Dynamic",
        3: "Path",
        4: "Path",
        5: "Import",
        6: "s",
        7: "Dynamic",
        8: "Dynamic",
    },
    "Dynamic": {1: "msgpack"},
    "Path": {1: "Step"},
    "Step": {1: "s", 2: "Dynamic"},
    "Import": {1: "s", 2: "u", 3: "Dynamic"},
    "DeferredResource": {1: "Deferred", 2: "Resource"},
    "DeferredAction": {1: "Deferred", 2: "Action"},
    "Deferred": {1: "u"},
    "Output": {1: "s", 2: "Change", 3: "u"},
    "Checks": {1: "u", 2: "s", 3: "u", 4: "ObjectResult"},
    "ObjectResult": {1: "s", 2: "u", 3: "s"},
    "Hash": {1: "h", 2: "h"},
    "Action": {1: "s", 2: "s", 4: "Dynamic", 5: "Path", 6: "Trigger", 7: "Invoke"},
    "Trigger": {1: "s", 2: "u", 3: "u", 4: "u"},
    "Invoke": {},
    "ResourceAction": {1: "s", 2: "s", 3: "Change"},
}
MP: TypeAlias = (
    None | bool | int | float | str | bytes | list["MP"] | dict[str | int, "MP"]
)


@dataclass
class Cursor:
    data: bytes
    offset: int = 0

    def take(self, count: int) -> bytes:
        require(
            0 <= count <= 4194304 and self.offset + count <= len(self.data),
            "truncated_or_scalar_limit",
        )
        result = self.data[self.offset : self.offset + count]
        self.offset += count
        return result

    def byte(self) -> int:
        return self.take(1)[0]

    def number(self, count: int, signed: bool = False) -> int:
        return int.from_bytes(self.take(count), "big", signed=signed)

    def varint(self) -> int:
        result = 0
        for shift in range(0, 70, 7):
            value = self.byte()
            require(shift != 63 or value <= 1, "protobuf_varint_overflow")
            result |= (value & 127) << shift
            if value < 128:
                require(shift == 0 or value != 0, "protobuf_noncanonical_varint")
                return result
        raise Invalid("protobuf_varint_overflow")


@dataclass
class Scanner:
    canaries: dict[str, str]
    matches: set[str] = field(default_factory=set)
    nodes: int = 0
    started: float = field(default_factory=time.monotonic)
    case_started: float = field(default_factory=time.monotonic)
    case_bytes: int = 0

    def tick(self, depth: int = 0) -> None:
        self.nodes += 1
        require(self.nodes <= 100000 and depth <= 32, "decode_limit")
        require(
            time.monotonic() - self.started <= 30
            and time.monotonic() - self.case_started <= 120,
            "scanner_deadline",
        )

    def inspect(self, data: bytes, layer: int = 0) -> None:
        self.tick()
        for label, canary in self.canaries.items():
            raw = canary.encode("ascii")
            patterns = (raw, canary.encode("utf-16-le"), canary.encode("utf-16-be"))
            if any(pattern in data for pattern in patterns):
                self.matches.add(label)
        if layer == 2:
            return
        # Candidate extraction is bounded; only the frozen encodings are admitted.
        for match in re.finditer(rb"[A-Za-z0-9_+/=%-]{16,}", data):
            token = match.group()
            require(len(token) <= 4194304, "encoding_candidate_limit")
            candidates: list[bytes] = []
            if b"%" in token:
                candidates.append(urllib.parse.unquote_to_bytes(token))
            if re.fullmatch(rb"[0-9a-fA-F]+", token) and len(token) % 2 == 0:
                candidates.append(bytes.fromhex(token.decode("ascii")))
            if re.fullmatch(rb"[A-Za-z0-9_+/-]+={0,2}", token):
                try:
                    padded = token + b"=" * ((-len(token)) % 4)
                    candidates.append(
                        base64.b64decode(padded, altchars=b"-_", validate=True)
                    )
                except (ValueError, binascii.Error):
                    pass
            for decoded in candidates:
                if decoded != token:
                    self.inspect(decoded, layer + 1)

    def text(self, data: bytes) -> None:
        self.inspect(data)
        encodings: tuple[str, ...] = ("utf-8",)
        if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data:
            encodings = (
                ("utf-16",)
                if data.startswith((b"\xff\xfe", b"\xfe\xff"))
                else (
                    "utf-16-le",
                    "utf-16-be",
                )
            )
        valid = False
        for encoding in encodings:
            try:
                decoded = data.decode(encoding)
            except UnicodeError:
                continue
            valid = True
            self.inspect(decoded.encode("utf-8"))
            for match in re.finditer(r'"(?:[^"\\]|\\.)*"', decoded):
                try:
                    value = strict_json(match.group())
                except Invalid:
                    continue
                if isinstance(value, str):
                    self.inspect(value.encode("utf-8"))
        require(valid, "unsupported_text_encoding")

    def json_value(self, value: JSON, depth: int = 0) -> None:
        self.tick(depth)
        if isinstance(value, dict):
            for key, child in value.items():
                self.inspect(key.encode("utf-8"))
                self.json_value(child, depth + 1)
                if key == "private" and child is not None:
                    raw = string(child)
                    if raw:
                        try:
                            decoded = base64.b64decode(raw, validate=True)
                        except (ValueError, binascii.Error) as exc:
                            raise Invalid("state_private_base64") from exc
                        self.private(decoded, depth + 1)
        elif isinstance(value, list):
            for child in value:
                self.json_value(child, depth + 1)
        elif isinstance(value, str):
            self.inspect(value.encode("utf-8"))

    def json(self, data: bytes, state: bool = False) -> JSON:
        self.inspect(data)
        value = strict_json(data.decode("utf-8"))
        if state:
            state_value = mapping(value)
            require(
                state_value.get("version") == 4
                and type(state_value.get("version")) is int,
                "state_version",
            )
            require(state_value.get("terraform_version") == TF_VERSION, "state_engine")
            integer(state_value.get("serial"))
            string(state_value.get("lineage"))
            mapping(state_value.get("outputs"))
            sequence(state_value.get("resources"))
        self.json_value(value)
        return value

    def private(self, data: bytes, depth: int) -> None:
        self.tick(depth)
        self.inspect(data)
        if not data:
            return
        # The pinned SDK JSON-marshals private Meta; nil maps produce null.
        # JSON whitespace and scalars are valid too. Malformed JSON never
        # falls through to an unrelated MessagePack interpretation.
        lead = data.lstrip(b" \t\r\n")[:1]
        if lead and lead in b'{["ntf-0123456789':
            self.json(data)
        else:
            self.msgpack(data, depth + 1)

    def msgpack(self, data: bytes, depth: int = 0) -> MP:
        cursor = Cursor(data)

        def read(level: int) -> MP:
            self.tick(level)
            tag = cursor.byte()
            if tag < 128:
                return tag
            if tag >= 224:
                return tag - 256
            if tag == 192:
                return None
            if tag in (194, 195):
                return tag == 195
            if tag in (202, 203):
                number = struct.unpack(
                    ">f" if tag == 202 else ">d", cursor.take(4 if tag == 202 else 8)
                )[0]
                require(math.isfinite(number), "msgpack_nonfinite")
                return float(number)
            if 204 <= tag <= 207:
                return cursor.number(1 << (tag - 204))
            if 208 <= tag <= 211:
                return cursor.number(1 << (tag - 208), True)
            if 160 <= tag <= 191 or tag in (217, 218, 219, 196, 197, 198):
                size = (
                    tag - 160
                    if tag < 192
                    else cursor.number(
                        {217: 1, 218: 2, 219: 4, 196: 1, 197: 2, 198: 4}[tag]
                    )
                )
                raw = cursor.take(size)
                self.inspect(raw)
                if tag in (196, 197, 198):
                    return raw
                try:
                    return raw.decode("utf-8")
                except UnicodeError as exc:
                    raise Invalid("msgpack_string") from exc
            if 144 <= tag <= 159 or tag in (220, 221):
                count = (
                    tag - 144 if tag < 192 else cursor.number(2 if tag == 220 else 4)
                )
                require(count <= 100000, "msgpack_array_limit")
                return [read(level + 1) for _ in range(count)]
            if 128 <= tag <= 143 or tag in (222, 223):
                count = (
                    tag - 128 if tag < 192 else cursor.number(2 if tag == 222 else 4)
                )
                require(count <= 100000, "msgpack_map_limit")
                result: dict[str | int, MP] = {}
                for _ in range(count):
                    key = read(level + 1)
                    require(type(key) in (str, int), "msgpack_map_key")
                    assert isinstance(key, (str, int))
                    require(key not in result, "msgpack_duplicate_key")
                    result[key] = read(level + 1)
                return result
            if tag in (199, 200, 201, 212, 213, 214, 215, 216):
                size = (
                    cursor.number({199: 1, 200: 2, 201: 4}[tag])
                    if tag < 202
                    else (1 << (tag - 212))
                )
                extension = cursor.byte()
                payload = cursor.take(size)
                self.inspect(payload)
                require(extension in (0, 12), "msgpack_unknown_extension")
                if extension == 0:
                    require(size <= 1, "unknown_extension_size")
                    return None
                require(1 < size <= 1024, "refinement_size")
                refinements = self.msgpack(payload, level + 1)
                require(isinstance(refinements, dict), "refinement_map")
                assert isinstance(refinements, dict)
                for key, value in refinements.items():
                    require(
                        type(key) is int and key in (1, 2, 3, 4, 5, 6), "refinement_key"
                    )
                    if key == 1:
                        require(type(value) is bool, "refinement_nullness")
                    elif key == 2:
                        require(type(value) is str, "refinement_prefix")
                    elif key in (5, 6):
                        require(type(value) is int and value >= 0, "refinement_length")
                    else:
                        require(
                            isinstance(value, list)
                            and len(value) == 2
                            and type(value[1]) is bool
                            and type(value[0]) in (int, float, str),
                            "refinement_number",
                        )
                return refinements
            raise Invalid("msgpack_tag")

        result = read(depth)
        require(cursor.offset == len(data), "msgpack_trailing_bytes")
        return result

    def protobuf(self, data: bytes, message: str = "Plan", depth: int = 0) -> None:
        self.tick(depth)
        self.inspect(data)
        cursor = Cursor(data)
        fields: dict[int, int | bytes] = {}
        while cursor.offset < len(data):
            self.tick(depth)
            key = cursor.varint()
            number, wire = key >> 3, key & 7
            require(number in PROTO[message], "protobuf_unknown_field")
            target = PROTO[message][number]
            require(wire == (0 if target == "u" else 2), "protobuf_wire")
            if target == "u":
                fields[number] = cursor.varint()
                continue
            payload = cursor.take(cursor.varint())
            fields[number] = payload
            if target == "s":
                self.inspect(payload.decode("utf-8").encode("utf-8"))
            elif target == "msgpack":
                self.msgpack(payload, depth + 1)
            elif target == "p":
                self.private(payload, depth + 1)
            elif target == "h":
                require(len(payload) == 32, "function_hash_size")
                self.inspect(payload)
            else:
                self.protobuf(payload, target, depth + 1)
        if message == "Plan":
            require(
                fields.get(1) == 3 and fields.get(14) == TF_VERSION.encode(),
                "plan_version",
            )
        if message == "Dynamic":
            require(set(fields) == {1}, "dynamic_value_missing")

    def plan(self, data: bytes) -> None:
        self.inspect(data)
        require(len(data) <= 33554432, "plan_compressed_limit")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                names = [entry.filename for entry in entries]
                require(
                    len(entries) <= 128 and len(set(names)) == len(names),
                    "zip_entry_count_duplicate",
                )
                require(
                    {
                        "tfplan",
                        "tfstate",
                        "tfstate-prev",
                        "tfconfig/modules.json",
                        ".terraform.lock.hcl",
                    }.issubset(names),
                    "plan_required_entries",
                )
                require(
                    sum(entry.file_size for entry in entries) <= 67108864,
                    "plan_expanded_limit",
                )
                for entry in entries:
                    self.tick()
                    name = entry.filename
                    require(
                        not entry.flag_bits & 1
                        and entry.compress_type
                        in (
                            zipfile.ZIP_STORED,
                            zipfile.ZIP_DEFLATED,
                        ),
                        "zip_encryption_compression",
                    )
                    require(
                        not stat.S_ISLNK(entry.external_attr >> 16)
                        and not name.startswith("/")
                        and "\\" not in name
                        and all(
                            part not in ("", ".", "..") for part in name.split("/")
                        ),
                        "zip_path_type",
                    )
                    known = name in (
                        "tfplan",
                        "tfstate",
                        "tfstate-prev",
                        "tfconfig/modules.json",
                        ".terraform.lock.hcl",
                    )
                    source = re.fullmatch(r"tfconfig/m-[^/]*/(?:[^/]+/)*[^/]+", name)
                    require(known or source is not None, "zip_unknown_entry")
                    require(
                        entry.file_size
                        <= (
                            33554432
                            if name
                            in (
                                "tfstate",
                                "tfstate-prev",
                            )
                            else 16777216
                        ),
                        "zip_member_limit",
                    )
                    payload = archive.read(entry)
                    require(len(payload) == entry.file_size, "zip_member_size")
                    if name == "tfplan":
                        self.protobuf(payload)
                    elif name in ("tfstate", "tfstate-prev"):
                        self.json(payload, state=True)
                    elif name == "tfconfig/modules.json":
                        self.json(payload)
                    else:
                        self.text(payload)
        except (
            zipfile.BadZipFile,
            zlib.error,
            RuntimeError,
            EOFError,
            UnicodeError,
        ) as exc:
            raise Invalid("plan_zip_structure") from exc

    def artifact(self, path: Path) -> Record:
        self.started = time.monotonic()
        self.nodes = 0
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "artifact_type")
        is_state = ".tfstate" in path.name or path.name in ("tfstate", "tfstate-prev")
        is_plan = path.suffix == ".tfplan"
        limit = 33554432 if is_state or is_plan else 16777216
        require(info.st_size <= limit, "artifact_size_limit")
        raw = path.read_bytes()
        require(len(raw) == info.st_size, "artifact_changed")
        self.case_bytes += len(raw)
        require(self.case_bytes <= 134217728, "artifact_case_limit")
        previous_matches = self.matches
        self.matches = set()
        if is_plan:
            self.plan(raw)
            kind = "TF-PLAN-v1.15.9"
        elif is_state:
            self.json(raw, state=True)
            kind = "TF-STATE-v4"
        elif path.suffix == ".json" and raw:
            self.json(raw)
            kind = "JSON"
        elif path.suffix == ".jsonl":
            for line in raw.splitlines():
                self.json(line)
            kind = "JSON-lines"
        else:
            self.text(raw)
            kind = "text"
        matched = bool(self.matches)
        self.matches.update(previous_matches)
        return {
            "logical_class": re.sub(r"[^A-Za-z0-9_-]", "_", kind),
            "expected": True,
            "exists": True,
            "bytes": len(raw),
            "sha256": sha256(raw),
            "format": kind,
            "check": "match" if matched else "clear",
            "completeness": "complete",
        }

    def inventory(
        self, root: Path, required: set[str], bundle: Path, *, unsafe_tmp: bool = False
    ) -> list[JSON]:
        require(root.is_dir() and not root.is_symlink(), "missing_output_root")
        if unsafe_tmp:
            require((root / "tmp/absolute-canary.txt").is_file(), "missing_tmp_control")
        for name in required:
            require((root / name).is_file(), "missing_required_artifact")
        metadata: list[JSON] = []
        inventory_started = time.monotonic()
        device = root.stat().st_dev
        stack = [root]
        while stack:
            directory = stack.pop()
            for path in sorted(directory.iterdir()):
                self.tick()
                info = path.lstat()
                require(
                    time.monotonic() - inventory_started <= 120,
                    "artifact_case_deadline",
                )
                self.inspect(path.name.encode("utf-8"))
                require(
                    info.st_dev == device and info.st_uid == os.getuid(),
                    "artifact_mount_ownership",
                )
                if path.is_symlink():
                    # Explicit user approval: only the actual installer mirror link.
                    target = bundle / MIRROR
                    require(
                        path.name == "linux_amd64"
                        and str(path.relative_to(root)).endswith(
                            "providers/" + MIRROR.removeprefix("mirror/")
                        )
                        and os.readlink(path) == "/toolchain/" + MIRROR
                        and target.resolve(strict=True) == target
                        and not target.is_symlink(),
                        "external_artifact_link",
                    )
                    for item in target.rglob("*"):
                        require(
                            not item.is_symlink()
                            and not item.stat().st_mode & 0o222
                            and (item.is_dir() or item.stat().st_nlink == 1),
                            "mirror_target_mutable",
                        )
                    provider_file = target / "terraform-provider-auth0_v1.56.0"
                    from contract import EXECUTABLE_HASHES

                    require(
                        sha256(provider_file.read_bytes())
                        == EXECUTABLE_HASHES[MIRROR + "/" + provider_file.name],
                        "mirror_target_hash",
                    )
                    metadata.append(
                        {
                            "logical_class": "approved_mirror_symlink",
                            "expected": True,
                            "exists": True,
                            "bytes": 0,
                            "sha256": sha256(os.readlink(path).encode()),
                            "format": "exact_readonly_mirror_link",
                            "check": "clear",
                            "completeness": "complete",
                        }
                    )
                elif path.is_dir():
                    require(not info.st_mode & 0o077, "artifact_directory_mode")
                    stack.append(path)
                else:
                    require(not info.st_mode & 0o077, "artifact_file_mode")
                    normal_matches = set(self.matches)
                    artifact_record = self.artifact(path)
                    relative = str(path.relative_to(root))
                    artifact_record["expected"] = relative in required
                    if unsafe_tmp and relative == "tmp/absolute-canary.txt":
                        expected_bytes = (
                            self.canaries["old"] + " " + self.canaries["new"]
                        ).encode("ascii")
                        require(
                            artifact_record["sha256"] == sha256(expected_bytes)
                            and artifact_record["check"] == "match",
                            "absolute_tmp_control",
                        )
                        artifact_record["logical_class"] = "declared_unsafe_tmp_control"
                        self.matches = normal_matches
                    metadata.append(artifact_record)
        if "work/main.tf" in required:
            for name, logical_class in (
                ("work/terraform.tfstate.backup", "optional_previous_state"),
                ("work/errored.tfstate", "optional_recovery_state"),
                ("work/crash.log", "optional_crash_log"),
                ("work/.terraform.tfstate.lock.info", "optional_state_lock_info"),
            ):
                if not (root / name).exists():
                    metadata.append(
                        {
                            "logical_class": logical_class,
                            "expected": False,
                            "exists": False,
                            "bytes": None,
                            "sha256": None,
                            "format": "optional_output",
                            "check": "absent",
                            "completeness": "complete",
                        }
                    )
        require(time.monotonic() - inventory_started <= 120, "artifact_case_deadline")
        return metadata


def verify_input_inventory(root: Path, declared: Record) -> list[JSON]:
    """Input exemptions bind exact producer-created bytes, never a writable folder."""
    from contract import digest, relative_path

    require(root.is_dir() and not root.is_symlink(), "input_root")
    actual: dict[str, Path] = {}
    stack = [root]
    while stack:
        directory = stack.pop()
        for path in directory.iterdir():
            require(not path.is_symlink(), "input_link")
            name = str(path.relative_to(root))
            actual[name] = path
            require(len(actual) <= 4096, "input_inventory_limit")
            if path.is_dir():
                stack.append(path)
    require(set(actual) == set(declared), "unexpected_input_artifact")
    metadata: list[JSON] = []
    total = 0
    for name, expected in declared.items():
        relative_path(name)
        path = actual[name]
        info = path.lstat()
        require(
            info.st_uid == os.getuid() and info.st_mode & 0o077 == 0,
            "input_mode_ownership",
        )
        if expected is None:
            require(stat.S_ISDIR(info.st_mode), "input_directory_type")
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "input_file_type")
        require(info.st_size <= 16777216, "input_file_limit")
        total += info.st_size
        require(total <= 134217728, "input_case_limit")
        require(sha256(path.read_bytes()) == digest(expected), "declared_input_changed")
        metadata.append(
            {
                "logical_class": "declared_input_identity",
                "expected": True,
                "exists": True,
                "bytes": info.st_size,
                "sha256": expected,
                "format": "producer_owned_input",
                "check": "clear",
                "completeness": "complete",
            }
        )
    return metadata


def detector_controls(root: Path, canaries: dict[str, str]) -> list[JSON]:
    """Qualify and retain every declared H1-H4 control before engine admission."""
    root.mkdir(mode=0o700)
    old = canaries["old"]
    new = canaries["new"]
    literal = (old + " " + new).encode("ascii")
    state: Record = {
        "version": 4,
        "terraform_version": TF_VERSION,
        "serial": 0,
        "lineage": "",
        "outputs": {},
        "resources": [],
    }

    def varint(number: int) -> bytes:
        result = bytearray()
        while number >= 128:
            result.append((number & 127) | 128)
            number >>= 7
        result.append(number)
        return bytes(result)

    def pb(number: int, payload: bytes) -> bytes:
        return varint(number * 8 + 2) + varint(len(payload)) + payload

    def mp(payload: bytes) -> bytes:
        return b"\xdb" + len(payload).to_bytes(4, "big") + payload

    from contract import encode

    base_plan = b"\x08\x03" + pb(14, TF_VERSION.encode())
    dynamic = pb(1, mp(literal))
    private = encode({"secret": old, "new": new})
    cases: list[tuple[str, bytes, str, bool]] = [
        ("utf8", literal, "text", True),
        ("utf16le", literal.decode().encode("utf-16-le"), "text", True),
        ("utf16be", literal.decode().encode("utf-16-be"), "text", True),
        (
            "json-escapes",
            ('"' + "".join(f"\\u{b:04x}" for b in literal) + '"').encode(),
            "text",
            True,
        ),
        ("url", b"".join(b"%%%02X" % b for b in literal), "text", True),
        ("base64", base64.b64encode(literal), "text", True),
        ("base64url", base64.urlsafe_b64encode(literal).rstrip(b"="), "text", True),
        ("hex", literal.hex().encode(), "text", True),
        ("double-base64", base64.b64encode(base64.b64encode(literal)), "text", True),
        ("negative", b"public fixture only", "text", False),
        ("old-only", old.encode(), "text", True),
        ("new-only", new.encode(), "text", True),
        ("json-nested", encode({"a": [old, {"b": new}]}), "json", True),
        (
            "state-private",
            encode({**state, "private": base64.b64encode(private).decode()}),
            "state",
            True,
        ),
        (
            "state-attributes",
            encode(
                {
                    **state,
                    "resources": [
                        {
                            "instances": [
                                {"attributes": {"old": old, "new": new}},
                            ]
                        }
                    ],
                }
            ),
            "state",
            True,
        ),
        (
            "protobuf-dynamic",
            base_plan + pb(2, pb(1, b"input") + pb(2, dynamic)),
            "protobuf",
            True,
        ),
        ("protobuf-private", base_plan + pb(3, pb(10, private)), "protobuf", True),
        ("msgpack-string", mp(literal), "msgpack", True),
        (
            "msgpack-binary",
            b"\xc6" + len(literal).to_bytes(4, "big") + literal,
            "msgpack",
            True,
        ),
        (
            "msgpack-map-array",
            b"\x81\xa3key\x92" + mp(old.encode()) + mp(new.encode()),
            "msgpack",
            True,
        ),
        ("msgpack-unknown", b"\xd4\x00\x00", "msgpack", False),
        ("protobuf-clean", base_plan, "protobuf", False),
        ("state-clean", encode(state), "state", False),
        (
            "state-private-null",
            encode({**state, "private": base64.b64encode(b"null").decode()}),
            "state",
            False,
        ),
        (
            "state-private-scalars",
            encode(
                {
                    **state,
                    "private": base64.b64encode(b"[null,true,false,17,-1.5]").decode(),
                }
            ),
            "state",
            False,
        ),
        (
            "state-private-whitespace",
            encode(
                {
                    **state,
                    "private": base64.b64encode(b" \n" + private + b"\t").decode(),
                }
            ),
            "state",
            True,
        ),
    ]
    refinement = b"\x81\x02" + mp(literal)
    cases.append(
        (
            "msgpack-refinement",
            b"\xc8" + len(refinement).to_bytes(2, "big") + b"\x0c" + refinement,
            "msgpack",
            True,
        )
    )
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(
        archive_buffer, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for name, value in (
            ("tfplan", base_plan + pb(3, pb(10, private))),
            ("tfstate", encode(state)),
            ("tfstate-prev", encode(state)),
            ("tfconfig/modules.json", b'[{"Key":"","Dir":"/evidence/outputs/work"}]'),
            ("tfconfig/m-/main.tf", b"# " + literal),
            (".terraform.lock.hcl", b"# synthetic control"),
        ):
            archive.writestr(name, value)
    cases.append(("saved-plan", archive_buffer.getvalue(), "plan", True))
    bad: list[tuple[str, bytes, str, bool]] = [
        ("json-duplicate", b'{"a":1,"a":2}', "json", False),
        ("json-nan", b'{"a":NaN}', "json", False),
        ("state-version", encode({**state, "version": 3}), "state", False),
        ("state-private-invalid", encode({**state, "private": "%%%"}), "state", False),
        (
            "state-private-null-trailing",
            encode({**state, "private": base64.b64encode(b"null x").decode()}),
            "state",
            False,
        ),
        (
            "state-private-nonfinite",
            encode({**state, "private": base64.b64encode(b"[1e999]").decode()}),
            "state",
            False,
        ),
        ("protobuf-unknown", base_plan + pb(100, b"x"), "protobuf", False),
        ("protobuf-truncated", base_plan + b"\x12\x10x", "protobuf", False),
        ("protobuf-wire", b"\x0a\x01x", "protobuf", False),
        ("msgpack-extension", b"\xd4\x07\x00", "msgpack", False),
        ("msgpack-truncated", b"\xdb\x00\x00\x00\x10x", "msgpack", False),
        ("msgpack-trailing", b"\xc0\xc0", "msgpack", False),
        (
            "msgpack-refinement-limit",
            b"\xc8\x04\x01\x0c" + b"x" * 1025,
            "msgpack",
            False,
        ),
        ("msgpack-depth", b"\x91" * 34 + b"\xc0", "msgpack", False),
        ("zip-truncated", archive_buffer.getvalue()[:-12], "plan", False),
        ("unknown-binary", b"\xff\xff\x81", "text", False),
    ]
    results: list[JSON] = []
    for name, data, kind, positive in cases + bad:
        path = root / (name + ".control")
        with path.open("xb") as output:
            os.chmod(path, 0o600)
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        scanner = Scanner(canaries)
        invalid = False
        try:
            if kind == "text":
                scanner.text(data)
            elif kind == "json":
                scanner.json(data)
            elif kind == "state":
                scanner.json(data, state=True)
            elif kind == "protobuf":
                scanner.protobuf(data)
            elif kind == "msgpack":
                scanner.msgpack(data)
            else:
                scanner.plan(data)
        except Invalid:
            invalid = True
        expected_invalid = (name, data, kind, positive) in bad
        require(invalid == expected_invalid, "detector_control_validity_" + name)
        if not invalid:
            expected = (
                (
                    {"old"}
                    if name == "old-only"
                    else {"new"}
                    if name == "new-only"
                    else {"old", "new"}
                )
                if positive
                else set()
            )
            require(scanner.matches == expected, "detector_control_matches_" + name)
        results.append(
            {
                "control": name,
                "format": kind,
                "bytes": len(data),
                "sha256": sha256(data),
                "child_exit": 2 if invalid else 0,
                "expected_invalid": expected_invalid,
                "outer_control": "pass",
                "declared_unsafe": positive,
                "detected": [cast(JSON, label) for label in sorted(scanner.matches)],
            }
        )
    return results

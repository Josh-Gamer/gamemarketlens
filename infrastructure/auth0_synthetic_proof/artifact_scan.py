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
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeAlias, cast

from contract import (
    JSON,
    MIRROR,
    TF_VERSION,
    Invalid,
    Record,
    encode,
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


def c5_response_observation(
    checkpoint: str,
    ordinal: int,
    request_ref: str,
    raw: bytes,
    canaries: dict[str, str],
) -> Record:
    """Reparse one retained response, including its exact channel and position."""
    from contract import C5_VARIANTS, C5_WINDOWS, c5_command, encode
    from synthetic_api import CREATE

    row = c5_command(checkpoint)
    window = C5_WINDOWS.get(checkpoint, ())
    require(type(ordinal) is int and 1 <= ordinal <= len(window), "c5_response_ordinal")
    require(
        set(canaries) == {"token", "initial_secret", "login_v1", "login_v2"}
        and len(set(canaries.values())) == 4
        and all(
            re.fullmatch("gmi_" + name + "_[0-9a-f]{48}", value) is not None
            for name, value in canaries.items()
        ),
        "c5_response_canaries",
    )
    step = window[ordinal - 1]
    prior = sum(
        len(value)
        for key, value in C5_WINDOWS.items()
        if key.startswith(row.case_id + "_")
        and list(C5_WINDOWS).index(key) < list(C5_WINDOWS).index(checkpoint)
    )
    number = prior + ordinal
    require(request_ref == "request-" + str(number), "c5_response_request_identity")
    revisions: tuple[int, ...]
    owners: tuple[str, ...]
    if row.stage == "B":
        revisions = (1, 1, 1, 2, 3, 3)
        owners = (
            "client_create",
            "client_read",
            "credentials_select",
            "credentials_method",
            "credentials_secret",
            "credentials_read",
        )
    elif row.command == "plan":
        revisions = (3, 3)
        owners = ("client_read", "credentials_read")
    else:
        revisions = (3, 4, 4)
        owners = ("credentials_select", "credentials_secret", "credentials_read")
    revision = revisions[ordinal - 1]
    selected = step == "SELECT"
    variant = "not_applicable" if selected else C5_VARIANTS[row.case_id]
    channel = "G" if revision < 3 else "V1" if revision == 3 else "V2"
    channel_key = {"G": "initial_secret", "V1": "login_v1", "V2": "login_v2"}[channel]
    expected: Record = {"client_id": "gmi-synthetic-client"}
    if not selected:
        expected.update(CREATE)
        expected["token_endpoint_auth_method"] = (
            "client_secret_post" if revision == 1 else "client_secret_basic"
        )
        if variant != "missing":
            expected["client_secret"] = (
                canaries[channel_key]
                if variant == "nonempty"
                else None
                if variant == "null"
                else ""
            )
    head, separator, body = raw.partition(b"\r\n\r\n")
    require(bool(separator) and len(raw) <= 65536, "c5_response_wire_shape")
    status = 201 if step == "CREATE" else 200
    require(
        head
        == (
            f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}"
        ).encode("ascii"),
        "c5_response_headers",
    )
    value = mapping(strict_json(body))
    require(encode(value) == encode(expected), "c5_wire_variant_mismatch")
    return {
        "checkpoint_id": checkpoint,
        "ordinal": ordinal,
        "owner": owners[ordinal - 1],
        "request_ref": request_ref,
        "response_path": row.case_id + "/inputs/response-" + str(number) + ".http",
        "response_sha256": sha256(raw),
        "response_bytes": len(raw),
        "variant": variant,
        "field_present": "client_secret" in value,
        "field_type": "absent"
        if "client_secret" not in value
        else "null"
        if value["client_secret"] is None
        else "string",
        "value_channel": channel if variant == "nonempty" else None,
        "service_revision": revision,
    }


def verify_c5_responses(
    inputs: Path,
    checkpoint: str,
    observations: list[JSON],
    canaries: dict[str, str],
    *,
    complete: bool = True,
) -> list[JSON]:
    """Resolve originals independently, including an explicitly stopped prefix."""
    from contract import c5_command, relative_path, validate_c5_response_metadata

    row = c5_command(checkpoint)
    validate_c5_response_metadata(observations, checkpoint, complete=complete)
    result: list[JSON] = []
    for ordinal, item in enumerate(observations, 1):
        observation = mapping(item)
        path = relative_path(observation.get("response_path"))
        prefix = row.case_id + "/inputs/"
        require(path.startswith(prefix), "c5_response_case_path")
        original = inputs / path.removeprefix(prefix)
        info = original.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not original.is_symlink()
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_size <= 65536,
            "c5_response_original_identity",
        )
        raw = original.read_bytes()
        expected = c5_response_observation(
            checkpoint, ordinal, string(observation.get("request_ref")), raw, canaries
        )
        require(
            encode(observation) == encode(expected), "c5_response_metadata_mismatch"
        )
        result.append(expected)
    return result


def b2_response_observation(
    checkpoint: str,
    ordinal: int,
    request_path: Path,
    response_path: Path,
    effect_path: Path,
    certificate: str,
    configuration: Record | None,
    canaries: dict[str, str],
) -> Record:
    """Bind all original bytes, the exact request, response base and sole effect."""
    from contract import (
        B2_RESPONSE_FORMS,
        B2_STAGES,
        B2_WINDOWS,
        b2_channel_roles,
        b2_command,
        validate_b2_response_binding,
    )
    from synthetic_api import CLIENT_PATH, b2_create_request, b2_response

    row = b2_command(checkpoint)
    require(
        set(canaries) == set(b2_channel_roles(row.case_id))
        and len(set(canaries.values())) == len(canaries)
        and all(
            re.fullmatch("gmi_" + name + "_[0-9a-f]{48}", marker) is not None
            for name, marker in canaries.items()
        ),
        "b2_response_canaries",
    )
    window = B2_WINDOWS.get(checkpoint, ())
    require(type(ordinal) is int and 1 <= ordinal <= len(window), "b2_response_ordinal")
    number = (
        sum(
            len(steps)
            for key, steps in B2_WINDOWS.items()
            if key.startswith(row.case_id + "_")
            and list(B2_WINDOWS).index(key) < list(B2_WINDOWS).index(checkpoint)
        )
        + ordinal
    )
    require(
        request_path.name == f"request-{number}.http"
        and response_path.name == f"response-{number}.http"
        and effect_path.name == "effect-1.json"
        and request_path.parent == response_path.parent == effect_path.parent,
        "b2_response_original_paths",
    )
    originals: list[bytes] = []
    for path in (request_path, response_path, effect_path):
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not path.is_symlink()
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_size <= 65536,
            "b2_response_original_identity",
        )
        raw = path.read_bytes()
        require(len(raw) == info.st_size, "b2_response_original_changed")
        originals.append(raw)
    request_raw, response_raw, effect_raw = originals
    create = window[ordinal - 1] == "CREATE"
    request_head, request_separator, request_body = request_raw.partition(b"\r\n\r\n")
    target = "/api/v2/clients" if create else CLIENT_PATH
    method = "POST" if create else "GET"
    require(
        bool(request_separator)
        and request_head.split(b"\r\n")[0]
        == f"{method} {target} HTTP/1.1".encode("ascii"),
        "b2_request_route",
    )
    headers: dict[str, str] = {}
    for line in request_head.split(b"\r\n")[1:]:
        key, colon, field_value = line.decode("ascii").partition(":")
        key = key.lower()
        require(bool(colon) and key not in headers, "b2_request_header_duplicate")
        headers[key] = field_value.strip()
    require(
        set(headers).issubset(
            {
                "host",
                "authorization",
                "content-type",
                "content-length",
                "user-agent",
                "auth0-client",
                "accept-encoding",
                "accept",
                "connection",
            }
        )
        and headers.get("authorization") == "Bearer " + canaries["T"]
        and re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", headers.get("host", ""))
        is not None
        and 0 < int(headers["host"].rsplit(":", 1)[1]) < 65536,
        "b2_request_authority",
    )
    require(
        headers.get("content-length", "0") == str(len(request_body))
        and (not request_body or headers.get("content-type") == "application/json"),
        "b2_request_body_headers",
    )
    expected_create = b2_create_request(configuration)
    if create:
        require(
            encode(mapping(strict_json(request_body))) == encode(expected_create),
            "b2_create_original_body",
        )
    else:
        require(not request_body, "b2_get_original_body")
    expected_effect: Record = {
        **expected_create,
        "client_id": "gmi-synthetic-client",
        "client_secret": canaries["G"],
    }
    require(effect_raw == encode(expected_effect), "b2_whole_durable_effect")
    head, separator, body = response_raw.partition(b"\r\n\r\n")
    status = 201 if create else 200
    require(
        bool(separator)
        and head
        == (
            f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}"
        ).encode("ascii"),
        "b2_response_headers",
    )
    require(
        encode(mapping(strict_json(body)))
        == encode(b2_response(row.case_id, row.stage, certificate, canaries)),
        "b2_response_projection",
    )
    signing, encryption = B2_RESPONSE_FORMS[row.case_id][
        B2_STAGES[row.case_id].index(row.stage)
    ]
    prefix = row.case_id + "/inputs/"
    return validate_b2_response_binding(
        {
            "case_id": row.case_id,
            "stage_id": row.stage,
            "command_id": checkpoint,
            "request_ordinal": ordinal,
            "route": "create" if create else "full_read",
            "status": status,
            "request_ref": prefix + request_path.name,
            "response_ref": prefix + response_path.name,
            "request_sha256": sha256(request_raw),
            "response_sha256": sha256(response_raw),
            "service_revision": 1,
            "effect_ref": prefix + effect_path.name,
            "signing_form": signing,
            "encryption_form": encryption,
            "flatten_target": not create,
        }
    )


def verify_b2_responses(
    inputs: Path,
    checkpoint: str,
    observations: list[JSON],
    canaries: dict[str, str],
    *,
    complete: bool = True,
) -> list[JSON]:
    from contract import B2_WINDOWS, b2_command, validate_b2_response_binding
    from synthetic_api import b2_configuration

    row = b2_command(checkpoint)
    require(
        len(observations) <= len(B2_WINDOWS.get(checkpoint, ()))
        and (not complete or len(observations) == len(B2_WINDOWS.get(checkpoint, ()))),
        "b2_response_window_count",
    )
    certificate = (inputs / "server.pem").read_text("ascii")
    configuration = b2_configuration(
        row.case_id, (inputs / "ca.pem").read_text("ascii"), canaries
    )
    result: list[JSON] = []
    for ordinal, raw in enumerate(observations, 1):
        observation = validate_b2_response_binding(raw)
        require(
            observation["command_id"] == checkpoint
            and observation["request_ordinal"] == ordinal,
            "b2_response_prefix",
        )
        expected = b2_response_observation(
            checkpoint,
            ordinal,
            inputs / string(observation["request_ref"]).rsplit("/", 1)[1],
            inputs / string(observation["response_ref"]).rsplit("/", 1)[1],
            inputs / "effect-1.json",
            certificate,
            configuration,
            canaries,
        )
        require(observation == expected, "b2_response_metadata_mismatch")
        result.append(expected)
    return result


def b2u_response_observation(
    checkpoint: str,
    ordinal: int,
    request_path: Path,
    response_path: Path,
    effect_path: Path,
    certificate: str,
    configuration: Record,
    canaries: dict[str, str],
) -> Record:
    """Reconcile the new response against raw custody and every preceding receipt."""
    from contract import (
        B2U_REQUEST_ROWS,
        b2u_channel_roles,
        b2u_command,
        validate_b2u_effect,
        validate_b2u_response_binding,
    )
    from synthetic_api import (
        CLIENT_PATH,
        b2_create_request,
        b2u_response,
        b2u_typed_request,
    )

    row = b2u_command(checkpoint)
    integer(ordinal, 1)
    positions = [
        item
        for item in B2U_REQUEST_ROWS
        if item[2] == checkpoint and item[3] == ordinal
    ]
    require(len(positions) == 1, "b2u_response_ordinal")
    _, number, _, _, route, revision, flatten = positions[0]
    require(
        set(canaries) == set(b2u_channel_roles(row.case_id))
        and len(set(canaries.values())) == len(canaries)
        and all(
            re.fullmatch("gmi_" + name + "_[0-9a-f]{48}", marker) is not None
            for name, marker in canaries.items()
        ),
        "b2u_response_canaries",
    )
    require(
        request_path.name == f"request-{number}.http"
        and response_path.name == f"response-{number}.http"
        and effect_path.name == f"effect-{revision}.json"
        and request_path.parent == response_path.parent == effect_path.parent,
        "b2u_response_original_paths",
    )
    originals: list[bytes] = []
    paths = (request_path, response_path) + tuple(
        effect_path.parent / f"effect-{index}.json" for index in range(1, revision + 1)
    )
    for path in paths:
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not path.is_symlink()
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_size <= 65536,
            "b2u_response_original_identity",
        )
        raw = path.read_bytes()
        require(len(raw) == info.st_size, "b2u_response_original_changed")
        originals.append(raw)
    request_raw, response_raw = originals[:2]
    create = route == "create"
    read = route == "full_read"
    method = "POST" if create else "GET" if read else "PATCH"
    target = "/api/v2/clients" if create else CLIENT_PATH
    request_head, separator, request_body = request_raw.partition(b"\r\n\r\n")
    require(
        bool(separator)
        and request_head.split(b"\r\n")[0]
        == f"{method} {target} HTTP/1.1".encode("ascii"),
        "b2u_request_route",
    )
    headers: dict[str, str] = {}
    for line in request_head.split(b"\r\n")[1:]:
        key, colon, field_value = line.decode("ascii").partition(":")
        key = key.lower()
        require(bool(colon) and key not in headers, "b2u_request_header_duplicate")
        headers[key] = field_value.strip()
    require(
        set(headers).issubset(
            {
                "host",
                "authorization",
                "content-type",
                "content-length",
                "user-agent",
                "auth0-client",
                "accept-encoding",
                "accept",
                "connection",
            }
        )
        and headers.get("authorization") == "Bearer " + canaries["T"]
        and re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", headers.get("host", ""))
        is not None
        and 0 < int(headers["host"].rsplit(":", 1)[1]) < 65536
        and headers.get("content-length", "0") == str(len(request_body))
        and (not request_body or headers.get("content-type") == "application/json"),
        "b2u_request_authority_and_length",
    )
    expected_request = (
        b2_create_request(configuration)
        if create
        else {"encryption_key": None}
        if route == "nullable_update"
        else b2u_typed_request()
        if route == "typed_update"
        else {}
    )
    require(
        not request_body
        if read
        else (
            request_body.endswith(b"\n")
            and encode(mapping(strict_json(request_body))) == encode(expected_request)
        ),
        "b2u_request_original_body",
    )
    expected_domain: Record = {
        **b2_create_request(configuration),
        "client_id": "gmi-synthetic-client",
        "client_secret": canaries["G"],
    }
    previous_receipt: str | None = None
    previous_domain: str | None = None
    after_hash = ""
    for index, raw in enumerate(originals[2:], 1):
        effect = validate_b2u_effect(strict_json(raw))
        if index == 2:
            expected_domain = {**expected_domain, "encryption_key": None}
        require(
            raw == encode(effect)
            and effect["case_id"] == row.case_id
            and effect["revision"] == index
            and effect["previous_effect_sha256"] == previous_receipt
            and effect["before_sha256"] == previous_domain
            and effect["after"] == expected_domain,
            "b2u_response_effect_chain",
        )
        previous_receipt = sha256(raw)
        previous_domain = sha256(encode(expected_domain))
        after_hash = previous_domain
    head, separator, body = response_raw.partition(b"\r\n\r\n")
    status = 201 if create else 200
    require(
        bool(separator)
        and head
        == (
            f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}"
        ).encode("ascii")
        and body == encode(b2u_response(revision, certificate, canaries)),
        "b2u_response_complete_projection",
    )
    # Strict parsing also rejects duplicate keys and nonfinite wire values.
    mapping(strict_json(body))
    prefix = row.case_id + "/inputs/"
    return validate_b2u_response_binding(
        {
            "case_id": row.case_id,
            "stage_id": row.stage,
            "command_id": checkpoint,
            "request_ordinal": ordinal,
            "route": route,
            "status": status,
            "request_ref": prefix + request_path.name,
            "response_ref": prefix + response_path.name,
            "request_sha256": sha256(request_raw),
            "response_sha256": sha256(response_raw),
            "service_revision": revision,
            "effect_ref": prefix + effect_path.name,
            "signing_form": "public",
            "encryption_form": "public" if number <= 4 else "null",
            "flatten_target": flatten,
            "request_index": number,
            "service_after_sha256": after_hash,
        }
    )


def verify_b2u_responses(
    inputs: Path,
    checkpoint: str,
    observations: list[JSON],
    canaries: dict[str, str],
    *,
    complete: bool = True,
) -> list[JSON]:
    from contract import B2U_WINDOWS, b2u_command, validate_b2u_response_binding
    from synthetic_api import b2u_configuration

    row = b2u_command(checkpoint)
    require(
        len(observations) <= len(B2U_WINDOWS.get(checkpoint, ()))
        and (not complete or len(observations) == len(B2U_WINDOWS.get(checkpoint, ()))),
        "b2u_response_window_count",
    )
    certificate = (inputs / "server.pem").read_text("ascii")
    configuration = b2u_configuration(
        row.case_id, (inputs / "ca.pem").read_text("ascii"), canaries
    )
    result: list[JSON] = []
    for ordinal, raw in enumerate(observations, 1):
        observation = validate_b2u_response_binding(raw)
        require(
            observation["command_id"] == checkpoint
            and observation["request_ordinal"] == ordinal,
            "b2u_response_prefix",
        )
        expected = b2u_response_observation(
            checkpoint,
            ordinal,
            inputs / string(observation["request_ref"]).rsplit("/", 1)[1],
            inputs / string(observation["response_ref"]).rsplit("/", 1)[1],
            inputs / string(observation["effect_ref"]).rsplit("/", 1)[1],
            certificate,
            configuration,
            canaries,
        )
        require(observation == expected, "b2u_response_metadata_mismatch")
        result.append(expected)
    return result


@dataclass
class Cursor:
    # All profiles share this parser cursor and the same bounded decoders.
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
    inspected: set[tuple[bytes, int]] = field(default_factory=set, repr=False)
    inspected_bytes: int = 0
    patterns: tuple[tuple[str, bytes, bytes, bytes], ...] = field(
        init=False, repr=False
    )
    minimum_pattern_bytes: int = field(init=False, repr=False)
    collect_locations: bool = False
    collect_spans: bool = False
    retained_artifacts: dict[str, Record] | None = field(default=None, repr=False)
    retained_failed_occurrences: dict[str, list[Record]] | None = field(
        default=None, repr=False
    )
    retained_b2_findings: list[JSON] | None = field(default=None, repr=False)
    stopped_json_captures: set[Path] = field(default_factory=set, repr=False)
    stopped_json_failures: dict[str, str] | None = field(default=None, repr=False)
    occurrences: list[Record] = field(default_factory=list)
    b2_unexpected_inventory_match: bool = field(default=False, init=False)
    b2_unexpected_inventory_channels: set[str] = field(default_factory=set, init=False)
    location_member: str | None = None
    location_path: str = ""
    location_kind: str = "byte_offset"
    encoding_path: str = ""
    inspection_locations: dict[
        tuple[bytes, int],
        tuple[tuple[str, str] | tuple[str, str, int, int], ...],
    ] = field(
        default_factory=dict,
        repr=False,  # Relative hits and optional spans replay at each owner.
    )
    protobuf_fields: dict[str, dict[int, int | bytes]] = field(
        default_factory=dict, repr=False
    )
    protobuf_values: dict[str, dict[int, list[int | bytes]]] = field(
        default_factory=dict, repr=False
    )
    json_documents: dict[tuple[str | None, str], JSON] = field(
        default_factory=dict, repr=False
    )
    decoded_values: dict[str, MP] = field(default_factory=dict, repr=False)
    unknown_values: set[tuple[str | None, str]] = field(default_factory=set, repr=False)
    unknown_refinements: dict[tuple[str | None, str], dict[str | int, MP]] = field(
        default_factory=dict, repr=False
    )
    parsed_buffers: dict[tuple[str | None, str], bytes] = field(
        default_factory=dict, repr=False
    )
    byte_owners: dict[
        tuple[str | None, str],
        list[tuple[int, int, str | None, str, str, bool]],
    ] = field(default_factory=dict, repr=False)
    member_hashes: dict[str, str] = field(default_factory=dict, repr=False)
    scanned_path: Path | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        # Location and span collection are source-owned, never artifact-selected.
        require(
            type(self.collect_spans) is bool
            and (not self.collect_spans or self.collect_locations),
            "b2u_span_collection_mode",
        )
        # Fixed search needles are not decoded-artifact results. Each artifact
        # still receives independent inspection, accounting and match reporting.
        self.canaries = dict(self.canaries)
        self.patterns = tuple(
            (
                label,
                canary.encode("ascii"),
                canary.encode("utf-16-le"),
                canary.encode("utf-16-be"),
            )
            for label, canary in self.canaries.items()
        )
        self.minimum_pattern_bytes = min(
            (len(pattern[1]) for pattern in self.patterns), default=0
        )

    def tick(self, depth: int = 0) -> None:
        self.nodes += 1
        require(self.nodes <= 100000 and depth <= 32, "decode_limit")
        require(
            time.monotonic() - self.started <= 30
            and time.monotonic() - self.case_started <= 120,
            "scanner_deadline",
        )

    def inspect(self, data: bytes, layer: int = 0) -> None:
        # Repeated journal keys/values need one encoding inspection per artifact.
        # Structural JSON/MessagePack/protobuf nodes still consume every tick.
        require(
            time.monotonic() - self.started <= 30
            and time.monotonic() - self.case_started <= 120,
            "scanner_deadline",
        )
        identity = (data, layer)
        if identity in self.inspected:
            if self.collect_locations:
                for hit in self.inspection_locations[identity]:
                    self.record_location(
                        hit[0],
                        self.encoding_path + hit[1],
                        hit[2] if len(hit) == 4 else None,
                        hit[3] if len(hit) == 4 else None,
                    )
            return
        start = len(self.occurrences)
        self.inspect_uncached(data, layer)
        relative_hits: tuple[tuple[str, str] | tuple[str, str, int, int], ...] = ()
        if self.collect_locations:
            prefix = len(self.encoding_path)
            relative_hits = tuple(
                (
                    string(item["channel"]),
                    string(item["position"])[prefix:],
                    integer(item["occurrence_start"]),
                    integer(item["occurrence_end"]),
                )
                if self.collect_spans
                else (string(item["channel"]), string(item["position"])[prefix:])
                for item in self.occurrences[start:]
            )
        cache_bytes = len(data) + sum(
            len(hit[0].encode("utf-8"))
            + len(hit[1].encode("utf-8"))
            + (16 if len(hit) == 4 else 0)
            for hit in relative_hits
        )
        if self.inspected_bytes + cache_bytes <= 4194304:
            self.inspected.add(identity)
            self.inspected_bytes += cache_bytes
            if self.collect_locations:
                self.inspection_locations[identity] = relative_hits

    def record_location(
        self,
        label: str,
        position: str,
        start: int | None = None,
        end: int | None = None,
    ) -> None:
        if self.collect_locations:
            require(len(self.occurrences) < 100000, "b2_occurrence_limit")
            occurrence: Record = {
                "channel": label,
                "container_member": self.location_member,
                "location_kind": self.location_kind,
                "location": self.location_path,
                "position": position,
            }
            if self.collect_spans:
                require(integer(end) > integer(start), "b2u_inspected_occurrence_span")
                occurrence["occurrence_start"] = start
                occurrence["occurrence_end"] = end
            self.occurrences.append(occurrence)

    def inspect_uncached(self, data: bytes, layer: int) -> None:
        self.tick()
        if len(data) >= self.minimum_pattern_bytes:
            for label, raw, little_endian, big_endian in self.patterns:
                for encoding, needle in (
                    ("ascii", raw),
                    ("utf16le", little_endian),
                    ("utf16be", big_endian),
                ):
                    offset = data.find(needle)
                    if offset >= 0:
                        self.matches.add(label)
                    if self.collect_locations:
                        while offset >= 0:
                            self.record_location(
                                label,
                                self.encoding_path + encoding + ":" + str(offset),
                                offset,
                                offset + len(needle),
                            )
                            offset = data.find(needle, offset + 1)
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
            for index, decoded in enumerate(candidates):
                if decoded != token:
                    previous = self.encoding_path
                    self.encoding_path += (
                        "candidate:" + str(match.start()) + ":" + str(index) + "/"
                    )
                    try:
                        self.inspect(decoded, layer + 1)
                    finally:
                        self.encoding_path = previous

    def text(self, data: bytes) -> None:
        # Both byte positions and decoded occurrences remain in the same traversal.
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
            parent_path, parent_kind = self.location_path, self.location_kind
            try:
                self.location_kind = "decoded_value"
                decoded_path = parent_path + "/@decode/" + encoding
                self.location_path = decoded_path
                self.inspect(decoded.encode("utf-8"))
                for match in re.finditer(r'"(?:[^"\\]|\\.)*"', decoded):
                    try:
                        value = strict_json(match.group())
                    except Invalid:
                        continue
                    if isinstance(value, str):
                        self.location_path = (
                            decoded_path + "/JSON-string/" + str(match.start())
                        )
                        self.inspect(value.encode("utf-8"))
            finally:
                self.location_path, self.location_kind = parent_path, parent_kind
        require(valid, "unsupported_text_encoding")

    def json_scalar(
        self,
        value: str,
        tokens: Iterator[re.Match[bytes]] | None,
        owner: str,
    ) -> None:
        encoded = value.encode("utf-8")
        if tokens is not None:
            token = next(tokens, None)
            require(token is not None, "b2_json_token_missing")
            assert token is not None
            # The complete JSON tree is already strictly decoded. A literal
            # token binds directly only when its UTF-8 bytes are exact and no
            # control, quote or backslash needs JSON escaping. Every other
            # representation retains the same strict scalar decoder.
            raw_token = token.group()
            literal = (
                raw_token == b'"' + encoded + b'"'
                and re.search(rb'[\x00-\x1f"\\\\]', encoded) is None
            )
            require(literal or strict_json(raw_token) == value, "b2_json_token_binding")
            self.byte_owners[(self.location_member, owner)].append(
                (
                    token.start(),
                    token.end(),
                    self.location_member,
                    self.location_path,
                    "json_pointer",
                    True,
                )
            )
        self.inspect(encoded)

    def json_value(
        self,
        value: JSON,
        depth: int = 0,
        *,
        tokens: Iterator[re.Match[bytes]] | None = None,
        owner: str = "",
    ) -> None:
        self.tick(depth)
        parent_path = self.location_path
        parent_kind = self.location_kind
        try:
            self.location_kind = "json_pointer"
            if isinstance(value, dict):
                for key, child in value.items():
                    component = key.replace("~", "~0").replace("/", "~1")
                    self.location_path = parent_path + "/" + component + "/@key"
                    self.json_scalar(key, tokens, owner)
                    self.location_path = parent_path + "/" + component
                    self.json_value(child, depth + 1, tokens=tokens, owner=owner)
                    if key == "private" and child is not None:
                        raw = string(child)
                        if raw:
                            try:
                                decoded = base64.b64decode(raw, validate=True)
                            except (ValueError, binascii.Error) as exc:
                                raise Invalid("state_private_base64") from exc
                            self.location_path += "/@private"
                            self.private(decoded, depth + 1)
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    self.location_path = parent_path + "/" + str(index)
                    self.json_value(child, depth + 1, tokens=tokens, owner=owner)
            elif isinstance(value, str):
                self.json_scalar(value, tokens, owner)
        finally:
            self.location_path = parent_path
            self.location_kind = parent_kind

    def json(self, data: bytes, state: bool = False) -> JSON:
        self.inspect(data)
        try:
            value = strict_json(data.decode("utf-8"))
        except Invalid as exc:
            if self.collect_spans and str(exc) == "malformed_json":
                # Reuse the existing bounded text/string scan. Failed JSON
                # never receives a document tree, byte owner or field exemption.
                # The same scanner retains observed decoded matches and deadline.
                self.text(data)
            raise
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
        tokens: Iterator[re.Match[bytes]] | None = None
        owner = self.location_path
        if self.collect_locations:
            identity = (self.location_member, owner)
            require(identity not in self.json_documents, "b2_json_owner")
            self.json_documents[identity] = value
            self.parsed_buffers[identity] = data
            self.byte_owners[identity] = []
            tokens = re.finditer(rb'"(?:[^"\\]|\\.)*"', data)
        self.json_value(value, tokens=tokens, owner=owner)
        require(tokens is None or next(tokens, None) is None, "b2_json_token_surplus")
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
        parent_path, parent_kind = self.location_path, self.location_kind
        owner = parent_path + "/MessagePack"
        identity = (self.location_member, owner)
        if self.collect_locations:
            require(identity not in self.parsed_buffers, "b2_messagepack_owner")
            self.parsed_buffers[identity] = data
            self.byte_owners[identity] = []

        def read(level: int, path: str) -> MP:
            self.location_path = path
            self.location_kind = "decoded_value"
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
                start = cursor.offset
                raw = cursor.take(size)
                if self.collect_locations:
                    self.byte_owners[identity].append(
                        (
                            start,
                            cursor.offset,
                            self.location_member,
                            path,
                            "decoded_value",
                            True,
                        )
                    )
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
                return [
                    read(level + 1, path + "/" + str(index)) for index in range(count)
                ]
            if 128 <= tag <= 143 or tag in (222, 223):
                count = (
                    tag - 128 if tag < 192 else cursor.number(2 if tag == 222 else 4)
                )
                require(count <= 100000, "msgpack_map_limit")
                result: dict[str | int, MP] = {}
                for index in range(count):
                    key = read(level + 1, path + "/@key/" + str(index))
                    require(type(key) in (str, int), "msgpack_map_key")
                    assert isinstance(key, (str, int))
                    require(key not in result, "msgpack_duplicate_key")
                    component = str(key).replace("~", "~0").replace("/", "~1")
                    result[key] = read(level + 1, path + "/" + component)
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
                    if self.collect_locations:
                        self.unknown_values.add((self.location_member, path))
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
                if self.collect_locations:
                    self.unknown_values.add((self.location_member, path))
                    self.unknown_refinements[(self.location_member, path)] = refinements
                return refinements
            raise Invalid("msgpack_tag")

        try:
            result = read(depth, owner)
            require(cursor.offset == len(data), "msgpack_trailing_bytes")
            if self.collect_locations:
                require(owner not in self.decoded_values, "b2_decoded_value_owner")
                self.decoded_values[owner] = result
            return result
        finally:
            self.location_path, self.location_kind = parent_path, parent_kind

    def protobuf(self, data: bytes, message: str = "Plan", depth: int = 0) -> None:
        self.tick(depth)
        parent_path, parent_kind = self.location_path, self.location_kind
        message_path = parent_path + "/" + message
        self.location_path = message_path
        self.location_kind = "decoded_value"
        identity = (self.location_member, message_path)
        if self.collect_locations:
            require(identity not in self.parsed_buffers, "b2_protobuf_buffer_owner")
            self.parsed_buffers[identity] = data
            self.byte_owners[identity] = []
        cursor = Cursor(data)
        fields: dict[int, int | bytes] = {}
        values: dict[int, list[int | bytes]] = {}
        ordinals: dict[int, int] = {}
        try:
            self.inspect(data)
            while cursor.offset < len(data):
                self.tick(depth)
                key = cursor.varint()
                number, wire = key >> 3, key & 7
                require(number in PROTO[message], "protobuf_unknown_field")
                target = PROTO[message][number]
                ordinal = ordinals.get(number, 0)
                ordinals[number] = ordinal + 1
                self.location_path = (
                    message_path + "/" + str(number) + "/" + str(ordinal)
                )
                if self.collect_locations and (
                    message in ("Variable", "Dynamic")
                    or message == "Resource"
                    and number != 11
                    or message == "Change"
                    and number not in (2, 3, 4)
                ):
                    require(ordinal == 0, "b2_protobuf_duplicate_identity")
                require(wire == (0 if target == "u" else 2), "protobuf_wire")
                if target == "u":
                    fields[number] = cursor.varint()
                    if self.collect_locations:
                        values.setdefault(number, []).append(fields[number])
                    continue
                length = cursor.varint()
                start = cursor.offset
                payload = cursor.take(length)
                fields[number] = payload
                if self.collect_locations:
                    values.setdefault(number, []).append(payload)
                    suffix = (
                        "/MessagePack"
                        if target == "msgpack"
                        else "/@private"
                        if target == "p"
                        else ""
                        if target in ("s", "h")
                        else "/" + target
                    )
                    self.byte_owners[identity].append(
                        (
                            start,
                            cursor.offset,
                            self.location_member,
                            self.location_path + suffix,
                            "decoded_value",
                            target in ("s", "h", "p"),
                        )
                    )
                if target == "s":
                    self.inspect(payload.decode("utf-8").encode("utf-8"))
                elif target == "msgpack":
                    self.msgpack(payload, depth + 1)
                elif target == "p":
                    self.location_path += "/@private"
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
            if self.collect_locations:
                require(message_path not in self.protobuf_fields, "b2_protobuf_owner")
                self.protobuf_fields[message_path] = fields
                self.protobuf_values[message_path] = values
        finally:
            self.location_path, self.location_kind = parent_path, parent_kind

    def plan(self, data: bytes) -> None:
        self.inspect(data)
        require(len(data) <= 33554432, "plan_compressed_limit")
        identity = (self.location_member, self.location_path)
        if self.collect_locations:
            require(identity not in self.parsed_buffers, "b2_plan_buffer_owner")
            self.parsed_buffers[identity] = data
            self.byte_owners[identity] = []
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
                    if self.collect_locations:
                        self.member_hashes[name] = sha256(payload)
                        if entry.compress_type == zipfile.ZIP_STORED:
                            header = data[
                                entry.header_offset : entry.header_offset + 30
                            ]
                            require(
                                len(header) == 30 and header[:4] == b"PK\x03\x04",
                                "b2_zip_original_header",
                            )
                            name_size, extra_size = struct.unpack_from(
                                "<HH", header, 26
                            )
                            start = entry.header_offset + 30 + name_size + extra_size
                            end = start + entry.file_size
                            require(
                                entry.compress_size == entry.file_size
                                and data[start:end] == payload,
                                "b2_zip_stored_original",
                            )
                            self.byte_owners[identity].append(
                                (
                                    start,
                                    end,
                                    name,
                                    "/Plan" if name == "tfplan" else "",
                                    "decoded_value"
                                    if name == "tfplan"
                                    else "json_pointer",
                                    False,
                                )
                            )
                    previous_member = self.location_member
                    previous_path = self.location_path
                    try:
                        self.location_path = "/@member_name"
                        self.inspect(name.encode("utf-8"))
                        self.location_member = name
                        self.location_path = ""
                        if name == "tfplan":
                            self.protobuf(payload)
                        elif name in ("tfstate", "tfstate-prev"):
                            self.json(payload, state=True)
                        elif name == "tfconfig/modules.json":
                            self.json(payload)
                        else:
                            self.text(payload)
                    finally:
                        self.location_member = previous_member
                        self.location_path = previous_path
        except (
            zipfile.BadZipFile,
            zlib.error,
            RuntimeError,
            EOFError,
            UnicodeError,
        ) as exc:
            raise Invalid("plan_zip_structure") from exc

    def resolved_origin(self, occurrence: Record) -> tuple[str | None, str, str] | None:
        """Resolve a hit through parsed byte spans, never through a file exemption."""
        require(self.collect_locations, "b2_location_collection_required")
        member_value = occurrence["container_member"]
        member = None if member_value is None else string(member_value)
        path = string(occurrence["location"])
        kind = string(occurrence["location_kind"])
        identity = (member, path)
        if identity not in self.parsed_buffers:
            return (member, path, kind) if path else None
        position = string(occurrence["position"]).split("/", 1)[0]
        parts = position.split(":")
        require(
            len(parts) in (2, 3) and parts[1].isdigit(),
            "b2_occurrence_position",
        )
        start = int(parts[1])
        raw = self.parsed_buffers[identity]
        if parts[0] == "candidate":
            candidate = re.compile(rb"[A-Za-z0-9_+/=%-]{16,}").match(raw, start)
            require(candidate is not None, "b2_encoded_occurrence_span")
            assert candidate is not None
            end = candidate.end()
        else:
            require(
                parts[0] in ("ascii", "utf16le", "utf16be"), "b2_occurrence_encoding"
            )
            width = 1 if parts[0] == "ascii" else 2
            end = start + width * len(self.canaries[string(occurrence["channel"])])
        for depth in range(33):
            self.tick(depth)
            require(0 <= start < end <= len(raw), "b2_occurrence_byte_range")
            owners = [
                item
                for item in self.byte_owners.get(identity, [])
                if item[0] <= start and end <= item[1]
            ]
            require(len(owners) <= 1, "b2_ambiguous_byte_origin")
            if not owners:
                return None
            first, _, member, path, kind, leaf = owners[0]
            if leaf:
                return member, path, kind
            identity = (member, path)
            if identity not in self.parsed_buffers:
                return None
            start, end = start - first, end - first
            raw = self.parsed_buffers[identity]
        raise Invalid("b2_origin_depth")

    def artifact(
        self, path: Path, *, json_output: bool = False, wire_json: bool = False
    ) -> Record:
        require(
            type(wire_json) is bool
            and (not wire_json or self.collect_spans and not json_output),
            "b2u_wire_scan_profile",
        )
        self.scanned_path = None
        self.started = time.monotonic()
        self.nodes = 0
        self.inspected.clear()
        self.inspection_locations.clear()
        self.protobuf_fields.clear()
        self.protobuf_values.clear()
        self.json_documents.clear()
        self.decoded_values.clear()
        self.unknown_values.clear()
        self.unknown_refinements.clear()
        self.parsed_buffers.clear()
        self.byte_owners.clear()
        self.member_hashes.clear()
        self.inspected_bytes = 0
        self.occurrences = []
        self.location_member = None
        self.location_path = ""
        self.location_kind = "byte_offset"
        self.encoding_path = ""
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "artifact_type")
        is_lock_info = path.name == ".terraform.tfstate.lock.info"
        is_state = not is_lock_info and (
            ".tfstate" in path.name or path.name in ("tfstate", "tfstate-prev")
        )
        is_plan = path.suffix == ".tfplan"
        limit = 33554432 if is_state or is_plan else 16777216
        require(info.st_size <= limit, "artifact_size_limit")
        raw = path.read_bytes()
        require(len(raw) == info.st_size, "artifact_changed")
        self.case_bytes += len(raw)
        require(self.case_bytes <= 134217728, "artifact_case_limit")
        previous_matches = self.matches
        self.matches = set()
        json_capture_started = False
        try:
            if self.collect_locations:
                self.location_path = "/@file_name"
                self.inspect(path.name.encode("utf-8"))
                self.location_path = ""
            if wire_json:
                require(
                    re.fullmatch(r"(request|response)-[1-8]\.http", path.name)
                    is not None
                    and path.parent.name == "inputs",
                    "b2u_wire_original_owner",
                )
                head, separator, body = raw.partition(b"\r\n\r\n")
                require(
                    bool(separator) and len(head) <= 16384 and len(body) <= 65536,
                    "b2u_wire_original_bounds",
                )
                self.inspect(raw)
                self.parsed_buffers[(None, "")] = raw
                self.byte_owners[(None, "")] = []
                if body:
                    body_start = len(head) + len(separator)
                    self.byte_owners[(None, "")].append(
                        (
                            body_start,
                            len(raw),
                            None,
                            "/@http_body",
                            "json_pointer",
                            False,
                        )
                    )
                    self.location_path = "/@http_body"
                    self.json(body)
                    self.location_path = ""
                kind = "HTTP+JSON"
            elif is_plan:
                self.plan(raw)
                kind = "TF-PLAN-v1.15.9"
            elif is_state:
                self.json(raw, state=True)
                kind = "TF-STATE-v4"
            elif (path.suffix == ".json" and raw) or json_output or is_lock_info:
                require(
                    not json_output
                    or (
                        self.collect_locations
                        and path.name
                        in (
                            "version.stdout",
                            "schema.stdout",
                            "show_plan.stdout",
                            "show_state.stdout",
                            "output.stdout",
                        )
                        and path.parent.name
                        in (
                            ("B", "N", "U", "V")
                            if self.collect_spans
                            else ("B", "N", "R", "E")
                        )
                        and path.parent.parent.name == "capture"
                    ),
                    "b2_json_capture_owner",
                )
                json_capture_started = json_output
                self.json(raw)
                kind = "JSON"
            elif path.suffix == ".jsonl":
                for line_number, line in enumerate(raw.splitlines(), 1):
                    self.location_path = "/@line/" + str(line_number)
                    self.json(line)
                self.location_path = ""
                kind = "JSON-lines"
            else:
                self.text(raw)
                kind = "text"
            matched = bool(self.matches)
            self.scanned_path = path.absolute()
        except (Invalid, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            if self.retained_failed_occurrences is not None and self.collect_locations:
                # Preserve only this original's observed prefix, before the
                # accumulated matches of earlier artifacts are restored below.
                self.retained_failed_occurrences[path.absolute().as_posix()] = [
                    dict(item) for item in self.occurrences
                ]
            if self.retained_artifacts is not None:
                self.retained_artifacts[path.absolute().as_posix()] = {
                    "logical_class": "unparsed_original",
                    "expected": True,
                    "exists": True,
                    "bytes": len(raw),
                    "sha256": sha256(raw),
                    "format": "unparsed",
                    "check": "match" if self.matches else "invalid",
                    "completeness": "incomplete",
                }
                if (
                    isinstance(exc, Invalid)
                    and str(exc) == "malformed_json"
                    and json_capture_started
                    and self.collect_locations
                    and path.absolute() in self.stopped_json_captures
                    and self.stopped_json_failures is not None
                ):
                    # Only a parent-bound, interrupted JSON capture may leave an
                    # incomplete row and continue this same final inventory walk.
                    # Its decoder failure remains an independent finalization cause.
                    self.stopped_json_failures[path.absolute().as_posix()] = str(exc)
                    return self.retained_artifacts[path.absolute().as_posix()]
            raise
        finally:
            # Decoder failure preserves both earlier and current observations.
            self.matches.update(previous_matches)
        record: Record = {
            "logical_class": re.sub(r"[^A-Za-z0-9_-]", "_", kind),
            "expected": True,
            "exists": True,
            "bytes": len(raw),
            "sha256": sha256(raw),
            "format": kind,
            "check": "match" if matched else "clear",
            "completeness": "complete",
        }
        if self.retained_artifacts is not None:
            self.retained_artifacts[path.absolute().as_posix()] = record
        return record

    def inventory(
        self,
        root: Path,
        required: set[str],
        bundle: Path,
        *,
        unsafe_tmp: bool = False,
        b2_checkpoint: str | None = None,
        b2_certificate: str | None = None,
        b2u: bool = False,
    ) -> list[JSON]:
        require(
            type(b2u) is bool
            and (not b2u or self.collect_spans and b2_checkpoint is not None),
            "b2u_inventory_selection",
        )
        origin_reader = b2u_field_origins if b2u else b2_field_origins
        finding_reader = b2u_artifact_findings if b2u else b2_artifact_findings
        b2_case: str | None = None
        if b2_checkpoint is not None:
            from contract import (
                B2_CHECKPOINT_IDS,
                B2U_CHECKPOINT_CASES,
                B2U_CHECKPOINT_IDS,
                choice,
            )

            require(
                self.collect_locations
                and not unsafe_tmp
                and b2_certificate is not None,
                "b2_inventory_profile",
            )
            selected_checkpoint = choice(
                b2_checkpoint, B2U_CHECKPOINT_IDS if b2u else B2_CHECKPOINT_IDS
            )
            b2_case = (
                B2U_CHECKPOINT_CASES[selected_checkpoint]
                if b2u
                else selected_checkpoint[:3]
            )
        else:
            require(b2_certificate is None, "b2_inventory_certificate_scope")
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
                name_occurrences = len(self.occurrences)
                self.inspect(path.name.encode("utf-8"))
                if b2_case is not None and len(self.occurrences) > name_occurrences:
                    self.b2_unexpected_inventory_match = True
                    self.b2_unexpected_inventory_channels.update(
                        string(item["channel"])
                        for item in self.occurrences[name_occurrences:]
                    )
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
                    relative = path.relative_to(root).as_posix()
                    json_capture = (
                        b2_case is not None
                        and path.name
                        in (
                            "version.stdout",
                            "schema.stdout",
                            "show_plan.stdout",
                            "show_state.stdout",
                            "output.stdout",
                        )
                        and path.parent.name
                        in (("B", "N", "U", "V") if b2u else ("B", "N", "R", "E"))
                        and path.parent.parent == root / "capture"
                    )
                    artifact_record = self.artifact(path, json_output=json_capture)
                    if b2_case is not None:
                        assert b2_checkpoint is not None and b2_certificate is not None
                        verify_snapshot_copy(
                            path, artifact_record["sha256"], artifact_record["bytes"]
                        )
                        origins = (
                            {}
                            if b2_checkpoint == b2_case + "0"
                            or artifact_record["completeness"] != "complete"
                            else origin_reader(
                                self,
                                b2_checkpoint,
                                b2_case + "/outputs/" + relative,
                                b2_certificate,
                            )
                        )
                        unexpected_here = False
                        for occurrence in self.occurrences:
                            channel = string(occurrence["channel"]).removeprefix(
                                b2_case + "_"
                            )
                            own_hazard = (
                                b2_case == "B2S"
                                and channel == "HS"
                                or b2_case in ("B2H", "B2UH")
                                and channel == "HE"
                            )
                            if (
                                not own_hazard
                                or self.resolved_origin(occurrence) not in origins
                            ):
                                self.b2_unexpected_inventory_match = True
                                unexpected_here = True
                                self.b2_unexpected_inventory_channels.add(
                                    string(occurrence["channel"])
                                )
                        if unexpected_here and self.retained_b2_findings is not None:
                            # Keep every occurrence in this affected original,
                            # using this scan's locations and parsed field owners.
                            self.retained_b2_findings.extend(
                                finding_reader(
                                    root.parent.parent,
                                    self,
                                    b2_checkpoint,
                                    b2_case + "/outputs/" + relative,
                                    artifact_record,
                                    b2_certificate,
                                    incomplete_occurrences=self.occurrences
                                    if artifact_record["completeness"] != "complete"
                                    else None,
                                )
                            )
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


def verify_snapshot_copy(path: Path, expected_hash: JSON, expected_size: JSON) -> None:
    from contract import digest

    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise Invalid("snapshot_copy_missing") from exc
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and not path.is_symlink()
        and info.st_uid == os.getuid()
        and info.st_mode & 0o777 == 0o600,
        "snapshot_copy_type",
    )
    size = integer(expected_size)
    require(
        size <= 33554432
        and info.st_size == size
        and sha256(path.read_bytes()) == digest(expected_hash),
        "snapshot_copy_changed",
    )


def copy_checkpoint_outputs(
    live: Path,
    destination: Path,
    run_root: Path,
    checkpoint: str,
    scanner: Scanner,
    bundle: Path,
    required: set[str],
    *,
    c5_case: str | None = None,
    operation_failed: bool = False,
    b2_case: str | None = None,
    b2_certificate: str | None = None,
    b2_findings: list[JSON] | None = None,
    b2_failures: list[str] | None = None,
    b2u: bool = False,
) -> tuple[list[JSON], int]:
    """Retain originals and scan each physical copy under its selected grammar."""
    from contract import (
        C5_CASES,
        C5_CHECKPOINT_IDS,
        CHECKPOINT_IDS,
        EXECUTABLE_HASHES,
        choice,
        relative_path,
        sync_directory,
    )
    from isolation import write_private

    first_apply = "LC1_apply"
    if c5_case is not None:
        choice(c5_case, C5_CASES)
        CHECKPOINT_IDS = tuple(
            item for item in C5_CHECKPOINT_IDS if item.startswith(c5_case)
        )
        first_apply = c5_case + "_B_apply"
    require(
        type(b2u) is bool
        and (not b2u or b2_case is not None and scanner.collect_spans),
        "b2u_snapshot_selection",
    )
    artifact_findings = b2u_artifact_findings if b2u else b2_artifact_findings
    if b2_case is not None:
        from contract import (
            B2_CASES,
            B2_CHECKPOINT_IDS,
            B2U_CASES,
            B2U_CHECKPOINT_CASES,
            B2U_CHECKPOINT_IDS,
        )

        choice(b2_case, B2U_CASES if b2u else B2_CASES)
        require(
            c5_case is None
            and scanner.collect_locations
            and b2_certificate is not None
            and b2_findings is not None
            and b2_failures is not None
            and live == run_root / b2_case / "outputs"
            and destination == run_root / "checkpoints" / checkpoint / "outputs",
            "b2_snapshot_profile",
        )
        CHECKPOINT_IDS = (
            tuple(
                item
                for item in B2U_CHECKPOINT_IDS
                if B2U_CHECKPOINT_CASES[item] == b2_case
            )
            if b2u
            else tuple(item for item in B2_CHECKPOINT_IDS if item.startswith(b2_case))
        )
        first_apply = b2_case + "_B_08"
        if scanner.retained_artifacts is None:
            scanner.retained_artifacts = {}
        if scanner.retained_failed_occurrences is None:
            scanner.retained_failed_occurrences = {}
    else:
        require(
            b2_certificate is None and b2_findings is None and b2_failures is None,
            "b2_snapshot_arguments_scope",
        )
    require(
        not operation_failed or c5_case is not None or b2_case is not None,
        "snapshot_failure_profile",
    )
    require(
        checkpoint in CHECKPOINT_IDS
        and not destination.exists()
        and not destination.is_relative_to(live),
        "snapshot_destination",
    )
    destination.mkdir(mode=0o700)
    device = live.stat().st_dev
    seen: dict[str, tuple[int, int, int, int, int]] = {}
    metadata: list[JSON] = []
    total = 0
    stack = [live]
    while stack:
        directory = stack.pop()
        for original in sorted(directory.iterdir()):
            info = original.lstat()
            name = relative_path(str(original.relative_to(live)))
            seen[name] = (
                info.st_ino,
                info.st_mode,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )
            require(
                info.st_dev == device and info.st_uid == os.getuid(),
                "snapshot_mount_owner",
            )
            name_hits = len(scanner.occurrences)
            scanner.inspect(name.encode())
            if b2_case is not None:
                assert b2_failures is not None
                if len(scanner.occurrences) > name_hits:
                    b2_failures.append("b2_snapshot_path_match")
                if len(seen) > 128 and "b2_snapshot_entry_limit" not in b2_failures:
                    b2_failures.append("b2_snapshot_entry_limit")
            copy = destination / name
            original_path = str(original.relative_to(run_root))
            copy_path: JSON = str(copy.relative_to(run_root))
            mirror_target: JSON = None
            mirror_hash: JSON = None
            copy_hash: JSON = None
            if stat.S_ISLNK(info.st_mode):
                target = bundle / MIRROR
                require(
                    name.endswith("providers/" + MIRROR.removeprefix("mirror/"))
                    and original.name == "linux_amd64"
                    and os.readlink(original) == "/toolchain/" + MIRROR
                    and target.resolve(strict=True) == target
                    and not target.is_symlink(),
                    "snapshot_external_link",
                )
                for item in target.rglob("*"):
                    item_info = item.lstat()
                    require(
                        not item.is_symlink()
                        and not item_info.st_mode & 0o222
                        and (item.is_dir() or item_info.st_nlink == 1),
                        "snapshot_mutable_mirror",
                    )
                binary = target / "terraform-provider-auth0_v1.56.0"
                mirror_hash = sha256(binary.read_bytes())
                require(
                    mirror_hash == EXECUTABLE_HASHES[MIRROR + "/" + binary.name],
                    "snapshot_mirror_hash",
                )
                mirror_target = os.readlink(original)
                copy_path = None
                record: Record = {
                    "logical_class": "approved_mirror_symlink",
                    "expected": True,
                    "exists": True,
                    "bytes": 0,
                    "sha256": sha256(str(mirror_target).encode()),
                    "format": "exact_readonly_mirror_link",
                    "check": "clear",
                    "completeness": "complete",
                }
            elif stat.S_ISDIR(info.st_mode):
                require(info.st_mode & 0o777 == 0o700, "snapshot_directory_mode")
                copy.mkdir(mode=0o700)
                stack.append(original)
                record = {
                    "logical_class": "directory",
                    "expected": True,
                    "exists": True,
                    "bytes": 0,
                    "sha256": None,
                    "format": "directory",
                    "check": "clear",
                    "completeness": "complete",
                }
            elif b2_case is not None:
                assert b2_certificate is not None and b2_findings is not None
                assert b2_failures is not None
                record = {
                    "logical_class": "unparsed_original",
                    "expected": name in required,
                    "exists": True,
                    "bytes": info.st_size,
                    "sha256": None,
                    "format": "unparsed",
                    "check": "invalid",
                    "completeness": "incomplete",
                }
                copy_path = None
                charged_copy = 0
                scan_begun = False
                original_metadata: Record | None = None
                try:
                    require(
                        stat.S_ISREG(info.st_mode)
                        and info.st_nlink == 1
                        and info.st_mode & 0o777 == 0o600,
                        "snapshot_file_type_mode",
                    )
                    stream_output = original.suffix in (".stdout", ".stderr")
                    limit = (
                        33554432
                        if ".tfstate" in name or name.endswith(".tfplan")
                        else 8388608
                        if stream_output
                        else 16777216
                    )
                    require(info.st_size <= limit, "snapshot_file_limit")
                    require(len(seen) <= 128, "b2_snapshot_entry_limit")
                    require(total + info.st_size <= 67108864, "b2_snapshot_size_limit")
                    descriptor = os.open(original, os.O_RDONLY | os.O_NOFOLLOW)
                    with os.fdopen(descriptor, "rb") as source:
                        raw = source.read(limit + 1)
                        require(
                            len(raw) == info.st_size
                            and os.fstat(source.fileno()).st_ino == info.st_ino,
                            "snapshot_source_race",
                        )
                    record["sha256"] = sha256(raw)
                    write_private(copy, raw)
                    copy_path = str(copy.relative_to(run_root))
                    copy_hash = sha256(raw)
                    verify_snapshot_copy(original, copy_hash, len(raw))
                    verify_snapshot_copy(copy, copy_hash, len(raw))
                    charged_copy = len(raw)
                    total += charged_copy
                    json_capture = (
                        original.parent.parent == live / "capture"
                        and original.parent.name
                        in (("B", "N", "U", "V") if b2u else ("B", "N", "R", "E"))
                        and original.name
                        in (
                            "version.stdout",
                            "schema.stdout",
                            "show_plan.stdout",
                            "show_state.stdout",
                            "output.stdout",
                        )
                    )
                    scan_begun = True
                    original_metadata = scanner.artifact(
                        original, json_output=json_capture
                    )
                    original_metadata["expected"] = name in required
                    if checkpoint != b2_case + "0":
                        b2_findings.extend(
                            artifact_findings(
                                run_root,
                                scanner,
                                checkpoint,
                                original_path,
                                original_metadata,
                                b2_certificate,
                            )
                        )
                    elif scanner.occurrences:
                        b2_failures.append("b2_initial_output_match")
                    copied_metadata = scanner.artifact(copy, json_output=json_capture)
                    copied_metadata["expected"] = name in required
                    require(
                        copied_metadata == original_metadata,
                        "b2_snapshot_independent_scan_mismatch",
                    )
                    record = dict(original_metadata)
                    snapshot: Record = {
                        **record,
                        "original_path": original_path,
                        "copy_path": copy_path,
                        "copy_sha256": copy_hash,
                        "mirror_target": None,
                        "mirror_target_sha256": None,
                    }
                    if checkpoint != b2_case + "0":
                        b2_findings.extend(
                            artifact_findings(
                                run_root,
                                scanner,
                                checkpoint,
                                string(copy_path),
                                copied_metadata,
                                b2_certificate,
                                snapshot=snapshot,
                            )
                        )
                    elif scanner.occurrences:
                        b2_failures.append("b2_initial_copy_match")
                    if original.name in ("errored.tfstate", "crash.log"):
                        b2_failures.append("b2_unexpected_recovery_artifact")
                except (Invalid, OSError, UnicodeError) as copy_failure:
                    b2_failures.append(
                        str(copy_failure)
                        if isinstance(copy_failure, Invalid)
                        else "b2_snapshot_io_or_decode"
                    )
                    observed_match = (
                        original_metadata is not None
                        and original_metadata["check"] == "match"
                        or scan_begun
                        and bool(scanner.occurrences)
                    )
                    record["completeness"] = "incomplete"
                    record["check"] = (
                        "match"
                        if observed_match and record["sha256"] is not None
                        else "invalid"
                    )
                    if checkpoint != b2_case + "0":
                        assert scanner.retained_artifacts is not None
                        assert scanner.retained_failed_occurrences is not None
                        for failed_original in (original, copy):
                            failed_name = failed_original.absolute().as_posix()
                            observed_prefix = scanner.retained_failed_occurrences.get(
                                failed_name
                            )
                            if observed_prefix:
                                try:
                                    b2_findings.extend(
                                        artifact_findings(
                                            run_root,
                                            scanner,
                                            checkpoint,
                                            failed_original.relative_to(
                                                run_root
                                            ).as_posix(),
                                            scanner.retained_artifacts[failed_name],
                                            b2_certificate,
                                            incomplete_occurrences=observed_prefix,
                                        )
                                    )
                                except (Invalid, OSError):
                                    b2_failures.append("b2_incomplete_finding_binding")
                    if os.path.lexists(copy):
                        partial = copy.lstat()
                        require(
                            stat.S_ISREG(partial.st_mode)
                            and partial.st_nlink == 1
                            and partial.st_uid == os.getuid()
                            and partial.st_mode & 0o777 == 0o600,
                            "b2_partial_snapshot_custody",
                        )
                        copy_path = str(copy.relative_to(run_root))
                        copy_hash = None
                        if partial.st_size <= 33554432:
                            partial_bytes = copy.read_bytes()
                            require(
                                len(partial_bytes) == partial.st_size,
                                "b2_partial_copy_changed",
                            )
                            copy_hash = sha256(partial_bytes)
                        total += partial.st_size - charged_copy
            else:
                require(
                    stat.S_ISREG(info.st_mode)
                    and info.st_nlink == 1
                    and info.st_mode & 0o777 == 0o600,
                    "snapshot_file_type_mode",
                )
                limit = (
                    33554432
                    if ".tfstate" in name or name.endswith(".tfplan")
                    else 16777216
                )
                require(info.st_size <= limit, "snapshot_file_limit")
                descriptor = os.open(original, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(descriptor, "rb") as source:
                    raw = source.read(limit + 1)
                    require(
                        len(raw) == info.st_size
                        and os.fstat(source.fileno()).st_ino == info.st_ino,
                        "snapshot_source_race",
                    )
                write_private(copy, raw)
                copy_hash = sha256(raw)
                verify_snapshot_copy(copy, copy_hash, len(raw))
                require(
                    sha256(original.read_bytes()) == copy_hash,
                    "snapshot_original_changed",
                )
                total += len(raw)
                require(total <= 134217728, "snapshot_size_limit")
                if name == "work/terraform.tfstate" and not raw:
                    require(
                        operation_failed
                        or CHECKPOINT_IDS.index(checkpoint)
                        < CHECKPOINT_IDS.index(first_apply),
                        "snapshot_empty_state_context",
                    )
                    record = {
                        "logical_class": "empty_state_shell",
                        "expected": False,
                        "exists": True,
                        "bytes": 0,
                        "sha256": copy_hash,
                        "format": "empty_shell",
                        "check": "clear",
                        "completeness": "complete",
                    }
                else:
                    record = scanner.artifact(copy)
                    if (
                        not operation_failed
                        and original.parent.parent.name == "capture"
                        and original.name
                        in {
                            command + ".stdout"
                            for command in (
                                "version",
                                "schema",
                                "show_plan",
                                "show_state",
                                "output",
                            )
                        }
                    ):
                        scanner.json(raw)
                    record["expected"] = name in required
                if not operation_failed and original.name in (
                    "errored.tfstate",
                    "crash.log",
                ):
                    raise Invalid("unexpected_lifecycle_recovery_artifact")
            record.update(
                {
                    "original_path": original_path,
                    "copy_path": copy_path,
                    "copy_sha256": copy_hash,
                    "mirror_target": mirror_target,
                    "mirror_target_sha256": mirror_hash,
                }
            )
            metadata.append(record)
    missing_required: set[str] = set()
    for name in required:
        if b2_case is not None and (name not in seen or not (live / name).is_file()):
            assert b2_failures is not None
            b2_failures.append("snapshot_missing_required_artifact")
            if name not in seen:
                missing_required.add(name)
                metadata.append(
                    {
                        "logical_class": "missing_required_original",
                        "expected": True,
                        "exists": False,
                        "bytes": None,
                        "sha256": None,
                        "format": "unobserved",
                        "check": "invalid",
                        "completeness": "incomplete",
                        "original_path": str((live / name).relative_to(run_root)),
                        "copy_path": None,
                        "copy_sha256": None,
                        "mirror_target": None,
                        "mirror_target_sha256": None,
                    }
                )
        else:
            require(
                name in seen and (live / name).is_file(),
                "snapshot_missing_required_artifact",
            )
    for name in (
        "work/terraform.tfstate",
        "work/terraform.tfstate.backup",
        "work/errored.tfstate",
        "work/crash.log",
        "work/.terraform.tfstate.lock.info",
    ):
        if name not in seen and name not in missing_required:
            metadata.append(
                {
                    "logical_class": "optional_absence",
                    "expected": False,
                    "exists": False,
                    "bytes": None,
                    "sha256": None,
                    "format": "optional_output",
                    "check": "absent",
                    "completeness": "complete",
                    "original_path": str((live / name).relative_to(run_root)),
                    "copy_path": None,
                    "copy_sha256": None,
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
            )
    after: dict[str, tuple[int, int, int, int, int]] = {}
    for walked_directory, subdirs, files in os.walk(live, followlinks=False):
        for name in (*subdirs, *files):
            path = Path(walked_directory) / name
            info = path.lstat()
            after[str(path.relative_to(live))] = (
                info.st_ino,
                info.st_mode,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )
    require(after == seen, "snapshot_inventory_race")
    for copied_directory, _, _ in os.walk(destination, topdown=False):
        sync_directory(Path(copied_directory))
    sync_directory(destination.parent)
    return metadata, total


def verify_registry(
    root: Path,
    raw: JSON,
    case_id: str,
    *,
    c5: bool = False,
    b2: bool = False,
    b2u: bool = False,
) -> Record:
    """Validate the selected registry against the same producer-owned originals."""
    from contract import (
        B2_CASES,
        B2_CHECKPOINT_IDS,
        B2_SUITE_CONTRACT,
        B2U_CASES,
        B2U_CHECKPOINT_CASES,
        B2U_CHECKPOINT_IDS,
        B2U_SUITE_CONTRACT,
        C5_CASES,
        C5_CHECKPOINT_IDS,
        C5_REGISTRY_SCHEMA,
        CHECKPOINT_IDS,
        REGISTRY_SCHEMA,
        choice,
        digest,
        relative_path,
    )
    from isolation import input_role

    require(
        all(type(flag) is bool for flag in (c5, b2, b2u)) and sum((c5, b2, b2u)) <= 1,
        "registry_ambiguous_profile",
    )
    require(b2 or case_id not in B2_CASES, "registry_b2_case_profile")
    require(b2u or case_id not in B2U_CASES, "registry_b2u_case_profile")
    require(
        c5 or case_id not in C5_CASES or ((b2 or b2u) and case_id == "C5C"),
        "registry_case_profile",
    )
    if b2 or b2u:
        choice(case_id, (B2U_SUITE_CONTRACT if b2u else B2_SUITE_CONTRACT).cases)
    registry = mapping(raw, ("schema", "entries"))
    schema = (
        "b2u_input_registry_v1"
        if b2u
        else "b2_input_registry_v1"
        if b2
        else C5_REGISTRY_SCHEMA
        if c5
        else REGISTRY_SCHEMA
    )
    require(registry["schema"] == schema, "registry_schema")
    entries = sequence(registry["entries"])
    require(len(entries) <= 4096, "registry_entry_limit")
    declared: Record = {}
    names: list[str] = []
    for raw_entry in entries:
        entry = mapping(
            raw_entry,
            ("path", "sha256", "type", "bytes", "producer", "checkpoint_id", "class"),
        )
        name = relative_path(entry["path"])
        require(name not in declared, "registry_duplicate_path")
        producer, classification = input_role(name, case_id)
        require(
            entry["producer"] == producer and entry["class"] == classification,
            "registry_producer_class",
        )
        kind = choice(entry["type"], ("file", "directory"))
        size = integer(entry["bytes"])
        checkpoint = entry["checkpoint_id"]
        if (
            case_id == "LC"
            or (c5 and case_id in C5_CASES)
            or (b2 and case_id in ("C5C", *B2_CASES))
            or (b2u and case_id in ("C5C", *B2U_CASES))
        ):
            checkpoints = (
                tuple(
                    item
                    for item in B2U_CHECKPOINT_IDS
                    if B2U_CHECKPOINT_CASES[item] == case_id
                )
                if case_id in B2U_CASES
                else tuple(
                    item for item in B2_CHECKPOINT_IDS if item.startswith(case_id)
                )
                if case_id in B2_CASES
                else tuple(
                    item for item in C5_CHECKPOINT_IDS if item.startswith(case_id)
                )
                if case_id in C5_CASES
                else CHECKPOINT_IDS
            )
            if checkpoint is not None:
                choice(checkpoint, checkpoints)
            if name.startswith("checkpoints/"):
                require(name.split("/")[1] == checkpoint, "registry_checkpoint_path")
        else:
            require(checkpoint is None, "registry_control_checkpoint")
        if b2u and name in ("b2u-configuration-0.json", "b2u-configuration-1.json"):
            require(kind == "file", "b2u_registry_generation_type")
            require(
                checkpoint
                == (None if name == "b2u-configuration-0.json" else case_id + "_U_01"),
                "b2u_registry_generation_producer_checkpoint",
            )
        if kind == "directory":
            require(size == 0 and entry["sha256"] is None, "registry_directory")
        else:
            require(size <= 16777216, "registry_file_limit")
            if b2u and name in ("b2u-configuration-0.json", "b2u-configuration-1.json"):
                require(size <= 65536, "b2u_registry_generation_limit")
                if name == "b2u-configuration-1.json":
                    require(
                        size == 5 and entry["sha256"] == sha256(b"null\n"),
                        "b2u_registry_null_generation",
                    )
            digest(entry["sha256"])
            require((root / name).lstat().st_size == size, "registry_file_size")
        declared[name] = entry["sha256"]
        names.append(name)
    require(names == sorted(names), "registry_canonical_order")
    if b2u and "b2u-configuration-1.json" in declared:
        require(
            "b2u-configuration-0.json" in declared,
            "b2u_registry_missing_predecessor",
        )
    verify_input_inventory(root, declared)
    return registry


def registry_extends(
    previous: Record,
    current: Record,
    *,
    c5: bool = False,
    b2: bool = False,
    b2u: bool = False,
) -> None:
    from contract import C5_REGISTRY_SCHEMA, REGISTRY_SCHEMA, relative_path

    require(
        all(type(flag) is bool for flag in (c5, b2, b2u)) and sum((c5, b2, b2u)) <= 1,
        "registry_ambiguous_profile",
    )
    generations: list[Record] = []
    schema = (
        "b2u_input_registry_v1"
        if b2u
        else "b2_input_registry_v1"
        if b2
        else C5_REGISTRY_SCHEMA
        if c5
        else REGISTRY_SCHEMA
    )
    for raw in (previous, current):
        registry = mapping(raw, ("schema", "entries"))
        require(registry["schema"] == schema, "registry_generation_schema")
        entries = sequence(registry["entries"])
        require(len(entries) <= 4096, "registry_generation_limit")
        indexed: Record = {}
        for item in entries:
            entry = mapping(
                item,
                (
                    "path",
                    "sha256",
                    "type",
                    "bytes",
                    "producer",
                    "checkpoint_id",
                    "class",
                ),
            )
            name = relative_path(entry["path"])
            require(name not in indexed, "registry_generation_duplicate")
            indexed[name] = entry
        require(list(indexed) == sorted(indexed), "registry_generation_order")
        generations.append(indexed)
    before, after = generations
    require(
        all(after.get(path) == item for path, item in before.items()),
        "registry_not_append_only",
    )


def state_binding(path: Path, *, allow_empty: bool = False) -> Record:
    from contract import RESOURCE_ADDRESSES, STATE_KEYS, validate_state_binding

    try:
        info = path.lstat()
    except FileNotFoundError:
        value: Record = {key: None for key in STATE_KEYS}
        value.update({"exists": False, "format": "absent"})
        return validate_state_binding(value)
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and not path.is_symlink()
        and info.st_uid == os.getuid()
        and info.st_mode & 0o777 == 0o600
        and info.st_size <= 33554432,
        "state_original_type",
    )
    raw = path.read_bytes()
    require(len(raw) == info.st_size, "state_original_changed")
    if not raw:
        require(allow_empty, "unexpected_empty_resource_state")
        value = {key: None for key in STATE_KEYS}
        value.update(
            {"exists": True, "format": "empty_shell", "bytes": 0, "sha256": sha256(raw)}
        )
        return validate_state_binding(value)
    document = mapping(strict_json(raw))
    require(
        integer(document.get("version")) == 4
        and document.get("terraform_version") == TF_VERSION
        and document.get("outputs") == {},
        "resource_state_format",
    )
    resources = sequence(document.get("resources"))
    require(len(resources) == 2, "resource_state_count")
    ids: Record = {}
    marker: JSON = None
    for raw_resource in resources:
        resource = mapping(raw_resource)
        require(
            resource.get("mode") == "managed"
            and resource.get("name") == "synthetic"
            and resource.get("module") is None,
            "resource_state_scope",
        )
        address = string(resource.get("type")) + ".synthetic"
        require(
            address in RESOURCE_ADDRESSES and address not in ids,
            "resource_state_address",
        )
        instances = sequence(resource.get("instances"))
        require(len(instances) == 1, "resource_state_instances")
        instance = mapping(instances[0])
        require(
            instance.get("deposed") is None
            and instance.get("status") is None
            and instance.get("index_key") is None,
            "resource_state_recovery",
        )
        attributes = mapping(instance.get("attributes"))
        ids[address] = string(attributes.get("id"))
        if address == RESOURCE_ADDRESSES[1]:
            marker = integer(attributes.get("client_secret_wo_version"), 1)
            require(
                attributes.get("authentication_method") == "client_secret_basic"
                and attributes.get("client_id") == "gmi-synthetic-client",
                "resource_credentials_identity",
            )
            require(
                attributes.get("client_secret") is None
                and attributes.get("client_secret_wo") is None,
                "resource_secret_field",
            )
    return validate_state_binding(
        {
            "exists": True,
            "format": "tfstate_v4",
            "sha256": sha256(raw),
            "bytes": len(raw),
            "lineage": document.get("lineage"),
            "serial": document.get("serial"),
            "marker": marker,
            "resource_ids": ids,
        }
    )


def b2_field_origins(
    scanner: Scanner,
    checkpoint: str,
    original_ref: str,
    certificate: str,
) -> dict[tuple[str | None, str, str], str]:
    """Retain the exact original B2 diagnostic field vocabulary."""
    return _key_material_field_origins(
        scanner, checkpoint, original_ref, certificate, configured_removal=False
    )


def b2u_field_origins(
    scanner: Scanner,
    checkpoint: str,
    original_ref: str,
    certificate: str,
) -> dict[tuple[str | None, str, str], str]:
    """Resolve configured HE through the observed new command and field owners."""
    return _key_material_field_origins(
        scanner, checkpoint, original_ref, certificate, configured_removal=True
    )


def _key_material_field_origins(
    scanner: Scanner,
    checkpoint: str,
    original_ref: str,
    certificate: str,
    *,
    configured_removal: bool,
) -> dict[tuple[str | None, str, str], str]:
    """Derive diagnostic fields from the selected chain and the same parsed owners."""
    from contract import (
        B2_COMMANDS,
        B2_PLAN_FILES,
        B2_STAGES,
        B2U_COMMANDS,
        B2U_PLAN_FILES,
        B2U_STAGES,
        b2_command,
        b2u_command,
        relative_path,
    )
    from synthetic_api import b2_pem

    row = (b2u_command if configured_removal else b2_command)(checkpoint)
    commands = B2U_COMMANDS if configured_removal else B2_COMMANDS
    plan_files = B2U_PLAN_FILES if configured_removal else B2_PLAN_FILES
    stages = B2U_STAGES if configured_removal else B2_STAGES[row.case_id]
    require(
        scanner.collect_locations and (not configured_removal or scanner.collect_spans),
        "b2_field_location_collection",
    )
    prefix = row.case_id + "/outputs/"
    input_prefix = row.case_id + "/inputs/"
    input_origin = configured_removal and relative_path(original_ref).startswith(
        input_prefix
    )
    require(
        input_origin or relative_path(original_ref).startswith(prefix),
        "b2_field_original_owner",
    )
    name = original_ref.removeprefix(input_prefix if input_origin else prefix)
    result: dict[tuple[str | None, str, str], str] = {}
    channel = (
        "HS"
        if row.case_id == "B2S"
        else "HE"
        if row.case_id in ("B2H", "B2UH")
        else None
    )
    if channel is None:
        return result
    marker = scanner.canaries.get(
        row.case_id + "_" + channel, scanner.canaries.get(channel)
    )
    require(marker is not None, "b2_field_marker_missing")
    assert marker is not None
    expected_pem = b2_pem(marker)
    if input_origin:
        from contract import B2U_REQUEST_ROWS, b2u_epoch, validate_b2u_effect
        from synthetic_api import b2_create_request

        own_commands = tuple(item for item in commands if item.case_id == row.case_id)
        wire_match = re.fullmatch(r"(request|response)-([1-8])\.http", name)
        effect_match = re.fullmatch(r"effect-([1-3])\.json", name)
        generation = name in ("b2u-configuration-0.json", "b2u-configuration-1.json")
        require(
            generation or wire_match is not None or effect_match is not None,
            "b2u_field_input_owner",
        )
        if wire_match is not None:
            number = int(wire_match[2])
            producer_checkpoint = next(
                item[2]
                for item in B2U_REQUEST_ROWS
                if item[0] == row.case_id and item[1] == number
            )
            require(
                own_commands.index(b2u_command(producer_checkpoint))
                <= own_commands.index(row),
                "b2u_future_input_origin",
            )
        if effect_match is not None:
            producer_checkpoint = row.case_id + (
                "_B_08" if effect_match[1] == "1" else "_U_03"
            )
            require(
                own_commands.index(b2u_command(producer_checkpoint))
                <= own_commands.index(row),
                "b2u_future_effect_origin",
            )
        if name == "b2u-configuration-1.json":
            require(b2u_epoch(checkpoint) == 1, "b2u_future_generation_origin")
        if name == "b2u-configuration-0.json":
            value = mapping(scanner.json_documents.get((None, "")))
            if value == {"cert": expected_pem}:
                result[(None, "/cert", "json_pointer")] = "configuration"
        elif name == "request-1.http":
            value = mapping(scanner.json_documents.get((None, "/@http_body")))
            if value == b2_create_request({"cert": expected_pem}):
                result[(None, "/@http_body/encryption_key/cert", "json_pointer")] = (
                    "wire_request"
                )
        elif name == "effect-1.json":
            effect = validate_b2u_effect(scanner.json_documents.get((None, "")))
            require(
                effect["case_id"] == row.case_id and effect["revision"] == 1,
                "b2u_field_effect_identity",
            )
            if mapping(effect["after"]).get("encryption_key") == {"cert": expected_pem}:
                result[(None, "/after/encryption_key/cert", "json_pointer")] = (
                    "service_effect"
                )
        return result

    def add(
        attributes: JSON,
        path: str,
        stage: str | None,
        origin: str,
        member: str | None = None,
        kind: str = "json_pointer",
    ) -> None:
        values = mapping(attributes)
        if channel == "HS" and stage == "N":
            signing = values.get("signing_keys")
            if signing == [{"cert": certificate, "private_key": expected_pem}]:
                result[(member, path + "/signing_keys/0/private_key", kind)] = origin
        if (
            channel == "HE"
            and stage in (("B", "N") if configured_removal else ("B", "N", "R"))
            and values.get("encryption_key") == {"cert": expected_pem}
        ):
            result[(member, path + "/encryption_key/cert", kind)] = origin

    def state(raw: JSON, member: str | None, stage: str | None, origin: str) -> None:
        document = mapping(raw)
        require(
            document.get("version") == 4
            and document.get("terraform_version") == TF_VERSION,
            "b2_field_state_format",
        )
        resources = sequence(document.get("resources"))
        if not resources:
            return
        require(len(resources) == 1, "b2_field_state_resource_count")
        resource = mapping(resources[0])
        require(
            resource.get("mode") == "managed"
            and resource.get("type") == "auth0_client"
            and resource.get("name") == "synthetic"
            and resource.get("provider")
            == 'provider["registry.terraform.io/auth0/auth0"]'
            and "module" not in resource,
            "b2_field_state_resource",
        )
        instances = sequence(resource.get("instances"))
        require(len(instances) == 1, "b2_field_state_instance_count")
        instance = mapping(instances[0])
        require(
            not any(key in instance for key in ("deposed", "status", "index_key")),
            "b2_field_state_instance",
        )
        add(
            instance.get("attributes"),
            "/resources/0/instances/0/attributes",
            stage,
            origin,
            member,
        )

    def projected(raw: JSON, path: str, stage: str, origin: str) -> None:
        values = mapping(raw)
        root = mapping(values.get("root_module", {}))
        resources = sequence(root.get("resources", []))
        require(not root.get("child_modules"), "b2_field_child_module")
        if not resources:
            return
        require(len(resources) == 1, "b2_field_projected_count")
        resource = mapping(resources[0])
        require(
            resource.get("address") == "auth0_client.synthetic"
            and resource.get("mode") == "managed"
            and resource.get("type") == "auth0_client"
            and resource.get("name") == "synthetic"
            and resource.get("provider_name") == "registry.terraform.io/auth0/auth0"
            and "index" not in resource,
            "b2_field_projected_identity",
        )
        add(
            resource.get("values"),
            path + "/root_module/resources/0/values",
            stage,
            origin,
        )

    own_rows = tuple(item for item in commands if item.case_id == row.case_id)
    applied = [
        item.stage
        for item in own_rows[: own_rows.index(row) + 1]
        if item.command == "apply"
    ]
    current_stage = applied[-1] if applied else None
    plan_stage = next(
        (stage for stage, filename in plan_files.items() if name == "work/" + filename),
        None,
    )
    capture_stage = next(
        (
            stage
            for stage in stages
            if name
            in (
                "capture/" + stage + "/show_plan.stdout",
                "capture/" + stage + "/show_state.stdout",
            )
        ),
        None,
    )
    if plan_stage is not None or capture_stage is not None:
        stage = plan_stage if plan_stage is not None else capture_stage
        assert stage is not None
        require(
            stages.index(stage) <= stages.index(row.stage),
            "b2_future_artifact_stage",
        )
        producer_command = (
            "plan"
            if plan_stage is not None
            else "show_state"
            if name.endswith("/show_state.stdout")
            else "show_plan"
        )
        producer = next(
            item
            for item in own_rows
            if item.stage == stage and item.command == producer_command
        )
        require(
            own_rows.index(producer) <= own_rows.index(row),
            "b2_future_artifact_command",
        )
    if name in ("work/terraform.tfstate", "work/terraform.tfstate.backup"):
        backup = name.endswith(".backup")
        hazard_stage = (
            (
                "N"
                if current_stage in ("U", "V")
                else "B"
                if current_stage == "N"
                else None
            )
            if configured_removal and backup
            else "N"
            if backup and row.case_id == "B2S" and current_stage == "R"
            else "B"
            if backup and row.case_id == "B2H" and current_stage is not None
            else None
            if backup
            else current_stage
        )
        state(
            scanner.json_documents.get((None, "")),
            None,
            hazard_stage,
            "backup" if backup else "state",
        )
    elif capture_stage is not None:
        document = mapping(scanner.json_documents.get((None, "")))
        require(
            document.get("terraform_version") == TF_VERSION, "b2_field_json_version"
        )
        if name.endswith("/show_state.stdout"):
            projected(document.get("values"), "/values", capture_stage, "state")
        else:
            previous_stage = (
                None
                if capture_stage == "B"
                else stages[stages.index(capture_stage) - 1]
            )
            if channel == "HE" and (
                not configured_removal or capture_stage in ("B", "N")
            ):
                variables = mapping(document.get("variables"))
                variable = mapping(variables.get("b2_encryption_config"))
                if variable.get("value") == {"cert": expected_pem}:
                    result[
                        (
                            None,
                            "/variables/b2_encryption_config/value/cert",
                            "json_pointer",
                        )
                    ] = "plan_variable"
            projected(
                document.get("planned_values"),
                "/planned_values",
                capture_stage,
                "plan_value",
            )
            if document.get("prior_state") is not None:
                prior = mapping(document["prior_state"])
                projected(
                    prior.get("values"),
                    "/prior_state/values",
                    "N"
                    if configured_removal and capture_stage == "U"
                    else capture_stage,
                    "plan_previous"
                    if configured_removal and capture_stage == "U"
                    else "state",
                )
            for key in ("resource_changes", "resource_drift"):
                changes = sequence(document.get(key, []))
                require(len(changes) <= 1, "b2_field_change_count")
                for change in changes:
                    resource = mapping(change)
                    require(
                        resource.get("address") == "auth0_client.synthetic"
                        and resource.get("mode") == "managed"
                        and resource.get("type") == "auth0_client"
                        and resource.get("name") == "synthetic"
                        and resource.get("provider_name")
                        == "registry.terraform.io/auth0/auth0",
                        "b2_field_change_identity",
                    )
                    detail = mapping(resource.get("change"))
                    for side in ("before", "after"):
                        if detail.get(side) is None:
                            continue
                        prior_value = side == "before" and (
                            key == "resource_drift"
                            or configured_removal
                            and capture_stage == "U"
                            and key == "resource_changes"
                        )
                        add(
                            detail[side],
                            "/" + key + "/0/change/" + side,
                            previous_stage if prior_value else capture_stage,
                            "plan_previous" if prior_value else "plan_value",
                        )
    elif plan_stage is not None:
        previous_stage = (
            None if plan_stage == "B" else stages[stages.index(plan_stage) - 1]
        )
        for member, stage, origin in (
            (
                "tfstate",
                "N"
                if configured_removal and plan_stage == "U"
                else plan_stage
                if plan_stage != "B"
                else None,
                "state",
            ),
            ("tfstate-prev", previous_stage, "plan_previous"),
        ):
            state(scanner.json_documents.get((member, "")), member, stage, origin)
        # Binary dynamic-value fields are admitted only by their typed owners.
        variable_names = [
            fields.get(1)
            for path, fields in scanner.protobuf_fields.items()
            if re.fullmatch(r"/Plan/2/[0-9]+/Variable", path)
        ]
        require(
            all(isinstance(name, bytes) and bool(name) for name in variable_names)
            and len(set(variable_names)) == len(variable_names),
            "b2_binary_variable_identity",
        )
        for owner, decoded in scanner.decoded_values.items():
            if (
                channel == "HE"
                and (not configured_removal or plan_stage in ("B", "N"))
                and re.fullmatch(
                    r"/Plan/2/[0-9]+/Variable/2/0/Dynamic/1/0/MessagePack", owner
                )
            ):
                variable_owner = owner.split("/Variable/", 1)[0] + "/Variable"
                identity = scanner.protobuf_fields[variable_owner]
                if (
                    identity.get(1) == b"b2_encryption_config"
                    and isinstance(decoded, list)
                    and len(decoded) == 2
                    and decoded[0] == b'["object",{"cert":"string"}]'
                    and decoded[1] == {"cert": expected_pem}
                ):
                    result[("tfplan", owner + "/1/cert", "decoded_value")] = (
                        "plan_variable"
                    )
            resource_match = re.fullmatch(
                r"(/Plan/(3|18)/0/Resource)/9/0/Change/2/([01])/Dynamic/1/0/MessagePack",
                owner,
            )
            if resource_match is None or not isinstance(decoded, dict):
                continue
            resource_owner, group, ordinal = resource_match.groups()
            identity = scanner.protobuf_fields[resource_owner]
            require(
                identity.get(13) == b"auth0_client.synthetic"
                and identity.get(8) == b'provider["registry.terraform.io/auth0/auth0"]',
                "b2_field_binary_resource",
            )
            change_owner = resource_owner + "/9/0/Change"
            action = scanner.protobuf_fields[change_owner].get(1, 0)
            expected_action = (
                3
                if configured_removal and group == "3" and plan_stage == "U"
                else 3
                if group == "18"
                and (plan_stage == "N" if configured_removal else plan_stage != "B")
                else 1
                if group == "3" and plan_stage == "B"
                else 0
                if group == "3" and plan_stage == "N"
                else None
            )
            value_owners = [
                path
                for path in scanner.decoded_values
                if re.fullmatch(
                    re.escape(change_owner) + r"/2/[0-9]+/Dynamic/1/0/MessagePack", path
                )
            ]
            require(
                expected_action is not None
                and action == expected_action
                and len(value_owners)
                == (
                    2
                    if group == "18" or configured_removal and plan_stage == "U"
                    else 1
                ),
                "b2_binary_field_action",
            )
            prior_value = ordinal == "0" and (
                group == "18" or configured_removal and plan_stage == "U"
            )
            add(
                cast(JSON, decoded),
                owner,
                previous_stage if prior_value else plan_stage,
                "plan_previous" if prior_value else "plan_value",
                "tfplan",
                "decoded_value",
            )
    return result


def b2_artifact_findings(
    root: Path,
    scanner: Scanner,
    checkpoint: str,
    artifact_ref: str,
    metadata: Record,
    certificate: str,
    *,
    snapshot: Record | None = None,
    incomplete_occurrences: list[Record] | None = None,
    outer_artifact: bool = False,
) -> list[JSON]:
    """Preserve the old finding vocabulary, including interrupted originals."""
    return _key_material_artifact_findings(
        root,
        scanner,
        checkpoint,
        artifact_ref,
        metadata,
        certificate,
        snapshot=snapshot,
        incomplete_occurrences=incomplete_occurrences,
        outer_artifact=outer_artifact,
        configured_removal=False,
    )


def b2u_artifact_findings(
    root: Path,
    scanner: Scanner,
    checkpoint: str,
    artifact_ref: str,
    metadata: Record,
    certificate: str,
    *,
    snapshot: Record | None = None,
    incomplete_occurrences: list[Record] | None = None,
    outer_artifact: bool = False,
) -> list[JSON]:
    """Retain every new-family occurrence and its observed byte or decoded span."""
    return _key_material_artifact_findings(
        root,
        scanner,
        checkpoint,
        artifact_ref,
        metadata,
        certificate,
        snapshot=snapshot,
        incomplete_occurrences=incomplete_occurrences,
        outer_artifact=outer_artifact,
        configured_removal=True,
    )


def _key_material_artifact_findings(
    root: Path,
    scanner: Scanner,
    checkpoint: str,
    artifact_ref: str,
    metadata: Record,
    certificate: str,
    *,
    snapshot: Record | None,
    incomplete_occurrences: list[Record] | None,
    outer_artifact: bool,
    configured_removal: bool,
) -> list[JSON]:
    """Bind complete findings or a strictly incomplete observed prefix."""
    from contract import (
        b2_command,
        b2u_command,
        digest,
        relative_path,
        validate_b2_finding,
        validate_b2u_finding,
    )

    row = (b2u_command if configured_removal else b2_command)(checkpoint)
    finding_validator = (
        validate_b2u_finding if configured_removal else validate_b2_finding
    )
    origin_reader = b2u_field_origins if configured_removal else b2_field_origins
    require(
        not configured_removal or scanner.collect_spans, "b2u_finding_spans_required"
    )
    artifact_ref = relative_path(artifact_ref)
    incomplete = incomplete_occurrences is not None
    require(
        not outer_artifact
        or (
            not incomplete
            and snapshot is None
            and Path(artifact_ref).parent == Path(row.case_id)
        ),
        "b2_finding_outer_owner",
    )
    require(
        scanner.collect_locations
        and metadata.get("exists") is True
        and metadata.get("completeness") == ("incomplete" if incomplete else "complete")
        and (
            snapshot is None
            and metadata.get("format") == "unparsed"
            and metadata.get("check") == "match"
            if incomplete
            else scanner.scanned_path == (root / artifact_ref).absolute()
        ),
        "b2_finding_complete_original",
    )
    artifact_hash = digest(metadata.get("sha256"))
    verify_snapshot_copy(root / artifact_ref, artifact_hash, metadata.get("bytes"))
    if (None, "") in scanner.parsed_buffers:
        require(
            sha256(scanner.parsed_buffers[(None, "")]) == artifact_hash,
            "b2_finding_parsed_original_hash",
        )
    original_ref = artifact_ref
    if snapshot is not None:
        require(
            all(
                snapshot.get(key) == metadata.get(key)
                for key in (
                    "logical_class",
                    "expected",
                    "exists",
                    "bytes",
                    "sha256",
                    "format",
                    "check",
                    "completeness",
                )
            )
            and snapshot.get("copy_path") == artifact_ref
            and snapshot.get("copy_sha256") == artifact_hash
            and snapshot.get("mirror_target") is None
            and snapshot.get("mirror_target_sha256") is None,
            "b2_finding_snapshot_hash",
        )
        original_ref = relative_path(snapshot.get("original_path"))
        prefix = row.case_id + "/outputs/"
        require(
            original_ref.startswith(prefix)
            and artifact_ref
            == "checkpoints/"
            + checkpoint
            + "/outputs/"
            + original_ref.removeprefix(prefix),
            "b2_finding_snapshot_owner",
        )
    resolved_occurrences: list[tuple[str | None, str, str] | None] = []
    try:
        origins = (
            {}
            if incomplete or outer_artifact
            else origin_reader(scanner, checkpoint, original_ref, certificate)
        )
        if configured_removal and not incomplete:
            resolved_occurrences = [
                scanner.resolved_origin(item) for item in scanner.occurrences
            ]
    except Invalid:
        if configured_removal and not incomplete and scanner.occurrences:
            # Parsing can succeed before structural or byte-owner validation fails.
            # Retain that observed prefix for the same existing failure publisher.
            if scanner.retained_failed_occurrences is None:
                scanner.retained_failed_occurrences = {}
            if scanner.retained_artifacts is None:
                scanner.retained_artifacts = {}
            key = (root / artifact_ref).absolute().as_posix()
            scanner.retained_failed_occurrences[key] = [
                dict(item) for item in scanner.occurrences
            ]
            scanner.retained_artifacts[key] = {
                **metadata,
                "logical_class": "unparsed_original",
                "format": "unparsed",
                "check": "match",
                "completeness": "incomplete",
            }
        raise
    findings: list[JSON] = []
    occurrences = (
        scanner.occurrences
        if incomplete_occurrences is None
        else incomplete_occurrences
    )
    for index, occurrence in enumerate(occurrences):
        channel = string(occurrence["channel"])
        own = channel.removeprefix(row.case_id + "_")
        expected_channel = (
            row.case_id == "B2S"
            and own == "HS"
            or row.case_id in ("B2H", "B2UH")
            and own == "HE"
        )
        resolved = (
            None
            if incomplete
            else resolved_occurrences[index]
            if configured_removal
            else scanner.resolved_origin(occurrence)
        )
        expected = expected_channel and resolved in origins
        origin = (
            origins[resolved] if expected and resolved is not None else "unexpected"
        )
        hazardous = channel in (
            ("HE", "B2UH_HE")
            if configured_removal
            else ("HS", "HE", "B2S_HS", "B2H_HE")
        )
        location = (
            string(occurrence["location"])
            + "|"
            + string(occurrence["position"])
            + "|occurrence:"
            + str(index)
        )
        if resolved is not None:
            location += "|field:" + resolved[1]
        finding = finding_validator(
            {
                "case_id": row.case_id,
                "stage_id": row.stage,
                "command_id": checkpoint,
                "channel": own,
                "artifact_ref": artifact_ref,
                "artifact_sha256": artifact_hash,
                "container_member": (
                    occurrence["container_member"]
                    if configured_removal
                    else resolved[0]
                    if resolved is not None
                    else occurrence["container_member"]
                ),
                "location_kind": occurrence["location_kind"],
                "location": location,
                "origin": "exact_copy" if expected and snapshot is not None else origin,
                "origin_ref": original_ref if expected else None,
                **(
                    {
                        "occurrence_start": integer(occurrence.get("occurrence_start")),
                        "occurrence_end": integer(occurrence.get("occurrence_end"), 1),
                    }
                    if configured_removal
                    else {}
                ),
                "expected": expected,
                "disposition": (
                    "expected_hazard"
                    if expected
                    else "unexpected_hazard"
                    if hazardous
                    else "forbidden_secret"
                ),
            }
        )
        findings.append(finding)
    require(
        (metadata.get("check") == "match") is bool(findings),
        "b2_finding_match_inventory",
    )
    return findings


def b2u_original_findings_from_copy(
    scanner: Scanner,
    checkpoint: str,
    snapshot: Record,
    copied_findings: list[JSON],
    certificate: str,
) -> list[JSON]:
    """Project original occurrences from the verified, byte-identical sealed copy."""
    from contract import relative_path, validate_b2u_finding

    original = relative_path(snapshot["original_path"])
    require(
        snapshot["sha256"] == snapshot["copy_sha256"]
        and len(copied_findings) == len(scanner.occurrences),
        "b2u_original_copy_occurrence_binding",
    )
    origins = b2u_field_origins(scanner, checkpoint, original, certificate)
    projected: list[JSON] = []
    for occurrence, raw in zip(scanner.occurrences, copied_findings, strict=True):
        finding = validate_b2u_finding(raw)
        require(
            finding["artifact_ref"] == snapshot["copy_path"]
            and finding["artifact_sha256"] == snapshot["sha256"],
            "b2u_original_copy_finding_binding",
        )
        resolved = scanner.resolved_origin(occurrence)
        if finding["expected"]:
            require(
                resolved in origins
                and finding["origin"] == "exact_copy"
                and finding["origin_ref"] == original,
                "b2u_original_copy_field_origin",
            )
        projected.append(
            validate_b2u_finding(
                {
                    **finding,
                    "artifact_ref": original,
                    "origin": origins[resolved]
                    if finding["expected"] and resolved is not None
                    else "unexpected",
                }
            )
        )
    return projected


def b2u_scan_input_originals(
    run_root: Path,
    checkpoint: str,
    registry: Record,
    scan_canaries: dict[str, str],
    certificate: str,
    findings: list[JSON],
    failures: list[str],
) -> set[str]:
    """Scan registered configuration and wire custody through the same parser."""
    from contract import b2u_command, relative_path

    case = b2u_command(checkpoint).case_id
    custody_channels = {"T", "G", case + "_T", case + "_G"}
    channels = {
        name: value
        for name, value in scan_canaries.items()
        if name not in custody_channels
    }
    scanner = Scanner(
        channels,
        collect_locations=True,
        collect_spans=True,
        retained_artifacts={},
        retained_failed_occurrences={},
    )
    available: set[str] = set()
    entries = sequence(mapping(registry, ("schema", "entries"))["entries"])
    require(registry["schema"] == "b2u_input_registry_v1", "b2u_input_scan_registry")
    seen: set[str] = set()
    for raw_entry in entries:
        entry = mapping(
            raw_entry,
            ("path", "sha256", "type", "bytes", "producer", "checkpoint_id", "class"),
        )
        name = relative_path(entry["path"])
        require(name not in seen, "b2u_input_scan_duplicate")
        seen.add(name)
        wire = re.fullmatch(r"(request|response)-[1-8]\.http", name) is not None
        selected = (
            wire
            or name in ("b2u-configuration-0.json", "b2u-configuration-1.json")
            or re.fullmatch(r"effect-[1-3]\.json", name) is not None
        )
        if not selected:
            continue
        require(entry["type"] == "file", "b2u_input_scan_original_type")
        original = case + "/inputs/" + name
        path = run_root / original
        scan_begun = False
        try:
            verify_snapshot_copy(path, entry["sha256"], entry["bytes"])
            scan_begun = True
            metadata = scanner.artifact(path, wire_json=wire)
            require(
                metadata["bytes"] == entry["bytes"]
                and metadata["sha256"] == entry["sha256"]
                and metadata["completeness"] == "complete",
                "b2u_input_scan_original_changed",
            )
            findings.extend(
                b2u_artifact_findings(
                    run_root,
                    scanner,
                    checkpoint,
                    original,
                    metadata,
                    certificate,
                )
            )
            available.add(original)
        except (Invalid, OSError, UnicodeError) as exc:
            failures.append(
                str(exc) if isinstance(exc, Invalid) else "b2u_input_scan_io_or_decode"
            )
            assert scanner.retained_artifacts is not None
            assert scanner.retained_failed_occurrences is not None
            key = path.absolute().as_posix()
            partial = scanner.retained_failed_occurrences.get(key)
            if scan_begun and partial:
                try:
                    findings.extend(
                        b2u_artifact_findings(
                            run_root,
                            scanner,
                            checkpoint,
                            original,
                            scanner.retained_artifacts[key],
                            certificate,
                            incomplete_occurrences=partial,
                        )
                    )
                except (Invalid, OSError):
                    failures.append("b2u_input_scan_incomplete_finding_binding")
    return available


def b2u_require_hazard_evidence(
    checkpoint: str,
    findings: list[JSON],
    available_originals: set[str],
) -> None:
    """Require the configured, prior-value and chronological hazard originals."""
    from contract import (
        B2U_COMMANDS,
        B2U_PLAN_FILES,
        Failure,
        b2u_command,
        validate_b2u_finding,
    )

    row = b2u_command(checkpoint)
    checked = [validate_b2u_finding(item) for item in findings]
    require(
        all(item["command_id"] == checkpoint for item in checked),
        "b2u_hazard_checkpoint_owner",
    )
    if any(item["expected"] is False for item in checked):
        raise Failure("b2u_unexpected_output_secret")
    if row.case_id != "B2UH":
        return
    own_rows = tuple(item for item in B2U_COMMANDS if item.case_id == row.case_id)
    observed = own_rows[: own_rows.index(row) + 1]
    requirements: list[tuple[str, str | None, str]] = [
        (row.case_id + "/inputs/b2u-configuration-0.json", None, "/cert"),
    ]

    def need(name: str, member: str | None, pointer: str) -> None:
        requirements.append((row.case_id + "/outputs/" + name, member, pointer))

    field_name = "/encryption_key/cert"
    state_pointer = "/resources/0/instances/0/attributes" + field_name
    value_pointer = "/root_module/resources/0/values" + field_name
    dynamic = "/Resource/9/0/Change/2/"
    for command in observed:
        stage = command.stage
        if command.checkpoint.endswith("_B_08"):
            requirements.extend(
                (
                    (
                        row.case_id + "/inputs/request-1.http",
                        None,
                        "/@http_body/encryption_key/cert",
                    ),
                    (
                        row.case_id + "/inputs/effect-1.json",
                        None,
                        "/after/encryption_key/cert",
                    ),
                )
            )
        if command.command == "plan" and stage != "V":
            name = "work/" + B2U_PLAN_FILES[stage]
            if stage in ("B", "N"):
                need(
                    name,
                    "tfplan",
                    "/Plan/2/*/Variable/2/0/Dynamic/1/0/MessagePack/1/cert",
                )
            need(
                name,
                "tfplan",
                "/Plan/3/0" + dynamic + "0/Dynamic/1/0/MessagePack" + field_name,
            )
            if stage in ("N", "U"):
                need(name, "tfstate", state_pointer)
                need(name, "tfstate-prev", state_pointer)
            if stage == "N":
                for side in ("0", "1"):
                    need(
                        name,
                        "tfplan",
                        "/Plan/18/0"
                        + dynamic
                        + side
                        + "/Dynamic/1/0/MessagePack"
                        + field_name,
                    )
        elif command.command == "show_plan" and stage != "V":
            name = "capture/" + stage + "/show_plan.stdout"
            if stage in ("B", "N"):
                need(name, None, "/variables/b2_encryption_config/value/cert")
                need(name, None, "/planned_values" + value_pointer)
                need(name, None, "/resource_changes/0/change/after" + field_name)
            if stage in ("N", "U"):
                need(name, None, "/prior_state/values" + value_pointer)
                need(name, None, "/resource_changes/0/change/before" + field_name)
            if stage == "N":
                for side in ("before", "after"):
                    need(name, None, "/resource_drift/0/change/" + side + field_name)
        elif command.command == "show_state" and stage in ("B", "N"):
            need(
                "capture/" + stage + "/show_state.stdout",
                None,
                "/values" + value_pointer,
            )
    applied = [command.stage for command in observed if command.command == "apply"]
    if applied:
        if applied[-1] in ("B", "N"):
            need("work/terraform.tfstate", None, state_pointer)
        if applied[-1] in ("N", "U", "V"):
            need("work/terraform.tfstate.backup", None, state_pointer)
    for original, member, pointer in requirements:
        require(original in available_originals, "b2u_required_hazard_original_missing")
        pattern = re.escape(pointer).replace(r"\*", "[0-9]+")
        if not any(
            item["origin_ref"] == original
            and item["container_member"] == member
            and re.fullmatch(pattern, string(item["location"]).rsplit("|field:", 1)[-1])
            for item in checked
        ):
            raise Failure("b2u_required_hazard_missing")


def b2_require_hazard_evidence(
    checkpoint: str,
    findings: list[JSON],
    available_originals: set[str],
) -> None:
    """Preserve the original observed hazard history and fixed suffix gate."""
    from contract import (
        B2_COMMANDS,
        B2_PLAN_FILES,
        Failure,
        b2_command,
        validate_b2_finding,
    )

    row = b2_command(checkpoint)
    checked = [validate_b2_finding(item) for item in findings]
    require(
        all(item["command_id"] == checkpoint for item in checked),
        "b2_hazard_checkpoint_owner",
    )
    if any(item["expected"] is False for item in checked):
        raise Failure("b2_unexpected_output_secret")
    if row.case_id not in ("B2S", "B2H"):
        return
    own_rows = tuple(item for item in B2_COMMANDS if item.case_id == row.case_id)
    observed = own_rows[: own_rows.index(row) + 1]
    field_name = (
        "/signing_keys/0/private_key"
        if row.case_id == "B2S"
        else "/encryption_key/cert"
    )
    requirements: list[tuple[str, str | None, str]] = []

    def need(name: str, member: str | None, pointer: str) -> None:
        requirements.append((row.case_id + "/outputs/" + name, member, pointer))

    state_pointer = "/resources/0/instances/0/attributes" + field_name
    value_pointer = "/root_module/resources/0/values" + field_name
    dynamic = "/Resource/9/0/Change/2/"
    for command in observed:
        stage = command.stage
        if row.case_id == "B2S" and stage == "B":
            continue
        if command.command == "plan":
            name = "work/" + B2_PLAN_FILES[stage]
            if row.case_id == "B2H":
                need(
                    name,
                    "tfplan",
                    "/Plan/2/*/Variable/2/0/Dynamic/1/0/MessagePack/1/cert",
                )
            if stage in ("B", "N"):
                need(
                    name,
                    "tfplan",
                    "/Plan/3/0" + dynamic + "0/Dynamic/1/0/MessagePack" + field_name,
                )
            if stage != "B" and not (
                row.case_id == "B2S"
                and stage == "R"
                or row.case_id == "B2H"
                and stage == "E"
            ):
                need(name, "tfstate", state_pointer)
            if row.case_id == "B2S":
                need(
                    name,
                    "tfplan",
                    "/Plan/18/0"
                    + dynamic
                    + ("1" if stage == "N" else "0")
                    + "/Dynamic/1/0/MessagePack"
                    + field_name,
                )
            elif stage == "E":
                need(
                    name,
                    "tfplan",
                    "/Plan/18/0" + dynamic + "0/Dynamic/1/0/MessagePack" + field_name,
                )
            if (
                row.case_id == "B2S"
                and stage == "R"
                or row.case_id == "B2H"
                and stage != "B"
            ):
                need(name, "tfstate-prev", state_pointer)
        elif command.command == "show_plan":
            name = "capture/" + stage + "/show_plan.stdout"
            if row.case_id == "B2H":
                need(name, None, "/variables/b2_encryption_config/value/cert")
            if stage in ("B", "N"):
                need(name, None, "/planned_values" + value_pointer)
                need(name, None, "/resource_changes/0/change/after" + field_name)
            if stage != "B" and not (
                row.case_id == "B2S"
                and stage == "R"
                or row.case_id == "B2H"
                and stage == "E"
            ):
                need(name, None, "/prior_state/values" + value_pointer)
            if row.case_id == "B2S":
                need(
                    name,
                    None,
                    "/resource_drift/0/change/"
                    + ("after" if stage == "N" else "before")
                    + field_name,
                )
            elif stage == "E":
                need(name, None, "/resource_drift/0/change/before" + field_name)
        elif command.command == "show_state" and (
            row.case_id == "B2S"
            and stage == "N"
            or row.case_id == "B2H"
            and stage != "E"
        ):
            need(
                "capture/" + stage + "/show_state.stdout",
                None,
                "/values" + value_pointer,
            )
    applied = [command.stage for command in observed if command.command == "apply"]
    if applied:
        if (
            row.case_id == "B2S"
            and applied[-1] == "N"
            or row.case_id == "B2H"
            and applied[-1] != "E"
        ):
            need("work/terraform.tfstate", None, state_pointer)
        if (
            row.case_id == "B2S"
            and applied[-1] == "R"
            or row.case_id == "B2H"
            and applied[-1] == "E"
        ):
            need("work/terraform.tfstate.backup", None, state_pointer)
    for original, member, pointer in requirements:
        require(original in available_originals, "b2_required_hazard_original_missing")
        pattern = re.escape(pointer).replace(r"\*", "[0-9]+")
        if not any(
            item["origin_ref"] == original
            and item["container_member"] == member
            and re.fullmatch(pattern, string(item["location"]).rsplit("|field:", 1)[-1])
            for item in checked
        ):
            raise Failure("b2_required_hazard_missing")


def b2_field_values(
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
) -> tuple[list[JSON], Record | None]:
    """Select the persisted fields, independently of the wire response decoder."""
    from contract import B2_CASES, B2_STAGES, b2_channel_roles, choice
    from synthetic_api import b2_pem

    choice(case, B2_CASES)
    choice(stage, B2_STAGES[case])
    require(set(canaries) == set(b2_channel_roles(case)), "b2_field_channels")
    signing: list[JSON] = [{"cert": certificate}]
    if (
        case == "B2M"
        and stage != "R"
        or case == "B2P"
        and stage != "B"
        or case == "B2S"
        and stage == "R"
    ):
        signing = []
    elif case == "B2S" and stage == "N":
        signing = [{"cert": certificate, "private_key": b2_pem(canaries["HS"])}]
    encryption: Record | None = None
    if case == "B2C" and stage != "R":
        encryption = {"cert": ca_certificate}
    elif case == "B2H" and stage != "E":
        encryption = {"cert": b2_pem(canaries["HE"])}
    return signing, encryption


def b2u_field_values(
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
) -> tuple[list[JSON], Record | None]:
    from contract import B2U_CASES, B2U_STAGES, b2u_channel_roles, choice
    from synthetic_api import b2u_configuration

    choice(case, B2U_CASES)
    choice(stage, B2U_STAGES)
    require(set(canaries) == set(b2u_channel_roles(case)), "b2u_field_channels")
    configuration = b2u_configuration(case, ca_certificate, canaries)
    return [{"cert": certificate}], configuration if stage in ("B", "N") else {}


def b2_attributes(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Keep the original read-only key-material field vocabulary."""
    return _key_material_attributes(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=False
    )


def b2u_attributes(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Require configured B/N and exactly empty-map U/V with no other delta."""
    return _key_material_attributes(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=True
    )


def _key_material_attributes(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
    *,
    b2u: bool,
) -> Record:
    from contract import B2_EMPTY_LISTS

    value = mapping(raw)
    field_values = b2u_field_values if b2u else b2_field_values
    signing, encryption = field_values(
        case, stage, certificate, ca_certificate, canaries
    )
    require(
        value.get("id") == value.get("client_id") == "gmi-synthetic-client"
        and value.get("name") == "gmi-synthetic-client"
        and value.get("app_type") == "regular_web"
        and value.get("is_first_party") is True
        and value.get("oidc_conformant") is True
        and value.get("grant_types") == ["authorization_code"]
        and "token_endpoint_auth_method" not in value,
        "b2_resource_identity",
    )
    empty_map: JSON = None if stage == "B" else {}
    require(
        all(value.get(name) == [] for name in B2_EMPTY_LISTS)
        and "client_metadata" in value
        and value["client_metadata"] == empty_map,
        "b2_fixed_empty_collections",
    )
    jwt = sequence(value.get("jwt_configuration"))
    require(len(jwt) == 1, "b2_jwt_count")
    settings = mapping(jwt[0])
    require(
        settings.get("alg") == "RS256"
        and "scopes" in settings
        and settings["scopes"] == empty_map,
        "b2_fixed_jwt_configuration",
    )
    require(
        "signing_keys" in value and encode(value["signing_keys"]) == encode(signing),
        "b2_signing_field_value",
    )
    require(
        "encryption_key" in value
        and (
            encode(value["encryption_key"]) == encode(encryption)
            if b2u
            else encode(value["encryption_key"]) == encode({} if stage == "E" else None)
            if case == "B2P"
            else value["encryption_key"] in (None, {})
            if encryption is None
            else encode(value["encryption_key"]) == encode(encryption)
        ),
        "b2_encryption_field_value",
    )
    # The fixed client resource has neither response-only authentication field.
    require("client_secret" not in value, "b2_generated_secret_field")
    if baseline is not None:
        baseline_jwt = sequence(baseline.get("jwt_configuration"))
        require(
            "client_metadata" in baseline
            and baseline["client_metadata"] is None
            and len(baseline_jwt) == 1
            and "scopes" in mapping(baseline_jwt[0])
            and mapping(baseline_jwt[0])["scopes"] is None,
            "b2_empty_map_baseline",
        )
        expected = dict(baseline)
        expected["client_metadata"] = empty_map
        expected["jwt_configuration"] = [
            {**mapping(baseline_jwt[0]), "scopes": empty_map}
        ]
        expected["signing_keys"] = value["signing_keys"]
        expected["encryption_key"] = value["encryption_key"]
        require(
            encode(expected) == encode(value),
            "b2_non_key_material_attribute_delta",
        )
    return value


def b2_state_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Validate the original B2 show-state or prior-state projection."""
    return _key_material_state_document(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=False
    )


def b2u_state_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Bind the configured-removal values within the unchanged show-state grammar."""
    return _key_material_state_document(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=True
    )


def _key_material_state_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
    *,
    b2u: bool,
) -> Record:
    document = mapping(raw, ("format_version", "terraform_version", "values"))
    require(
        document["format_version"] == "1.0"
        and document["terraform_version"] == TF_VERSION,
        "b2_show_state_version",
    )
    values = mapping(document.get("values"))
    require(
        set(values) <= {"outputs", "root_module"} and values.get("outputs", {}) == {},
        "b2_show_state_outputs",
    )
    root = mapping(values.get("root_module"), ("resources",))
    resources = sequence(root["resources"])
    require(len(resources) == 1, "b2_show_state_resource_count")
    resource = mapping(
        resources[0],
        (
            "address",
            "mode",
            "type",
            "name",
            "provider_name",
            "schema_version",
            "values",
            "sensitive_values",
        ),
    )
    require(
        resource["address"] == "auth0_client.synthetic"
        and integer(resource["schema_version"]) == 0
        and resource.get("mode") == "managed"
        and resource.get("type") == "auth0_client"
        and resource.get("name") == "synthetic"
        and resource.get("provider_name") == "registry.terraform.io/auth0/auth0"
        and "index" not in resource,
        "b2_show_state_resource_identity",
    )
    attributes = b2u_attributes if b2u else b2_attributes
    attributes(
        resource.get("values"),
        case,
        stage,
        certificate,
        ca_certificate,
        canaries,
        baseline,
    )
    return resource


def b2_state_structure(raw: bytes) -> Record:
    """Read the complete v4 identity before judging expected field contents."""
    document = mapping(strict_json(raw))
    require(
        set(document)
        == {
            "version",
            "terraform_version",
            "serial",
            "lineage",
            "outputs",
            "resources",
            "check_results",
        }
        and integer(document.get("version")) == 4
        and document.get("terraform_version") == TF_VERSION
        and document.get("outputs") == {}
        and document.get("check_results") is None,
        "b2_original_state_format",
    )
    integer(document.get("serial"))
    require(bool(string(document.get("lineage"))), "b2_original_state_lineage")
    resources = sequence(document.get("resources"))
    require(len(resources) == 1, "b2_original_state_resource_count")
    resource = mapping(resources[0], ("mode", "type", "name", "provider", "instances"))
    require(
        resource["mode"] == "managed"
        and resource["type"] == "auth0_client"
        and resource["name"] == "synthetic"
        and resource["provider"] == 'provider["registry.terraform.io/auth0/auth0"]',
        "b2_original_state_resource_identity",
    )
    instances = sequence(resource["instances"])
    require(len(instances) == 1, "b2_original_state_instance_count")
    instance = mapping(instances[0])
    # Terraform 87488977 statefile/version4.go serializes both schema versions,
    # including identity_schema_version=0 when this provider has no identity.
    require(
        {
            "schema_version",
            "identity_schema_version",
            "attributes",
            "sensitive_attributes",
        }
        <= set(instance)
        <= {
            "schema_version",
            "identity_schema_version",
            "attributes",
            "sensitive_attributes",
            "private",
            "dependencies",
        }
        and instance.get("dependencies", []) == []
        and integer(instance.get("schema_version")) == 0
        and integer(instance.get("identity_schema_version")) == 0,
        "b2_original_state_instance_scope",
    )
    sequence(instance["sensitive_attributes"])
    attributes = mapping(instance.get("attributes"))
    require(
        attributes.get("id") == attributes.get("client_id") == "gmi-synthetic-client",
        "b2_original_state_client_identity",
    )
    return document


def b2_state_original(
    raw: bytes,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Retain the original B2 raw-state domain and SDK metadata checks."""
    return _key_material_state_original(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=False
    )


def b2u_state_original(
    raw: bytes,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
) -> Record:
    """Validate configured-removal raw v4 state with pinned applied private bytes."""
    return _key_material_state_original(
        raw, case, stage, certificate, ca_certificate, canaries, baseline, b2u=True
    )


def _key_material_state_original(
    raw: bytes,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    baseline: Record | None,
    *,
    b2u: bool,
) -> Record:
    document = b2_state_structure(raw)
    resource = mapping(sequence(document["resources"])[0])
    instance = mapping(sequence(resource["instances"])[0])
    # SDK v2.40.1 managed Apply starts with nil ResourceData.meta; this
    # schema-version-zero resource has no timeouts, so Private is JSON null.
    # Terraform 87488977 reapplies configuration/schema marks and sorts the
    # paths before statefile/version4.go serializes their nested step arrays.
    require(
        instance.get("private") == "bnVsbA=="
        and instance["sensitive_attributes"]
        == [
            [{"type": "get_attr", "value": "encryption_key"}],
            [{"type": "get_attr", "value": "signing_keys"}],
        ],
        "b2_original_state_sdk_metadata",
    )
    baseline_attributes: Record | None = None
    if baseline is not None:
        previous_resource = mapping(sequence(baseline["resources"])[0])
        previous_instance = mapping(sequence(previous_resource["instances"])[0])
        baseline_attributes = mapping(previous_instance["attributes"])
        expected_instance = dict(previous_instance)
        expected_instance["attributes"] = instance.get("attributes")
        require(
            encode(instance) == encode(expected_instance),
            "b2_original_state_instance_delta",
        )
    attributes = b2u_attributes if b2u else b2_attributes
    attributes(
        instance.get("attributes"),
        case,
        stage,
        certificate,
        ca_certificate,
        canaries,
        baseline_attributes,
    )
    return document


def b2_live_state_binding(
    outputs: Path,
    case: str,
    checkpoint: str,
    state_stage: str | None,
    service: Record,
) -> Record:
    """Keep original B2 live-state observations within their old vocabulary."""
    return _key_material_live_state_binding(
        outputs, case, checkpoint, state_stage, service, b2u=False, incomplete=False
    )


def b2u_live_state_binding(
    outputs: Path,
    case: str,
    checkpoint: str,
    state_stage: str | None,
    service: Record,
    *,
    incomplete: bool = False,
) -> Record:
    """Retain actual configured or null fields and any observed partial service."""
    return _key_material_live_state_binding(
        outputs, case, checkpoint, state_stage, service, b2u=True, incomplete=incomplete
    )


def _key_material_live_state_binding(
    outputs: Path,
    case: str,
    checkpoint: str,
    state_stage: str | None,
    service: Record,
    *,
    b2u: bool,
    incomplete: bool,
) -> Record:
    from contract import (
        B2_CHECKPOINT_IDS,
        B2_STAGES,
        B2U_CASES,
        B2U_CHECKPOINT_CASES,
        B2U_CHECKPOINT_IDS,
        B2U_STAGES,
        choice,
        validate_b2_service,
        validate_b2_state_binding,
        validate_b2u_service,
        validate_b2u_state_binding,
    )

    require(
        type(incomplete) is bool and (b2u or not incomplete), "b2_state_completeness"
    )
    if b2u:
        choice(case, B2U_CASES)
    checkpoint_ids = B2U_CHECKPOINT_IDS if b2u else B2_CHECKPOINT_IDS
    choice(
        checkpoint,
        tuple(
            name
            for name in checkpoint_ids
            if (B2U_CHECKPOINT_CASES[name] == case if b2u else name.startswith(case))
        ),
    )
    service = (validate_b2u_service if b2u else validate_b2_service)(service)
    require(outputs.is_dir() and not outputs.is_symlink(), "b2_state_output_root")
    work = outputs / "work"
    require(work.is_dir() and not work.is_symlink(), "b2_state_work_root")
    current = work / "terraform.tfstate"
    backup = work / "terraform.tfstate.backup"

    def read_original(path: Path) -> bytes | None:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and info.st_mode & 0o777 == 0o600
            and info.st_size <= 33554432,
            "b2_state_original_custody",
        )
        content = path.read_bytes()
        verify_snapshot_copy(path, sha256(content), len(content))
        require(len(content) == info.st_size, "b2_state_original_changed")
        return content

    raw = read_original(current)
    prior = read_original(backup)
    value: Record = {
        "state_ref": None if raw is None else case + "/outputs/work/terraform.tfstate",
        "state_sha256": None if raw is None else sha256(raw),
        "backup_ref": None
        if prior is None
        else case + "/outputs/work/terraform.tfstate.backup",
        "backup_sha256": None if prior is None else sha256(prior),
        "lineage": None,
        "serial": None,
        "client_id": None,
        "signing_value": "absent_before_create",
        "encryption_value": "absent_before_create",
        "service_revision": service["revision"],
        "checkpoint_ref": "checkpoints/" + checkpoint + "/manifest.json",
    }
    if state_stage is None:
        require(
            raw is None
            and prior is None
            and (service["exists"] is False or (b2u and incomplete)),
            "b2_initial_state_absence",
        )
    else:
        choice(state_stage, B2U_STAGES if b2u else B2_STAGES[case])
        require(raw is not None and service["exists"] is True, "b2_live_state_required")
        assert raw is not None
        document = b2_state_structure(raw)
        resource = mapping(sequence(document["resources"])[0])
        instance = mapping(sequence(resource["instances"])[0])
        attributes = mapping(instance["attributes"])
        signing = sequence(attributes["signing_keys"])
        signing_maps = [mapping(item) for item in signing]
        encryption = attributes["encryption_key"]
        encryption_map = {} if encryption is None else mapping(encryption)
        if b2u:
            require(
                isinstance(encryption, dict)
                and (
                    not encryption_map
                    or set(encryption_map) == {"cert"}
                    and bool(string(encryption_map["cert"]))
                ),
                "b2u_live_configured_or_removed_map",
            )
        has_private_encryption = any(
            isinstance(item, str) and "PRIVATE KEY" in item
            for item in encryption_map.values()
        )
        value.update(
            {
                "lineage": document["lineage"],
                "serial": document["serial"],
                "client_id": attributes["client_id"],
                "signing_value": (
                    "empty"
                    if not signing
                    else "hazard"
                    if any("private_key" in item for item in signing_maps)
                    else "public"
                ),
                "encryption_value": (
                    "removed_empty_map"
                    if b2u and encryption == {}
                    else "empty"
                    if not encryption_map
                    else "configured_hazard"
                    if has_private_encryption
                    else "public_configuration"
                ),
            }
        )
        if prior is not None:
            previous = b2_state_structure(prior)
            require(
                previous.get("lineage") == document["lineage"]
                and integer(previous.get("serial")) < integer(document["serial"]),
                "b2_backup_lineage_serial",
            )
    return (
        validate_b2u_state_binding(value, case, incomplete=incomplete)
        if b2u
        else validate_b2_state_binding(value, case)
    )


def b2_schema_document(raw: JSON) -> Record:
    """Require the pinned client field semantics before the first B2 plan."""
    from contract import PROVIDER

    document = mapping(raw)
    require(document.get("format_version") == "1.0", "b2_schema_format")
    providers = mapping(document.get("provider_schemas"), (PROVIDER,))
    provider = mapping(providers[PROVIDER])
    resources = mapping(provider.get("resource_schemas"))
    client = mapping(resources.get("auth0_client"))
    require(integer(client.get("version")) == 0, "b2_client_schema_version")
    block = mapping(client.get("block"))
    attributes = mapping(block.get("attributes"))
    signing = mapping(attributes.get("signing_keys"))
    encryption = mapping(attributes.get("encryption_key"))
    require(
        signing.get("type") == ["list", ["map", "string"]]
        and signing.get("computed") is True
        and signing.get("sensitive") is True
        and all(
            signing.get(name, False) is False
            for name in (
                "optional",
                "required",
                "write_only",
            )
        ),
        "b2_signing_schema_semantics",
    )
    require(
        encryption.get("type") == ["map", "string"]
        and encryption.get("optional") is True
        and all(
            encryption.get(name, False) is False
            for name in (
                "computed",
                "required",
                "sensitive",
                "write_only",
            )
        ),
        "b2_encryption_schema_semantics",
    )
    for name in ("id", "client_id"):
        field = mapping(attributes.get(name))
        require(
            field.get("type") == "string" and field.get("computed") is True,
            "b2_client_identity_schema",
        )
    blocks = mapping(block.get("block_types"))
    require(
        not {"token_endpoint_auth_method", "client_secret"}
        & (set(attributes) | set(blocks)),
        "b2_response_only_resource_schema",
    )
    jwt = mapping(blocks.get("jwt_configuration"))
    require(
        jwt.get("nesting_mode") == "list",
        "b2_jwt_schema_nesting",
    )
    jwt_attributes = mapping(mapping(jwt.get("block")).get("attributes"))
    require(
        mapping(jwt_attributes.get("scopes")).get("type") == ["map", "string"]
        and mapping(jwt_attributes.get("alg")).get("type") == "string",
        "b2_jwt_schema_fields",
    )
    return client


def b2_configuration_document(raw: JSON, schema_version: int) -> Record:
    """Bind every unevaluated expression to the single frozen HCL fixture."""
    from contract import B2_EMPTY_LISTS

    integer(schema_version)
    fixed: Record = {
        "name": "gmi-synthetic-client",
        "app_type": "regular_web",
        "is_first_party": True,
        "oidc_conformant": True,
        "grant_types": ["authorization_code"],
        "client_metadata": {},
        **{name: [] for name in B2_EMPTY_LISTS},
    }
    expressions: Record = {
        name: {"constant_value": value} for name, value in fixed.items()
    }
    expressions.update(
        {
            "encryption_key": {"references": ["var.b2_encryption_config"]},
            "jwt_configuration": [
                {
                    "alg": {"constant_value": "RS256"},
                    "scopes": {"constant_value": {}},
                }
            ],
        }
    )
    expected: Record = {
        "provider_config": {
            "auth0": {
                "name": "auth0",
                "full_name": "registry.terraform.io/auth0/auth0",
                "version_constraint": "1.56.0",
                "expressions": {
                    "domain": {"references": ["var.domain"]},
                    "api_token": {"references": ["var.provisioning_token"]},
                    "debug": {"constant_value": False},
                    "cli_login": {"constant_value": False},
                    "dynamic_credentials": {"constant_value": False},
                },
            },
        },
        "root_module": {
            "variables": {
                "domain": {},
                "provisioning_token": {"sensitive": True},
                "b2_encryption_config": {"default": None, "sensitive": True},
            },
            "resources": [
                {
                    "address": "auth0_client.synthetic",
                    "mode": "managed",
                    "type": "auth0_client",
                    "name": "synthetic",
                    "provider_config_key": "auth0",
                    "schema_version": schema_version,
                    "expressions": expressions,
                }
            ],
        },
    }
    value = mapping(raw)
    require(encode(value) == encode(expected), "b2_plan_configuration_scope")
    return value


def b2_plan_envelope(
    raw: JSON,
    case: str,
    ca_certificate: str,
    canaries: dict[str, str],
    domain: str,
) -> Record:
    """Keep old B2 input selection closed before the shared plan grammar."""
    from contract import B2_CASES, choice
    from synthetic_api import b2_configuration

    choice(case, B2_CASES)
    configuration = b2_configuration(case, ca_certificate, canaries)
    return _key_material_plan_envelope(raw, configuration, domain)


def b2u_plan_envelope(
    raw: JSON,
    case: str,
    stage: str,
    ca_certificate: str,
    canaries: dict[str, str],
    domain: str,
) -> Record:
    from contract import B2U_CASES, B2U_STAGES, choice
    from synthetic_api import b2u_configuration

    choice(case, B2U_CASES)
    choice(stage, B2U_STAGES)
    configured = b2u_configuration(case, ca_certificate, canaries)
    return _key_material_plan_envelope(
        raw, configured if stage in ("B", "N") else None, domain
    )


def _key_material_plan_envelope(raw: JSON, configuration: JSON, domain: str) -> Record:
    """Bind the whole plan envelope to the independently selected exact input."""
    document = mapping(raw)
    require(
        set(document)
        <= {
            "format_version",
            "terraform_version",
            "variables",
            "planned_values",
            "resource_drift",
            "resource_changes",
            "deferred_changes",
            "deferred_action_invocations",
            "output_changes",
            "action_invocations",
            "prior_state",
            "configuration",
            "relevant_attributes",
            "checks",
            "timestamp",
            "applyable",
            "complete",
            "errored",
        }
        and document.get("format_version") == "1.2"
        and document.get("terraform_version") == TF_VERSION
        and document.get("complete") is True
        and document.get("errored") is False
        and type(document.get("applyable")) is bool
        and document.get("output_changes", {}) == {}
        and all(
            document.get(key, []) == []
            for key in (
                "deferred_changes",
                "deferred_action_invocations",
                "action_invocations",
                "checks",
            )
        ),
        "b2_read_plan_complete",
    )
    variables = mapping(document.get("variables"), ("domain", "b2_encryption_config"))
    require(
        encode(variables)
        == encode(
            {
                "domain": {"value": domain},
                "b2_encryption_config": {"value": configuration},
            }
        ),
        "b2_read_plan_variables",
    )
    return document


def b2_bootstrap_plan_document(
    raw: JSON,
    case: str,
    ca_certificate: str,
    canaries: dict[str, str],
    domain: str,
    client_schema: Record,
) -> Record:
    """Retain the original B2 create plan and exact unknown-value rules."""
    return _key_material_bootstrap_plan_document(
        raw, case, ca_certificate, canaries, domain, client_schema, b2u=False
    )


def b2u_bootstrap_plan_document(
    raw: JSON,
    case: str,
    ca_certificate: str,
    canaries: dict[str, str],
    domain: str,
    client_schema: Record,
) -> Record:
    """Bind the configured baseline to the unchanged schema-qualified create."""
    return _key_material_bootstrap_plan_document(
        raw, case, ca_certificate, canaries, domain, client_schema, b2u=True
    )


def _key_material_bootstrap_plan_document(
    raw: JSON,
    case: str,
    ca_certificate: str,
    canaries: dict[str, str],
    domain: str,
    client_schema: Record,
    *,
    b2u: bool,
) -> Record:
    from contract import B2_EMPTY_LISTS, PROVIDER
    from synthetic_api import b2_configuration, b2u_configuration

    configuration_at = b2u_configuration if b2u else b2_configuration
    document = (
        b2u_plan_envelope(raw, case, "B", ca_certificate, canaries, domain)
        if b2u
        else b2_plan_envelope(raw, case, ca_certificate, canaries, domain)
    )
    require(
        document["applyable"] is True
        and "prior_state" not in document
        and document.get("resource_drift", []) == [],
        "b2_bootstrap_plan_absence",
    )
    schema_version = integer(client_schema.get("version"))
    b2_configuration_document(document.get("configuration"), schema_version)
    planned = mapping(document.get("planned_values"))
    require(
        set(planned) <= {"outputs", "root_module"} and planned.get("outputs", {}) == {},
        "b2_bootstrap_outputs",
    )
    root = mapping(planned.get("root_module"), ("resources",))
    resources = sequence(root["resources"])
    changes = sequence(document.get("resource_changes"))
    require(len(resources) == len(changes) == 1, "b2_bootstrap_single_create")
    resource = mapping(
        resources[0],
        (
            "address",
            "mode",
            "type",
            "name",
            "provider_name",
            "schema_version",
            "values",
            "sensitive_values",
        ),
    )
    identity: Record = {
        "address": "auth0_client.synthetic",
        "mode": "managed",
        "type": "auth0_client",
        "name": "synthetic",
        "provider_name": PROVIDER,
    }
    require(
        all(resource[name] == value for name, value in identity.items())
        and integer(resource["schema_version"]) == schema_version,
        "b2_bootstrap_resource_identity",
    )
    change = mapping(changes[0], (*identity, "change"))
    require(
        all(change[name] == value for name, value in identity.items()),
        "b2_bootstrap_change_identity",
    )
    detail = mapping(
        change["change"],
        (
            "actions",
            "before",
            "after",
            "after_unknown",
            "before_sensitive",
            "after_sensitive",
        ),
    )
    values = mapping(resource["values"])
    unknown = mapping(detail["after_unknown"])
    schema_block = mapping(client_schema.get("block"))
    attribute_schema = mapping(schema_block.get("attributes"))
    block_schema = mapping(schema_block.get("block_types"))
    require(
        set(values) | set(unknown) == set(attribute_schema) | set(block_schema)
        and detail["actions"] == ["create"]
        and detail["before"] is None
        and detail["before_sensitive"] is False
        and encode(detail["after"]) == encode(values)
        and encode(detail["after_sensitive"]) == encode(resource["sensitive_values"]),
        "b2_bootstrap_values_masks",
    )
    for name in ("id", "client_id", "signing_keys"):
        require(
            name not in values and unknown.get(name) is True,
            "b2_bootstrap_generated_unknown",
        )
    fixed: Record = {
        "name": "gmi-synthetic-client",
        "app_type": "regular_web",
        "is_first_party": True,
        "oidc_conformant": True,
        "grant_types": ["authorization_code"],
        "client_metadata": None,
        "encryption_key": configuration_at(case, ca_certificate, canaries) or None,
        **{name: [] for name in B2_EMPTY_LISTS},
    }
    for name, expected in fixed.items():
        require(
            name in values and encode(values[name]) == encode(expected),
            "b2_bootstrap_configuration_value",
        )
    jwt = sequence(values.get("jwt_configuration"))
    require(
        len(jwt) == 1
        and mapping(jwt[0]).get("alg") == "RS256"
        and "scopes" in mapping(jwt[0])
        and mapping(jwt[0])["scopes"] is None,
        "b2_bootstrap_jwt_values",
    )
    mask_nodes = 0

    def paths(mask: JSON, path: tuple[str | int, ...]) -> list[tuple[str | int, ...]]:
        nonlocal mask_nodes
        mask_nodes += 1
        require(mask_nodes <= 100000 and len(path) <= 32, "b2_bootstrap_mask_limit")
        if type(mask) is bool:
            return [path] if mask else []
        if isinstance(mask, dict):
            return [
                found
                for key, item in mask.items()
                for found in paths(item, (*path, key))
            ]
        if isinstance(mask, list):
            return [
                found
                for index, item in enumerate(mask)
                for found in paths(item, (*path, index))
            ]
        raise Invalid("b2_bootstrap_unknown_shape")

    for path in paths(unknown, ()):
        require(bool(path) and path[0] not in fixed, "b2_bootstrap_configured_unknown")
        schema_cursor = schema_block
        index = 0
        while index < len(path):
            component = path[index]
            require(isinstance(component, str), "b2_bootstrap_unknown_field")
            assert isinstance(component, str)
            name = component
            attrs = mapping(schema_cursor.get("attributes"))
            if name in attrs:
                require(
                    mapping(attrs[name]).get("computed") is True,
                    "b2_bootstrap_unapproved_unknown",
                )
                break
            blocks = mapping(schema_cursor.get("block_types", {}))
            if index == 0 and len(path) == 1:
                # Pinned provider 573bb764 resource.go declares these optional
                # computed list blocks. SDK v2.40.1 core_schema.go:171-219
                # drops their Computed flag from the public nested-block schema.
                require(
                    name
                    in {
                        "default_organization",
                        "express_configuration",
                        "mobile",
                        "my_organization_configuration",
                        "native_social_login",
                        "refresh_token",
                    }
                    and name in blocks
                    and name not in values,
                    "b2_bootstrap_unapproved_computed_block",
                )
                definition = mapping(blocks[name])
                require(
                    definition.get("nesting_mode") == "list"
                    and type(definition.get("max_items")) is int
                    and definition["max_items"] == 1
                    and (
                        "min_items" not in definition
                        or (
                            type(definition["min_items"]) is int
                            and definition["min_items"] == 0
                        )
                    ),
                    "b2_bootstrap_computed_block_schema",
                )
                mapping(definition.get("block"))
                break
            require(
                name in blocks
                and index + 2 < len(path)
                and type(path[index + 1]) is int,
                "b2_bootstrap_unknown_block",
            )
            schema_cursor = mapping(mapping(blocks[name]).get("block"))
            index += 2
    return resource


def b2_schema_type(raw: JSON, depth: int = 0) -> JSON:
    """Derive the pinned provider block's full cty type without dropping fields."""
    require(depth <= 32, "b2_schema_type_depth")
    block = mapping(raw)
    attributes = mapping(block.get("attributes", {}))
    nested = mapping(block.get("block_types", {}))
    require(
        not set(attributes) & set(nested) and len(attributes) + len(nested) <= 100000,
        "b2_schema_type_fields",
    )
    fields: Record = {}
    for name, definition in attributes.items():
        attribute = mapping(definition)
        require(
            "type" in attribute and "nested_type" not in attribute,
            "b2_schema_attribute_type",
        )
        fields[name] = attribute["type"]
    for name, definition in nested.items():
        child = mapping(definition)
        mode = string(child.get("nesting_mode"))
        require(mode in ("single", "group", "list", "set", "map"), "b2_schema_nesting")
        element = b2_schema_type(child.get("block"), depth + 1)
        fields[name] = element if mode in ("single", "group") else [mode, element]
    return ["object", fields]


def b2_cty_projection(
    scanner: Scanner,
    owner: str,
    value_type: JSON,
) -> tuple[JSON, JSON]:
    """Bind a single parsed cty value to its type and exact JSON unknown mask."""
    require(
        scanner.collect_locations and owner in scanner.decoded_values,
        "b2_cty_owner",
    )
    identities = [
        identity for identity in scanner.parsed_buffers if identity[1] == owner
    ]
    require(len(identities) == 1, "b2_cty_member")
    member = identities[0][0]
    nodes = 0
    unknown_count = 0

    def shape(raw_type: JSON, level: int) -> tuple[str, JSON]:
        nonlocal nodes
        nodes += 1
        require(nodes <= 100000 and level <= 32, "b2_cty_limit")
        if isinstance(raw_type, str):
            require(
                raw_type in ("string", "bool", "number", "dynamic"), "b2_cty_primitive"
            )
            return raw_type, None
        definition = sequence(raw_type)
        require(len(definition) == 2, "b2_cty_type_shape")
        kind = string(definition[0])
        require(kind in ("object", "map", "list", "set", "tuple"), "b2_cty_type_kind")
        if kind == "object":
            for child in mapping(definition[1]).values():
                shape(child, level + 1)
        elif kind == "tuple":
            for child in sequence(definition[1]):
                shape(child, level + 1)
        else:
            shape(definition[1], level + 1)
        return kind, definition[1]

    def visit(value: MP, raw_type: JSON, path: str, level: int) -> tuple[JSON, JSON]:
        nonlocal nodes, unknown_count
        nodes += 1
        require(nodes <= 100000 and level <= 32, "b2_cty_limit")
        kind, detail = shape(raw_type, level)
        identity = (member, path)
        if identity in scanner.unknown_values:
            unknown_count += 1
            refinements = scanner.unknown_refinements.get(identity, {})
            allowed = {1}
            if kind == "string":
                allowed.add(2)
            elif kind == "number":
                allowed.update((3, 4))
            elif kind in ("map", "list", "set"):
                allowed.update((5, 6))
            require(
                set(refinements) <= allowed and refinements.get(1, False) is False,
                "b2_cty_refinement_type",
            )
            return None, True
        if value is None:
            return None, False
        if kind == "dynamic":
            require(
                isinstance(value, list)
                and len(value) == 2
                and isinstance(value[0], bytes),
                "b2_cty_dynamic_envelope",
            )
            assert isinstance(value, list) and isinstance(value[0], bytes)
            dynamic_type = strict_json(value[0])
            require(dynamic_type != "dynamic", "b2_cty_recursive_dynamic")
            return visit(value[1], dynamic_type, path + "/1", level + 1)
        if kind in ("string", "bool", "number"):
            if kind == "string":
                require(isinstance(value, str), "b2_cty_string")
                assert isinstance(value, str)
                return value, False
            if kind == "bool":
                require(type(value) is bool, "b2_cty_bool")
                assert isinstance(value, bool)
                return value, False
            require(type(value) in (int, float, str), "b2_cty_number")
            if isinstance(value, str):
                from decimal import Decimal, InvalidOperation

                try:
                    require(len(value) <= 128, "b2_cty_number_size")
                    exact_number = Decimal(value)
                    require(
                        exact_number.is_finite()
                        and abs(exact_number.adjusted()) <= 512,
                        "b2_cty_number",
                    )
                    if exact_number == exact_number.to_integral_value():
                        value = int(exact_number)
                    else:
                        approximation = float(exact_number)
                        require(
                            math.isfinite(approximation)
                            and Decimal(str(approximation)) == exact_number,
                            "b2_cty_number_precision",
                        )
                        value = approximation
                except (InvalidOperation, OverflowError, ValueError) as exc:
                    raise Invalid("b2_cty_number") from exc
            assert isinstance(value, (int, float)) and not isinstance(value, bool)
            return value, False
        if kind in ("object", "map"):
            require(
                isinstance(value, dict) and all(isinstance(key, str) for key in value),
                "b2_cty_mapping",
            )
            assert isinstance(value, dict)
            types = mapping(detail) if kind == "object" else {}
            require(
                kind != "object" or set(value) == set(types), "b2_cty_object_fields"
            )
            result: Record = {}
            mask: Record = {}
            for key, child in value.items():
                assert isinstance(key, str)
                component = key.replace("~", "~0").replace("/", "~1")
                child_value, child_mask = visit(
                    child,
                    types[key] if kind == "object" else detail,
                    path + "/" + component,
                    level + 1,
                )
                if child_mask is not True:
                    result[key] = child_value
                if child_mask is not False:
                    mask[key] = child_mask
            return result, mask
        require(isinstance(value, list), "b2_cty_sequence")
        assert isinstance(value, list)
        types_list = sequence(detail) if kind == "tuple" else []
        require(kind != "tuple" or len(value) == len(types_list), "b2_cty_tuple_size")
        projected: list[JSON] = []
        masks: list[JSON] = []
        for index, child in enumerate(value):
            child_value, child_mask = visit(
                child,
                types_list[index] if kind == "tuple" else detail,
                path + "/" + str(index),
                level + 1,
            )
            projected.append(child_value)
            masks.append(child_mask)
        return projected, masks

    result, unknown = visit(scanner.decoded_values[owner], value_type, owner, 0)
    return result, unknown if unknown_count else {}


def b2_sensitive_mask(
    value: JSON,
    block: Record,
    extra_paths: set[tuple[str | int, ...]],
    unknown: JSON = None,
) -> JSON:
    """Check every schema mark and preserve the full collection mask shape."""
    value_type = b2_schema_type(block)
    used: set[tuple[str | int, ...]] = set()
    nodes = 0

    def visit(
        current: JSON,
        raw_type: JSON,
        schema: Record | None,
        path: tuple[str | int, ...],
        unknown_mask: JSON,
    ) -> JSON:
        nonlocal nodes
        nodes += 1
        require(nodes <= 100000 and len(path) <= 32, "b2_sensitive_limit")
        if path in extra_paths:
            require(path == ("encryption_key",), "b2_sensitive_unapproved_mark")
            used.add(path)
            return True
        if isinstance(raw_type, str):
            return False
        definition = sequence(raw_type)
        require(len(definition) == 2, "b2_sensitive_type")
        kind, element = string(definition[0]), definition[1]
        if unknown_mask is True:
            return [] if kind in ("list", "set", "tuple") else {}
        if current is None:
            return False
        if kind in ("list", "set", "tuple"):
            rows = sequence(current)
            masks = unknown_mask if isinstance(unknown_mask, list) else []
            return [
                visit(
                    child,
                    sequence(element)[index] if kind == "tuple" else element,
                    schema,
                    (*path, index),
                    masks[index] if masks else None,
                )
                for index, child in enumerate(rows)
            ]
        fields = mapping(current)
        types = mapping(element) if kind == "object" else {}
        unknown_fields = unknown_mask if isinstance(unknown_mask, dict) else {}
        attributes = mapping(schema.get("attributes", {})) if schema is not None else {}
        blocks = mapping(schema.get("block_types", {})) if schema is not None else {}
        result: Record = {}
        for name in sorted(set(fields) | set(unknown_fields)):
            child_path = (*path, name)
            if (
                name in attributes
                and mapping(attributes[name]).get("sensitive") is True
            ):
                result[name] = True
                if child_path in extra_paths:
                    used.add(child_path)
                continue
            child_schema: Record | None = None
            if name in blocks:
                child_schema = mapping(mapping(blocks[name]).get("block"))
            mask = visit(
                fields.get(name),
                types[name] if kind == "object" else element,
                child_schema,
                child_path,
                unknown_fields.get(name),
            )
            if mask is not False:
                result[name] = mask
        return result

    result = visit(value, value_type, block, (), unknown)
    require(used == extra_paths, "b2_sensitive_path_unbound")
    return result


def b2_binary_plan_document(
    scanner: Scanner,
    case: str,
    stage: str,
    show: Record,
    client_schema: Record,
    fixture: bytes,
    lock: bytes,
    previous: bytes | None,
) -> None:
    """Keep the original binary action and private-payload vocabulary closed."""
    _key_material_binary_plan_document(
        scanner, case, stage, show, client_schema, fixture, lock, previous, b2u=False
    )


def b2u_binary_plan_document(
    scanner: Scanner,
    case: str,
    stage: str,
    show: Record,
    client_schema: Record,
    fixture: bytes,
    lock: bytes,
    previous: bytes | None,
) -> None:
    """Reconcile U's two-value update and V's empty action set in the same parser."""
    _key_material_binary_plan_document(
        scanner, case, stage, show, client_schema, fixture, lock, previous, b2u=True
    )


def _key_material_binary_plan_document(
    scanner: Scanner,
    case: str,
    stage: str,
    show: Record,
    client_schema: Record,
    fixture: bytes,
    lock: bytes,
    previous: bytes | None,
    *,
    b2u: bool,
) -> None:
    from contract import B2_CASES, B2_STAGES, B2U_CASES, B2U_STAGES, choice

    choice(case, B2U_CASES if b2u else B2_CASES)
    choice(stage, B2U_STAGES if b2u else B2_STAGES[case])
    require(not b2u or scanner.collect_spans, "b2u_binary_occurrence_custody")
    require(
        scanner.collect_locations
        and scanner.scanned_path is not None
        and set(scanner.member_hashes)
        == {
            "tfplan",
            "tfstate",
            "tfstate-prev",
            "tfconfig/modules.json",
            "tfconfig/m-/main.tf",
            ".terraform.lock.hcl",
        },
        "b2_binary_archive_scope",
    )
    canonical_lock = (
        b'# This file is maintained automatically by "terraform init".\n'
        b"# Manual edits may be lost in future updates.\n\n" + lock.split(b"\n", 1)[1]
    )
    require(
        scanner.member_hashes["tfconfig/m-/main.tf"] == sha256(fixture)
        and scanner.member_hashes[".terraform.lock.hcl"] == sha256(canonical_lock)
        and scanner.json_documents.get(("tfconfig/modules.json", ""))
        == [{"Key": "", "Dir": "."}],
        "b2_binary_configuration_members",
    )

    def fields(
        path: str, allowed: set[int], repeated: set[int] | None = None
    ) -> dict[int, int | bytes]:
        require(path in scanner.protobuf_fields, "b2_binary_message_missing")
        content = scanner.protobuf_fields[path]
        all_values = scanner.protobuf_values[path]
        require(
            set(content) <= allowed
            and set(content) == set(all_values)
            and all(
                len(values) == 1 or number in (repeated or set())
                for number, values in all_values.items()
            ),
            "b2_binary_message_scope",
        )
        return content

    def count(path: str, number: int) -> int:
        return len(scanner.protobuf_values[path].get(number, []))

    plan = fields(
        "/Plan", {1, 2, 3, 13, 14, 15, 17, 18, 20, 21, 25, 26, 28}, {2, 3, 15, 18, 28}
    )
    require(
        plan.get(1) == 3
        and plan.get(14) == TF_VERSION.encode("ascii")
        and plan.get(17, 0)
        == (2 if (stage == "V" if b2u else stage in ("R", "E")) else 0)
        and plan.get(25, 0) == int(show.get("applyable") is True)
        and plan.get(26, 0) == 1
        and plan.get(20, 0) == 0
        and plan.get(21) == string(show.get("timestamp")).encode("ascii")
        and scanner.protobuf_values["/Plan"].get(28) == [b"provisioning_token"],
        "b2_binary_plan_flags",
    )
    if b2u:
        require(
            count("/Plan", 3) == (0 if stage == "V" else 1)
            and count("/Plan", 18) == (1 if stage == "N" else 0),
            "b2u_binary_fixed_action_graph",
        )
    variables: Record = {}
    for index in range(count("/Plan", 2)):
        path = f"/Plan/2/{index}/Variable"
        variable = fields(path, {1, 2})
        require(
            set(variable) == {1, 2} and isinstance(variable[1], bytes),
            "b2_binary_variable",
        )
        assert isinstance(variable[1], bytes)
        name = variable[1].decode("utf-8")
        require(name not in variables, "b2_binary_duplicate_variable")
        value, unknown = b2_cty_projection(
            scanner,
            path + "/2/0/Dynamic/1/0/MessagePack",
            "dynamic",
        )
        require(unknown == {}, "b2_binary_unknown_input")
        variables[name] = {"value": value}
    require(
        encode(variables) == encode(show.get("variables")), "b2_binary_input_values"
    )
    backend = fields("/Plan/13/0/Backend", {1, 2, 3})
    require(
        set(backend) == {1, 2, 3}
        and backend[1] == b"local"
        and backend[3] == b"default",
        "b2_binary_backend",
    )
    backend_value, backend_unknown = b2_cty_projection(
        scanner,
        "/Plan/13/0/Backend/2/0/Dynamic/1/0/MessagePack",
        ["object", {"path": "string", "workspace_dir": "string"}],
    )
    require(
        backend_value == {"path": None, "workspace_dir": None}
        and backend_unknown == {},
        "b2_binary_backend_config",
    )
    schema_block = mapping(client_schema.get("block"))
    resource_type = b2_schema_type(schema_block)

    def path_steps(path: str) -> tuple[str | int, ...]:
        content = fields(path, {1}, {1})
        result: list[str | int] = []
        require(count(path, 1) <= 32, "b2_binary_path_depth")
        for index in range(count(path, 1)):
            child = path + f"/1/{index}/Step"
            selector = fields(child, {1, 2})
            require(len(selector) == 1, "b2_binary_path_selector")
            if 1 in selector:
                require(isinstance(selector[1], bytes), "b2_binary_path_attribute")
                assert isinstance(selector[1], bytes)
                result.append(selector[1].decode("utf-8"))
            else:
                value, unknown = b2_cty_projection(
                    scanner,
                    child + "/2/0/Dynamic/1/0/MessagePack",
                    "dynamic",
                )
                require(
                    type(value) in (str, int) and unknown == {}, "b2_binary_path_index"
                )
                assert isinstance(value, (str, int)) and not isinstance(value, bool)
                result.append(value)
        require(set(content) <= {1}, "b2_binary_path")
        return tuple(result)

    relevant: list[JSON] = []
    for index in range(count("/Plan", 15)):
        path = f"/Plan/15/{index}/Attribute"
        entry = fields(path, {1, 2})
        require(
            set(entry) == {1, 2} and entry[1] == b"auth0_client.synthetic",
            "b2_binary_relevant_address",
        )
        relevant.append(
            {
                "resource": "auth0_client.synthetic",
                "attribute": list(path_steps(path + "/2/0/Path")),
            }
        )
    require(
        sorted(encode(item) for item in relevant)
        == sorted(
            encode(item) for item in sequence(show.get("relevant_attributes", []))
        ),
        "b2_binary_relevant_attributes",
    )
    for number, key in ((3, "resource_changes"), (18, "resource_drift")):
        rows = sequence(show.get(key, []))
        require(count("/Plan", number) == len(rows) <= 1, "b2_binary_resource_count")
        for index, raw in enumerate(rows):
            row = mapping(raw)
            path = f"/Plan/{number}/{index}/Resource"
            resource = fields(path, {8, 9, 10, 13})
            require(
                {8, 9, 13} <= set(resource)
                and resource[13] == b"auth0_client.synthetic"
                and resource[8] == b'provider["registry.terraform.io/auth0/auth0"]',
                "b2_binary_resource_identity",
            )
            change_path = path + "/9/0/Change"
            change = fields(change_path, {1, 2, 3, 4}, {2, 3, 4})
            detail = mapping(row.get("change"))
            action = change.get(1, 0)
            expected_action = (
                1
                if stage == "B" and number == 3
                else 3
                if b2u and stage == "U" and number == 3
                else 0
                if number == 3
                else 3
            )
            require(
                action == expected_action
                and detail.get("actions")
                == [{0: "no-op", 1: "create", 3: "update"}[expected_action]]
                and count(change_path, 2) == (2 if expected_action == 3 else 1),
                "b2_binary_resource_action",
            )
            value_rows = [
                b2_cty_projection(
                    scanner,
                    change_path + f"/2/{ordinal}/Dynamic/1/0/MessagePack",
                    resource_type,
                )
                for ordinal in range(count(change_path, 2))
            ]
            before, before_unknown = (
                (None, {}) if expected_action == 1 else value_rows[0]
            )
            after, after_unknown = value_rows[-1]
            require(
                before_unknown == {}
                and encode(before) == encode(detail.get("before"))
                and encode(after) == encode(detail.get("after"))
                and encode(after_unknown) == encode(detail.get("after_unknown")),
                "b2_binary_values_unknowns",
            )
            for field_number, field_name, value, unknown in (
                (3, "before_sensitive", before, before_unknown),
                (4, "after_sensitive", after, after_unknown),
            ):
                paths = [
                    path_steps(change_path + f"/{field_number}/{ordinal}/Path")
                    for ordinal in range(count(change_path, field_number))
                ]
                require(
                    len(set(paths)) == len(paths), "b2_binary_duplicate_sensitive_path"
                )
                require(
                    encode(b2_sensitive_mask(value, schema_block, set(paths), unknown))
                    == encode(detail.get(field_name)),
                    "b2_binary_sensitive_mask",
                )
            private = resource.get(10, b"")
            require(isinstance(private, bytes), "b2_binary_private_type")
            assert isinstance(private, bytes)
            if (stage == "B" or (b2u and stage == "U")) and number == 3:
                require(
                    private == b'{"_new_extra_shim":{}}',
                    "b2u_binary_changed_plan_private"
                    if b2u
                    else "b2_binary_bootstrap_private",
                )
            elif number == 3 or private:
                # A normal no-op carries the prior SDK private bytes; an absent
                # field cannot stand in for the nonempty JSON-null payload.
                require(number != 3 or bool(private), "b2_binary_missing_private")
                require(previous is not None, "b2_binary_unbound_private")
                assert previous is not None
                old_instance = mapping(
                    sequence(
                        mapping(
                            sequence(mapping(strict_json(previous))["resources"])[0]
                        )["instances"]
                    )[0]
                )
                require(
                    private
                    == base64.b64decode(
                        string(old_instance.get("private", "")), validate=True
                    ),
                    "b2_binary_private_changed",
                )
    previous_member = mapping(scanner.json_documents.get(("tfstate-prev", "")))
    current_member = mapping(scanner.json_documents.get(("tfstate", "")))
    if previous is None:
        require(stage == "B", "b2_binary_previous_required")
        for document in (previous_member, current_member):
            require(
                set(document)
                <= {
                    "version",
                    "terraform_version",
                    "serial",
                    "lineage",
                    "outputs",
                    "resources",
                    "check_results",
                }
                and document.get("version") == 4
                and document.get("terraform_version") == TF_VERSION
                and document.get("serial") == 0
                and document.get("lineage") == ""
                and document.get("outputs") == {}
                and document.get("resources") == []
                and document.get("check_results") is None,
                "b2_binary_bootstrap_empty_state",
            )
    else:
        old = b2_state_structure(previous)
        expected_previous = dict(old)
        expected_previous.update({"serial": 0, "lineage": ""})
        require(
            encode(previous_member) == encode(expected_previous),
            "b2_binary_previous_state",
        )
        prior_values = mapping(mapping(show.get("prior_state")).get("values"))
        prior_resources = sequence(
            mapping(prior_values.get("root_module")).get("resources")
        )
        require(len(prior_resources) == 1, "b2_binary_prior_show")
        refreshed = mapping(prior_resources[0])
        expected_current = mapping(strict_json(encode(old)))
        instance = mapping(
            sequence(mapping(sequence(expected_current["resources"])[0])["instances"])[
                0
            ]
        )
        instance["attributes"] = refreshed.get("values")
        require(
            encode(current_member) == encode(expected_current),
            "b2_binary_refreshed_state",
        )


def bind_saved_b2_apply(
    path: Path,
    raw: JSON,
    binding: Record,
    state: Record,
    service: Record,
    checkpoint: str,
    seals: dict[str, str],
) -> Record:
    """Keep the old B2 consumption barrier closed to old inputs and commands."""
    return _bind_saved_key_material_apply(
        path, raw, binding, state, service, checkpoint, seals, b2u=False
    )


def bind_saved_b2u_apply(
    path: Path,
    raw: JSON,
    binding: Record,
    state: Record,
    service: Record,
    checkpoint: str,
    seals: dict[str, str],
) -> Record:
    """Reject a stale epoch before any configured-removal plan consumption."""
    return _bind_saved_key_material_apply(
        path, raw, binding, state, service, checkpoint, seals, b2u=True
    )


def _bind_saved_key_material_apply(
    path: Path,
    raw: JSON,
    binding: Record,
    state: Record,
    service: Record,
    checkpoint: str,
    seals: dict[str, str],
    *,
    b2u: bool,
) -> Record:
    from contract import (
        B2_COMMANDS,
        B2U_COMMANDS,
        b2_command,
        b2u_command,
        b2u_epoch,
        digest,
        validate_b2_input_binding,
        validate_b2_service,
        validate_b2_state_binding,
        validate_b2u_input_binding,
        validate_b2u_service,
        validate_b2u_state_binding,
    )

    row = (b2u_command if b2u else b2_command)(checkpoint)
    input_validator = validate_b2u_input_binding if b2u else validate_b2_input_binding
    state_validator = validate_b2u_state_binding if b2u else validate_b2_state_binding
    service_validator = validate_b2u_service if b2u else validate_b2_service
    require(row.command == "apply", "b2_saved_apply_command")
    case, stage = row.case_id, row.stage
    plan = mapping(
        raw,
        (
            "path",
            "sha256",
            "bytes",
            "state",
            "input_binding",
            "service",
            "consumed",
            "plan_checkpoint_ref",
            "show_checkpoint_ref",
            "show_sha256",
        ),
    )
    require(
        plan["path"] == path.name == row.arguments[-1] and plan["consumed"] is False,
        "b2_saved_plan_identity_consumption",
    )
    state = state_validator(state, case)
    old_state = state_validator(plan["state"], case)
    require(
        {key: value for key, value in state.items() if key != "checkpoint_ref"}
        == {key: value for key, value in old_state.items() if key != "checkpoint_ref"},
        "b2_saved_plan_state_changed",
    )
    require(
        service_validator(service) == service_validator(plan["service"]),
        "b2_saved_plan_service_changed",
    )
    current_input = input_validator(binding, case)
    original_input = input_validator(plan["input_binding"], case)
    if b2u:
        require(
            current_input["input_epoch"]
            == original_input["input_epoch"]
            == b2u_epoch(checkpoint),
            "b2u_saved_plan_epoch",
        )
    require(
        {
            key: value
            for key, value in current_input.items()
            if key != "regular_inputs_manifest_sha256"
        }
        == {
            key: value
            for key, value in original_input.items()
            if key != "regular_inputs_manifest_sha256"
        },
        "b2_saved_plan_input_changed",
    )
    for command, reference_field in (
        ("plan", "plan_checkpoint_ref"),
        ("show_plan", "show_checkpoint_ref"),
    ):
        producer = next(
            item
            for item in (B2U_COMMANDS if b2u else B2_COMMANDS)
            if item.case_id == case and item.stage == stage and item.command == command
        )
        reference = "checkpoints/" + producer.checkpoint + "/manifest.json"
        require(
            plan[reference_field] == reference and reference in seals,
            "b2_saved_plan_unsealed",
        )
        digest(seals[reference])
    size = integer(plan["bytes"], 1)
    require(size <= 33554432, "b2_saved_plan_size")
    verify_snapshot_copy(path, digest(plan["sha256"]), size)
    show_path = path.parent.parent / "capture" / stage / "show_plan.stdout"
    info = show_path.lstat()
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and info.st_uid == os.getuid()
        and info.st_mode & 0o777 == 0o600
        and 0 < info.st_size <= 8388608,
        "b2_saved_show_original",
    )
    verify_snapshot_copy(show_path, digest(plan["show_sha256"]), info.st_size)
    plan["consumed"] = True
    return plan


def b2_read_plan_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    previous_resource: Record,
    baseline: Record,
    domain: str,
) -> Record:
    """Retain the original B2 N/R/E read-only resource-action domain."""
    return _key_material_read_plan_document(
        raw,
        case,
        stage,
        certificate,
        ca_certificate,
        canaries,
        previous_resource,
        baseline,
        domain,
        b2u=False,
    )


def b2u_read_plan_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    previous_resource: Record,
    baseline: Record,
    domain: str,
) -> Record:
    """Bind N normalization, U removal and V verification to the actual prior state."""
    return _key_material_read_plan_document(
        raw,
        case,
        stage,
        certificate,
        ca_certificate,
        canaries,
        previous_resource,
        baseline,
        domain,
        b2u=True,
    )


def _key_material_read_plan_document(
    raw: JSON,
    case: str,
    stage: str,
    certificate: str,
    ca_certificate: str,
    canaries: dict[str, str],
    previous_resource: Record,
    baseline: Record,
    domain: str,
    *,
    b2u: bool,
) -> Record:
    from contract import B2_CASES, B2_STAGES, B2U_CASES, B2U_STAGES, choice

    choice(case, B2U_CASES if b2u else B2_CASES)
    stages = B2U_STAGES if b2u else B2_STAGES[case]
    choice(stage, stages[1:])
    previous_stage = stages[stages.index(stage) - 1]
    attributes = b2u_attributes if b2u else b2_attributes
    state_document = b2u_state_document if b2u else b2_state_document
    previous_values = attributes(
        previous_resource.get("values"),
        case,
        previous_stage,
        certificate,
        ca_certificate,
        canaries,
        baseline,
    )
    document = (
        b2u_plan_envelope(raw, case, stage, ca_certificate, canaries, domain)
        if b2u
        else b2_plan_envelope(raw, case, ca_certificate, canaries, domain)
    )
    resource = state_document(
        document.get("prior_state"),
        case,
        "N" if b2u and stage == "U" else stage,
        certificate,
        ca_certificate,
        canaries,
        baseline,
    )
    require(
        integer(resource.get("schema_version"))
        == integer(previous_resource.get("schema_version")),
        "b2_read_plan_schema_version",
    )
    b2_configuration_document(
        document.get("configuration"), integer(resource["schema_version"])
    )
    current_values = mapping(resource.get("values"))
    before_sensitive = mapping(previous_resource.get("sensitive_values"))
    after_sensitive = mapping(resource.get("sensitive_values"))
    expected_sensitive = dict(before_sensitive)
    if stage == "N":
        before_jwt = sequence(before_sensitive.get("jwt_configuration"))
        after_jwt = sequence(after_sensitive.get("jwt_configuration"))
        require(
            "client_metadata" not in before_sensitive
            and after_sensitive.get("client_metadata") == {}
            and len(before_jwt) == len(after_jwt) == 1
            and "scopes" not in mapping(before_jwt[0])
            and mapping(after_jwt[0]).get("scopes") == {},
            "b2_empty_map_sensitivity_transition",
        )
        expected_sensitive["client_metadata"] = {}
        expected_sensitive["jwt_configuration"] = [
            {**mapping(before_jwt[0]), "scopes": {}}
        ]
    if not b2u:
        for sensitive_field in ("signing_keys", "encryption_key"):
            if sensitive_field in after_sensitive:
                expected_sensitive[sensitive_field] = after_sensitive[sensitive_field]
            else:
                expected_sensitive.pop(sensitive_field, None)
    require(
        encode(expected_sensitive) == encode(after_sensitive),
        "b2_non_key_material_sensitivity_delta",
    )
    drift = sequence(document.get("resource_drift", []))
    require(len(drift) <= 1, "b2_read_plan_drift_count")
    unchanged_refresh = (
        stage in ("U", "V") if b2u else stage == "R" and case in ("B2P", "B2H")
    )
    require(not unchanged_refresh or not drift, "b2_unchanged_refresh_drift")
    if drift:
        change = mapping(
            drift[0], ("address", "mode", "type", "name", "provider_name", "change")
        )
        require(
            all(
                change[key] == resource[key]
                for key in (
                    "address",
                    "mode",
                    "type",
                    "name",
                    "provider_name",
                )
            ),
            "b2_drift_resource_identity",
        )
        detail = mapping(
            change["change"],
            (
                "actions",
                "before",
                "after",
                "after_unknown",
                "before_sensitive",
                "after_sensitive",
            ),
        )
        require(
            detail["actions"] == ["update"]
            and detail["after_unknown"] == {}
            and encode(detail["before"]) == encode(previous_values)
            and encode(detail["after"]) == encode(current_values)
            and encode(detail["before_sensitive"]) == encode(before_sensitive)
            and encode(detail["after_sensitive"]) == encode(after_sensitive),
            "b2_exact_field_drift",
        )
    else:
        require(
            encode(previous_values) == encode(current_values)
            and encode(before_sensitive) == encode(after_sensitive),
            "b2_missing_field_drift",
        )
    planned = mapping(document.get("planned_values"))
    require(
        set(planned) <= {"outputs", "root_module"} and planned.get("outputs", {}) == {},
        "b2_read_plan_outputs",
    )
    changes = sequence(document.get("resource_changes", []))
    if stage == "V" if b2u else stage in ("R", "E"):
        require(
            not changes and planned.get("root_module") == {},
            "b2_refresh_only_planned_actions",
        )
        if b2u:
            require(document["applyable"] is False, "b2u_verify_plan_not_applyable")
    else:
        root = mapping(planned.get("root_module"), ("resources",))
        planned_resources = sequence(root["resources"])
        require(
            len(planned_resources) == len(changes) == 1,
            "b2_normal_plan_resource_count",
        )
        planned_resource = mapping(planned_resources[0])
        expected_resource = dict(resource)
        expected_values = dict(current_values)
        if b2u and stage == "U":
            require(document["applyable"] is True, "b2u_update_plan_applyable")
            expected_values["encryption_key"] = {}
            attributes(
                expected_values,
                case,
                stage,
                certificate,
                ca_certificate,
                canaries,
                baseline,
            )
            expected_resource["values"] = expected_values
        require(
            encode(planned_resource) == encode(expected_resource),
            "b2_normal_plan_refreshed_values",
        )
        change = mapping(
            changes[0], ("address", "mode", "type", "name", "provider_name", "change")
        )
        require(
            all(
                change[key] == resource[key]
                for key in (
                    "address",
                    "mode",
                    "type",
                    "name",
                    "provider_name",
                )
            ),
            "b2_normal_plan_resource_identity",
        )
        detail = mapping(
            change["change"],
            (
                "actions",
                "before",
                "after",
                "after_unknown",
                "before_sensitive",
                "after_sensitive",
            ),
        )
        require(
            detail["actions"] == (["update"] if b2u and stage == "U" else ["no-op"])
            and detail["after_unknown"] == {}
            and encode(detail["before"]) == encode(current_values)
            and encode(detail["after"]) == encode(expected_values)
            and encode(detail["before_sensitive"]) == encode(after_sensitive)
            and encode(detail["after_sensitive"]) == encode(after_sensitive),
            "b2u_normal_plan_exact_action" if b2u else "b2_normal_plan_noop_only",
        )
        if b2u and stage == "U":
            return planned_resource
    return resource


def b2_state_transition(
    before: bytes | None,
    after: bytes | None,
    before_backup: bytes | None,
    after_backup: bytes | None,
    command: str,
) -> None:
    """Bind actual current/backup generations without inventing serial values."""
    from contract import B2_COMMANDS

    require(
        command in {row.command for row in B2_COMMANDS},
        "b2_state_transition_command",
    )
    if command != "apply":
        require(
            after == before and after_backup == before_backup,
            "b2_read_command_state_write",
        )
        return
    require(after is not None, "b2_apply_state_missing")
    assert after is not None
    current = mapping(strict_json(after))
    current_serial = integer(current.get("serial"))
    require(bool(string(current.get("lineage"))), "b2_apply_lineage_missing")
    if before is None:
        require(
            before_backup is None and after_backup is None,
            "b2_bootstrap_backup_identity",
        )
        return
    previous = mapping(strict_json(before))
    require(
        current["lineage"] == previous.get("lineage"),
        "b2_apply_lineage_changed",
    )
    previous_serial = integer(previous.get("serial"))
    expected = dict(previous)
    expected["serial"] = current_serial
    if encode(expected) == encode(current):
        require(
            current_serial == previous_serial
            and after == before
            and after_backup == before_backup,
            "b2_no_change_state_generation",
        )
    else:
        require(
            current_serial == previous_serial + 1 and after_backup == before,
            "b2_changed_state_backup_generation",
        )


def b2u_state_transition(
    before: bytes | None,
    after: bytes | None,
    before_backup: bytes | None,
    after_backup: bytes | None,
    checkpoint: str,
) -> None:
    """Bind N+1, U+2 and unchanged V without widening historical B2 rules."""
    from contract import b2u_command

    row = b2u_command(checkpoint)
    if row.command == "apply" and row.stage == "U":
        require(before is not None and after is not None, "b2u_changed_state_required")
        assert before is not None and after is not None
        previous, current = b2_state_structure(before), b2_state_structure(after)
        require(current["lineage"] == previous["lineage"], "b2_apply_lineage_changed")
        expected = dict(previous)
        expected["serial"] = current["serial"]
        require(encode(expected) != encode(current), "b2_no_change_state_generation")
        # The pinned managed-update hook and final write each increment serial.
        # Both compare with the read snapshot; the single backup stays S_N.
        require(
            integer(current["serial"]) == integer(previous["serial"]) + 2
            and after_backup == before,
            "b2u_changed_state_generation",
        )
        return
    b2_state_transition(before, after, before_backup, after_backup, row.command)
    if row.command != "apply":
        return
    if row.stage == "B":
        require(before is None, "b2u_create_state_precondition")
    elif row.stage == "N":
        require(before is not None and after is not None, "b2u_changed_state_required")
        assert before is not None and after is not None
        previous, current = b2_state_structure(before), b2_state_structure(after)
        require(
            integer(current["serial"]) == integer(previous["serial"]) + 1
            and after_backup == before,
            "b2u_changed_state_generation",
        )
    else:
        require(
            before is not None and after == before and after_backup == before_backup,
            "b2u_verify_state_identity",
        )


def validate_lifecycle_drift(raw: JSON, stage: str) -> None:
    """Keep the historical LC2-only normalization boundary unchanged."""
    _validate_collection_drift(raw, stage == "LC2")


def validate_c5_drift(raw: JSON, stage: str) -> None:
    """The selected C5 N comparison permits only the same exact nine-field delta."""
    from contract import c5_input

    c5_input(stage)
    _validate_collection_drift(raw, stage == "N")


def _validate_collection_drift(raw: JSON, allowed: bool) -> None:
    """Validate the complete nine-field delta without relaxing other fields."""
    from contract import RESOURCE_ADDRESSES, encode

    drift = sequence(raw)
    if not drift:
        return
    require(allowed and len(drift) == 1, "lifecycle_unapproved_drift")
    item = mapping(
        drift[0], ("address", "mode", "type", "name", "provider_name", "change")
    )
    require(
        item["address"] == RESOURCE_ADDRESSES[0]
        and item["mode"] == "managed"
        and item["type"] == "auth0_client"
        and item["name"] == "synthetic"
        and item["provider_name"] == "registry.terraform.io/auth0/auth0",
        "lifecycle_drift_resource",
    )
    change = mapping(
        item["change"],
        (
            "actions",
            "before",
            "after",
            "after_unknown",
            "before_sensitive",
            "after_sensitive",
        ),
    )
    require(
        change["actions"] == ["update"] and change["after_unknown"] == {},
        "lifecycle_drift_action",
    )

    def normalized(value: JSON, *, sensitive: bool) -> Record:
        result = mapping(strict_json(encode(value)))
        lists = (
            "allowed_clients",
            "allowed_logout_urls",
            "allowed_origins",
            "async_approval_notification_channels",
            "client_aliases",
            "organization_discovery_methods",
            "web_origins",
        )
        for key in (*lists, "client_metadata"):
            require(
                key not in result
                if sensitive
                else key in result and result[key] is None,
                "lifecycle_drift_before_collection",
            )
            result[key] = [] if key in lists else {}
        jwt = sequence(result.get("jwt_configuration"))
        require(len(jwt) == 1, "lifecycle_drift_jwt_scope")
        settings = mapping(jwt[0])
        require(
            "scopes" not in settings
            if sensitive
            else "scopes" in settings and settings["scopes"] is None,
            "lifecycle_drift_before_scopes",
        )
        settings["scopes"] = {}
        return result

    before = mapping(change["before"])
    require(
        before.get("id") == "gmi-synthetic-client"
        and before.get("client_id") == "gmi-synthetic-client",
        "lifecycle_drift_identity",
    )
    require(
        encode(normalized(before, sensitive=False)) == encode(change["after"])
        and encode(normalized(change["before_sensitive"], sensitive=True))
        == encode(change["after_sensitive"]),
        "lifecycle_drift_exact_delta",
    )


def lifecycle_plan_document(raw: bytes, stage: str) -> None:
    """Plan actions and persisted marker are semantic gates separate from omission."""
    from contract import RESOURCE_ADDRESSES, encode, lifecycle_input

    _, marker = lifecycle_input(stage)
    document = mapping(strict_json(raw))
    require(document.get("terraform_version") == TF_VERSION, "lifecycle_plan_version")
    require(
        document.get("complete") is True
        and document.get("errored") is False
        and document.get("deferred_changes", []) == []
        and document.get("output_changes", {}) == {},
        "lifecycle_complete_plan",
    )
    validate_lifecycle_drift(document.get("resource_drift", []), stage)
    changes = sequence(document.get("resource_changes", []))
    actual: dict[str, JSON] = {}
    for raw_change in changes:
        change = mapping(raw_change)
        address = string(change.get("address"))
        require(
            address in RESOURCE_ADDRESSES and address not in actual,
            "lifecycle_plan_scope",
        )
        detail = mapping(change.get("change"))
        actual[address] = detail.get("actions")
        if address == RESOURCE_ADDRESSES[1]:
            after = mapping(detail.get("after"))
            require(
                integer(after.get("client_secret_wo_version"), 1) == marker,
                "lifecycle_planned_marker",
            )
    if stage == "LC1":
        expected: dict[str, JSON] = {
            address: ["create"] for address in RESOURCE_ADDRESSES
        }
        require(actual == expected, "lifecycle_bootstrap_actions")
    elif stage == "LC5":
        require(
            actual
            == {RESOURCE_ADDRESSES[0]: ["no-op"], RESOURCE_ADDRESSES[1]: ["update"]},
            "lifecycle_update_actions",
        )
    else:
        require(
            all(actions == ["no-op"] for actions in actual.values()),
            "lifecycle_noop_actions",
        )
        if stage in ("LC2", "LC3"):
            require(set(actual) == set(RESOURCE_ADDRESSES), "lifecycle_noop_resources")
    planned = mapping(document.get("planned_values"))
    require(planned.get("outputs", {}) == {}, "lifecycle_planned_outputs")
    root = mapping(planned.get("root_module"))
    if stage in ("LC4", "LC6"):
        require(not changes and root == {}, "lifecycle_refresh_only_changes")
        lifecycle_state_document(encode(document.get("prior_state")), stage)
        return
    resources = sequence(root.get("resources"))
    require(
        len(resources) == 2 and not root.get("child_modules"), "lifecycle_planned_scope"
    )
    addresses = set()
    for item in resources:
        resource = mapping(item)
        address = string(resource.get("address"))
        require(
            address in RESOURCE_ADDRESSES and address not in addresses,
            "lifecycle_planned_address",
        )
        addresses.add(address)
        if address == RESOURCE_ADDRESSES[1]:
            values = mapping(resource.get("values"))
            require(
                integer(values.get("client_secret_wo_version"), 1) == marker,
                "lifecycle_planned_version",
            )


def c5_plan_document(raw: bytes, stage: str) -> None:
    """Enforce the four fixed C5 plan contracts against complete Terraform JSON."""
    from contract import RESOURCE_ADDRESSES, c5_input

    _, marker = c5_input(stage)
    document = mapping(strict_json(raw))
    require(
        document.get("terraform_version") == TF_VERSION
        and document.get("complete") is True
        and document.get("errored") is False
        and document.get("deferred_changes", []) == []
        and document.get("output_changes", {}) == {},
        "c5_complete_plan",
    )
    validate_c5_drift(document.get("resource_drift", []), stage)
    planned = mapping(document.get("planned_values"))
    require(planned.get("outputs", {}) == {}, "c5_planned_outputs")
    root = mapping(planned.get("root_module"))
    changes = sequence(document.get("resource_changes", []))
    if stage == "R":
        require(not changes and root == {}, "c5_refresh_only_changes")
        c5_state_document(encode(document.get("prior_state")), stage)
        return
    actions: Record = {}
    for raw_change in changes:
        change = mapping(raw_change)
        address = string(change.get("address"))
        require(
            address in RESOURCE_ADDRESSES
            and address not in actions
            and change.get("mode") == "managed"
            and change.get("provider_name") == "registry.terraform.io/auth0/auth0",
            "c5_plan_resource",
        )
        detail = mapping(change.get("change"))
        require(
            "importing" not in detail
            and "deposed" not in change
            and detail.get("replace_paths", []) == [],
            "c5_plan_import_or_replacement",
        )
        if stage == "N":
            require(
                detail.get("after_unknown", {}) == {}
                and encode(detail.get("before")) == encode(detail.get("after")),
                "c5_normal_plan_not_noop",
            )
        actions[address] = detail.get("actions")
        if address == RESOURCE_ADDRESSES[1]:
            after = mapping(detail.get("after"))
            require(
                integer(after.get("client_secret_wo_version"), 1) == marker
                and after.get("client_id") in (None, "gmi-synthetic-client")
                and after.get("authentication_method") == "client_secret_basic",
                "c5_planned_credentials",
            )
            if stage == "U":
                before = mapping(detail.get("before"))
                require(
                    integer(before.get("client_secret_wo_version"), 1) == 1,
                    "c5_update_before_marker",
                )
                expected_after = dict(before)
                expected_after["client_secret_wo_version"] = 2
                require(
                    encode(expected_after) == encode(after),
                    "c5_update_marker_only",
                )
    expected: Record = {
        RESOURCE_ADDRESSES[0]: ["create" if stage == "B" else "no-op"],
        RESOURCE_ADDRESSES[1]: [
            "create" if stage == "B" else "update" if stage == "U" else "no-op"
        ],
    }
    require(encode(actions) == encode(expected), "c5_plan_actions")
    resources = sequence(root.get("resources"))
    require(len(resources) == 2 and not root.get("child_modules"), "c5_planned_scope")
    seen: set[str] = set()
    for raw_resource in resources:
        resource = mapping(raw_resource)
        address = string(resource.get("address"))
        require(
            address in RESOURCE_ADDRESSES and address not in seen,
            "c5_planned_address",
        )
        seen.add(address)
        if address == RESOURCE_ADDRESSES[1]:
            require(
                integer(
                    mapping(resource.get("values")).get("client_secret_wo_version"),
                    1,
                )
                == marker,
                "c5_planned_marker",
            )


def bind_saved_lifecycle_apply(
    path: Path,
    raw: JSON,
    binding: Record,
    state: Record,
    stage: str,
    *,
    c5_case: str | None = None,
) -> Record:
    """Consume one unchanged source-owned plan with its recorded live inputs."""
    from contract import (
        LIFECYCLE_COMMANDS,
        digest,
        validate_input_binding,
        validate_state_binding,
    )

    plan = mapping(
        raw,
        (
            "path",
            "sha256",
            "bytes",
            "state",
            "input_binding",
            "consumed",
            "never_consumable",
        ),
    )
    from contract import C5_CASES, C5_COMMANDS, choice

    if c5_case is not None:
        choice(c5_case, C5_CASES)
    validate_input_binding(binding, stage, c5=c5_case is not None)
    identity = validate_input_binding(
        plan["input_binding"], stage, c5=c5_case is not None
    )
    validate_state_binding(state)
    validate_state_binding(plan["state"])
    commands = (
        tuple(item for item in C5_COMMANDS if item.case_id == c5_case)
        if c5_case is not None
        else LIFECYCLE_COMMANDS
    )
    row = next(
        (item for item in commands if item.stage == stage and item.command == "apply"),
        None,
    )
    require(row is not None, "lifecycle_stage_has_no_apply")
    assert row is not None
    require(path.name == plan["path"] == row.arguments[-1], "lifecycle_plan_stage")
    require(
        plan["consumed"] is False and plan["never_consumable"] is False,
        "lifecycle_plan_consumed",
    )
    require(plan["state"] == state, "lifecycle_stale_plan_state")
    verify_snapshot_copy(path, plan["sha256"], plan["bytes"])
    require(
        digest(plan["sha256"]) == binding["plan_sha256"], "lifecycle_apply_plan_hash"
    )
    require(
        all(
            binding[key] == identity[key]
            for key in (
                "token_channel",
                "login_channel",
                "marker",
                "domain_ref",
                "hcl_sha256",
                "lock_sha256",
            )
        ),
        "lifecycle_apply_input_mismatch",
    )
    plan["consumed"] = True
    return plan


def bind_saved_c5_apply(
    path: Path, raw: JSON, binding: Record, state: Record, stage: str, case: str
) -> Record:
    """Bind the C5 source-owned saved apply through the shared single-use owner."""
    return bind_saved_lifecycle_apply(path, raw, binding, state, stage, c5_case=case)


def lifecycle_state_document(raw: bytes, stage: str) -> None:
    from contract import lifecycle_input

    marker = lifecycle_input(stage)[1]
    _credential_state_document(raw, marker)


def c5_state_document(raw: bytes, stage: str) -> None:
    from contract import c5_input

    _credential_state_document(raw, c5_input(stage)[1])


def _credential_state_document(raw: bytes, marker: int) -> None:
    from contract import RESOURCE_ADDRESSES

    document = mapping(strict_json(raw))
    require(
        document.get("terraform_version") == TF_VERSION, "lifecycle_show_state_version"
    )
    values = mapping(document.get("values"))
    require(values.get("outputs", {}) == {}, "lifecycle_show_state_outputs")
    root = mapping(values.get("root_module"))
    resources = sequence(root.get("resources"))
    require(
        len(resources) == 2 and not root.get("child_modules"),
        "lifecycle_show_state_scope",
    )
    addresses: set[str] = set()
    for item in resources:
        resource = mapping(item)
        address = string(resource.get("address"))
        require(
            address in RESOURCE_ADDRESSES
            and address not in addresses
            and resource.get("mode") == "managed",
            "lifecycle_show_state_address",
        )
        addresses.add(address)
        attributes = mapping(resource.get("values"))
        require(
            attributes.get("id") == "gmi-synthetic-client", "lifecycle_show_state_id"
        )
        if address == RESOURCE_ADDRESSES[1]:
            require(
                integer(attributes.get("client_secret_wo_version"), 1) == marker
                and attributes.get("authentication_method") == "client_secret_basic"
                and attributes.get("client_id") == "gmi-synthetic-client",
                "lifecycle_show_state_credentials",
            )


def verify_input_inventory(
    root: Path,
    declared: Record,
    *,
    retained_artifacts: dict[str, Record] | None = None,
) -> list[JSON]:
    """Verify declared original identities and retain a completed physical prefix."""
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
        if retained_artifacts is not None:
            retained_artifacts[path.absolute().as_posix()] = mapping(metadata[-1])
    return metadata


def lifecycle_controls(root: Path, canaries: dict[str, str]) -> list[JSON]:
    """Retain exactly the eleven approved LC detector and identity controls."""
    from contract import (
        LIFECYCLE_CONTROL_IDS,
        REGISTRY_SCHEMA,
        encode,
        validate_input_binding,
    )
    from isolation import input_role

    require(root.is_dir() and not root.is_symlink(), "lifecycle_control_root")
    channels = {
        name: canaries[name]
        for name in (
            "initial_secret",
            "token",
            "login_v1",
            "same_marker_changed",
            "login_v2",
        )
    }
    require(len(set(channels.values())) == 5, "lifecycle_control_channels")

    def state(marker: int, attributes: Record, private: Record | None = None) -> bytes:
        return encode(
            {
                "version": 4,
                "terraform_version": TF_VERSION,
                "serial": 1,
                "lineage": "synthetic-control-lineage",
                "outputs": {},
                "resources": [
                    {
                        "mode": "managed",
                        "type": "auth0_client",
                        "name": "synthetic",
                        "instances": [
                            {
                                "schema_version": 0,
                                "attributes": {"id": "gmi-synthetic-client"},
                            }
                        ],
                    },
                    {
                        "mode": "managed",
                        "type": "auth0_client_credentials",
                        "name": "synthetic",
                        "instances": [
                            {
                                "schema_version": 0,
                                "attributes": {
                                    "id": "gmi-synthetic-client",
                                    "client_id": "gmi-synthetic-client",
                                    "authentication_method": "client_secret_basic",
                                    "client_secret_wo_version": marker,
                                    **attributes,
                                },
                                "private": base64.b64encode(
                                    encode(private or {})
                                ).decode("ascii"),
                            }
                        ],
                    },
                ],
            }
        )

    def varint(number: int) -> bytes:
        result = bytearray()
        while number >= 128:
            result.append((number & 127) | 128)
            number >>= 7
        result.append(number)
        return bytes(result)

    clean = state(2, {})
    old_state = state(1, {}, {"prior": channels["login_v1"]})
    base_plan = (
        b"\x08\x03" + varint(14 * 8 + 2) + varint(len(TF_VERSION)) + TF_VERSION.encode()
    )

    def saved_plan(previous: bytes, configuration: bytes) -> bytes:
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, value in (
                ("tfplan", base_plan),
                ("tfstate", clean),
                ("tfstate-prev", previous),
                (
                    "tfconfig/modules.json",
                    b'[{"Key":"","Dir":"/evidence/outputs/work"}]',
                ),
                ("tfconfig/m-/main.tf", configuration),
                (".terraform.lock.hcl", b"# synthetic detector control\n"),
            ):
                archive.writestr(name, value)
        return stream.getvalue()

    wrong_binding: Record = {
        "registry_sha256": "0" * 64,
        "token_channel": "T",
        "login_channel": "V2",
        "marker": 1,
        "domain_ref": "synthetic-endpoint",
        "hcl_sha256": "1" * 64,
        "lock_sha256": "2" * 64,
        "plan_sha256": "3" * 64,
    }
    unknown_registry: Record = {
        "schema": REGISTRY_SCHEMA,
        "entries": [
            {
                "path": "engine-created.tfstate",
                "sha256": "0" * 64,
                "type": "file",
                "bytes": 0,
                "producer": "worker",
                "checkpoint_id": None,
                "class": "helper",
            }
        ],
    }
    cases: list[tuple[str, bytes, str, set[str]]] = [
        (
            "lifecycle-current-v1",
            state(1, {"client_secret_wo": channels["login_v1"]}),
            "state",
            {"login_v1"},
        ),
        (
            "lifecycle-current-v2",
            state(2, {"client_secret_wo": channels["login_v2"]}),
            "state",
            {"login_v2"},
        ),
        ("lifecycle-backup-old-only", old_state, "state", {"login_v1"}),
        (
            "lifecycle-plan-prev-old-only",
            saved_plan(old_state, b"# clean control\n"),
            "plan",
            {"login_v1"},
        ),
        (
            "lifecycle-config-diagnostic",
            saved_plan(clean, ("# " + channels["same_marker_changed"]).encode()),
            "plan",
            {"same_marker_changed"},
        ),
        (
            "lifecycle-all-five",
            state(
                2,
                {"client_secret_wo": channels["login_v2"]},
                {
                    "initial": channels["initial_secret"],
                    "provisioning": channels["token"],
                    "prior": channels["login_v1"],
                    "tmp_payload": channels["same_marker_changed"],
                },
            ),
            "state",
            set(channels),
        ),
        ("lifecycle-negative", clean, "state", set()),
        (
            "lifecycle-missing-snapshot",
            encode({"expected_sha256": sha256(b"original"), "expected_bytes": 8}),
            "missing",
            set(),
        ),
        ("lifecycle-tampered-snapshot", encode({"copy": "changed"}), "tampered", set()),
        ("lifecycle-wrong-input-version", encode(wrong_binding), "binding", set()),
        ("lifecycle-unregistered-input", encode(unknown_registry), "registry", set()),
    ]
    require(
        tuple(name for name, _, _, _ in cases) == LIFECYCLE_CONTROL_IDS,
        "lifecycle_control_inventory",
    )
    results: list[JSON] = []
    for name, data, kind, expected_matches in cases:
        suffix = ".tfplan" if kind == "plan" else ".json"
        path = root / (name + suffix)
        require(
            input_role("unsafe-controls/" + path.name, "Q3")
            == ("scanner", "unsafe_control"),
            "lifecycle_control_producer",
        )
        with path.open("xb") as output:
            os.chmod(path, 0o600)
            require(output.write(data) == len(data), "lifecycle_control_write")
            output.flush()
            os.fsync(output.fileno())
        scanner = Scanner(canaries)
        invalid = False
        try:
            if kind == "state":
                scanner.json(path.read_bytes(), state=True)
            elif kind == "plan":
                scanner.plan(path.read_bytes())
            elif kind == "missing":
                verify_snapshot_copy(
                    root / "uncreated-snapshot", sha256(b"original"), 8
                )
            elif kind == "tampered":
                original = encode({"copy": "original"})
                verify_snapshot_copy(path, sha256(original), len(original))
            elif kind == "binding":
                validate_input_binding(strict_json(path.read_bytes()), "LC5")
            else:
                verify_registry(root, strict_json(path.read_bytes()), "LC")
        except Invalid:
            invalid = True
        expected_invalid = kind in ("missing", "tampered", "binding", "registry")
        require(
            invalid is expected_invalid and scanner.matches == expected_matches,
            "lifecycle_control_result_" + name,
        )
        results.append(
            {
                "control": name,
                "format": kind,
                "bytes": len(data),
                "sha256": sha256(data),
                "child_exit": 2 if invalid else 0,
                "expected_invalid": expected_invalid,
                "outer_control": "pass",
                "declared_unsafe": bool(expected_matches),
                "detected": [
                    cast(JSON, channel) for channel in sorted(scanner.matches)
                ],
            }
        )
    return results


def detector_controls(root: Path, canaries: dict[str, str]) -> list[JSON]:
    """Retain and qualify the unchanged H1-H4 corpus before engine admission."""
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

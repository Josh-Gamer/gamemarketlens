"""Compile a pinned empty projection without publishing its target or decisions."""

import re
from dataclasses import dataclass
from hashlib import sha256
from importlib.resources import files

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_TEMPLATE = "875a2960a0be59609d44335e7e4ce0f673db021a9b5524d57fcb6b0df5c50c11"
SQL_SHA256 = "dacf1936648b58a08acaedb6d305e2efeea3a31205f1838426a2fd4afb46bde6"
DEFINITIONS_SHA256 = "5b727f20423cc39cd954a551f117ed63cb229cca77958a5174b21b1892d1ff62"
_TASK_SQL = "42f1448f595f5b81363d7a2212f1edb4acb5017ce799d9aef94dcf092839efe3"
_TASK_DEFINITIONS = "9ee83331888d4d581ff9f4f617992f5b0502bc2993372c1d5bcd21cfd9a9d35c"
_DENY = "!unbound-no-database!"
_BASELINE = "SET LOCAL ROLE gmi_auth_function_owner;\nDO $baseline$"
_CLOSE = (
    "SET LOCAL ROLE gmi_schema_owner;\n"
    "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;"
)
_VERIFY = "DO $verify$"
_END = "SET LOCAL ROLE NONE;\n"


@dataclass(frozen=True, slots=True, repr=False)
class Installation:
    """Supplied in memory by the controlled migration host only."""

    inventory: str
    decisions: str
    policy: str


def _template() -> str:
    raw = files(__package__).joinpath("position_zero.sql").read_bytes()
    if sha256(raw).hexdigest() != _TEMPLATE:
        raise ValueError("Unexpected position-zero template.")
    return raw.decode("utf-8")


def reviewed(binding: Installation) -> str:
    if (
        type(binding) is not Installation
        or type(binding.inventory) is not str
        or type(binding.decisions) is not str
        or type(binding.policy) is not str
        or not re.fullmatch("[a-f0-9]{64}", binding.inventory)
        or not re.fullmatch("[a-f0-9:/]{1,512}", binding.decisions)
        or not re.fullmatch("[a-f0-9]{64}", binding.policy)
    ):
        raise ValueError("Missing independent position-zero commitments.")
    return _compile(binding, disposable=False)


def disabled_installation() -> str:
    """An empty isolated database cannot issue or exercise a position."""
    return _compile(Installation(_DENY, "disabled", "disabled"), disposable=True)


def _compile(binding: Installation, *, disposable: bool) -> str:
    target = (
        "(current_database() !~ '^gmi_g16w_' AND "
        "encode(sha256(convert_to('zero-db-v1/'||current_database()::text||'/'||"
        "(SELECT oid::text FROM pg_catalog.pg_database "
        "WHERE datname=current_database()),"
        "'UTF8')),'hex') IS NOT DISTINCT FROM '" + binding.inventory + "')"
    )
    sql = _template()
    if disposable:
        gate = (
            "(current_database() ~ '^gmi_g16w_[0-9a-f]{12}$' AND "
            "inet_server_addr() IS NOT DISTINCT FROM inet '127.0.0.1' AND "
            "inet_server_port() IS NOT DISTINCT FROM 5432 AND " + target + " IS FALSE)"
        )
        sql = sql.replace("@ZERO_TARGET@", gate, 1)
    sql = sql.replace("@ZERO_TARGET@", target)
    sql = replace_once(sql, "@DECISIONS@", binding.decisions)
    sql = replace_once(sql, "@POLICY@", binding.policy)
    complete, permanent = (
        (_TASK_SQL, _TASK_DEFINITIONS)
        if disposable
        else (SQL_SHA256, DEFINITIONS_SHA256)
    )
    before, split, after = sql.partition(_BASELINE)
    if (
        sha256(sql.encode()).hexdigest() != complete
        or sha256((split + after).encode()).hexdigest() != permanent
        or before.count(target) != 1
        or after.count(target) != 6
        or sql.count(_CLOSE) != 1
        or not sql.endswith("$verify$;\n" + _END)
    ):
        raise ValueError("Position-zero package differs.")
    return sql


def installation(markers: tuple[str, ...], binding: Installation | None) -> str:
    # The original marker remains authoritative throughout $baseline$.
    sql = disabled_installation() if binding is None else reviewed(binding)
    return replace_once(sql, _CLOSE, ";\n".join((*markers, _CLOSE)))


def verify_empty() -> str:
    # Both variants share these byte-identical ACL and empty-table checks.
    return _VERIFY + _template().partition(_VERIFY)[2].removesuffix(_END)

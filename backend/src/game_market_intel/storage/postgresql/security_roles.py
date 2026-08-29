"""Credential-free PostgreSQL capability-role and membership manifest."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

type CapabilityRoleName = Literal[
    "gmi_schema_owner",
    "gmi_authenticated_runtime",
    "gmi_preauth_runtime",
    "gmi_preauth_function_owner",
    "gmi_operator_runtime",
    "gmi_operator_function_owner",
]
type EnvironmentLoginClass = Literal[
    "authenticated",
    "pre_auth",
    "operator",
    "migration",
]


@dataclass(frozen=True, slots=True)
class CapabilityRoleSpecification:
    name: CapabilityRoleName
    login: Literal[False] = False
    superuser: Literal[False] = False
    createdb: Literal[False] = False
    createrole: Literal[False] = False
    replication: Literal[False] = False
    bypassrls: Literal[False] = False


@dataclass(frozen=True, slots=True)
class EnvironmentLoginMembership:
    login_class: EnvironmentLoginClass
    target: CapabilityRoleName
    inherit: bool
    set_role: bool
    admin: Literal[False] = False


CAPABILITY_ROLE_SPECIFICATIONS: Final = (
    CapabilityRoleSpecification("gmi_schema_owner"),
    CapabilityRoleSpecification("gmi_authenticated_runtime"),
    CapabilityRoleSpecification("gmi_preauth_runtime"),
    CapabilityRoleSpecification("gmi_preauth_function_owner"),
    CapabilityRoleSpecification("gmi_operator_runtime"),
    CapabilityRoleSpecification("gmi_operator_function_owner"),
)

ENVIRONMENT_LOGIN_MEMBERSHIPS: Final = (
    EnvironmentLoginMembership(
        "authenticated",
        "gmi_authenticated_runtime",
        inherit=True,
        set_role=False,
    ),
    EnvironmentLoginMembership(
        "pre_auth",
        "gmi_preauth_runtime",
        inherit=True,
        set_role=False,
    ),
    EnvironmentLoginMembership(
        "operator",
        "gmi_operator_runtime",
        inherit=True,
        set_role=False,
    ),
    EnvironmentLoginMembership(
        "migration",
        "gmi_schema_owner",
        inherit=False,
        set_role=True,
    ),
)

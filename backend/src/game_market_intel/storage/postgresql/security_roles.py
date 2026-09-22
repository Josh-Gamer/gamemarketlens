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
    "gmi_auth_runtime",
    "gmi_auth_function_owner",
    "gmi_password_function_owner",
    "gmi_password_receiver_runtime",
]
type EnvironmentLoginClass = Literal[
    "authenticated",
    "pre_auth",
    "auth",
    "operator",
    "migration",
    "password_receiver",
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


@dataclass(frozen=True, slots=True)
class CapabilityRoleMembership:
    granted_role: CapabilityRoleName
    member_role: CapabilityRoleName
    inherit: bool
    set_role: bool
    admin: bool


@dataclass(frozen=True, slots=True)
class DatabasePrivilegeRequirement:
    role: CapabilityRoleName
    create: bool
    grant_option: bool


@dataclass(frozen=True, slots=True)
class FunctionOwnerSchemaPrivilegeRequirement:
    role: CapabilityRoleName
    schema: Literal["gmi"]
    usage: bool
    create: bool
    grant_option: bool


CAPABILITY_ROLE_SPECIFICATIONS: Final = (
    CapabilityRoleSpecification("gmi_schema_owner"),
    CapabilityRoleSpecification("gmi_authenticated_runtime"),
    CapabilityRoleSpecification("gmi_preauth_runtime"),
    CapabilityRoleSpecification("gmi_preauth_function_owner"),
    CapabilityRoleSpecification("gmi_operator_runtime"),
    CapabilityRoleSpecification("gmi_operator_function_owner"),
    CapabilityRoleSpecification("gmi_auth_runtime"),
    CapabilityRoleSpecification("gmi_auth_function_owner"),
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
        "auth",
        "gmi_auth_runtime",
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

CAPABILITY_ROLE_MEMBERSHIPS: Final = (
    CapabilityRoleMembership(
        granted_role="gmi_preauth_function_owner",
        member_role="gmi_schema_owner",
        inherit=False,
        set_role=True,
        admin=False,
    ),
    CapabilityRoleMembership(
        granted_role="gmi_operator_function_owner",
        member_role="gmi_schema_owner",
        inherit=False,
        set_role=True,
        admin=False,
    ),
    CapabilityRoleMembership(
        granted_role="gmi_auth_function_owner",
        member_role="gmi_schema_owner",
        inherit=False,
        set_role=True,
        admin=False,
    ),
)

SCHEMA_OWNER_DATABASE_PRIVILEGE: Final = DatabasePrivilegeRequirement(
    role="gmi_schema_owner",
    create=True,
    grant_option=False,
)

FUNCTION_OWNER_SCHEMA_PRIVILEGES: Final = (
    FunctionOwnerSchemaPrivilegeRequirement(
        role="gmi_preauth_function_owner",
        schema="gmi",
        usage=True,
        create=True,
        grant_option=False,
    ),
    FunctionOwnerSchemaPrivilegeRequirement(
        role="gmi_operator_function_owner",
        schema="gmi",
        usage=True,
        create=True,
        grant_option=False,
    ),
    FunctionOwnerSchemaPrivilegeRequirement(
        role="gmi_auth_function_owner",
        schema="gmi",
        usage=True,
        create=True,
        grant_option=False,
    ),
)

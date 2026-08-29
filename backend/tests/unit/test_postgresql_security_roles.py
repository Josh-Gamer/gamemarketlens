from __future__ import annotations

from dataclasses import FrozenInstanceError, fields

import pytest

from game_market_intel.storage.postgresql.security_roles import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    FUNCTION_OWNER_SCHEMA_PRIVILEGES,
    SCHEMA_OWNER_DATABASE_PRIVILEGE,
)


def test_capability_role_manifest_has_exact_names_and_safe_attributes() -> None:
    assert tuple(
        specification.name for specification in CAPABILITY_ROLE_SPECIFICATIONS
    ) == (
        "gmi_schema_owner",
        "gmi_authenticated_runtime",
        "gmi_preauth_runtime",
        "gmi_preauth_function_owner",
        "gmi_operator_runtime",
        "gmi_operator_function_owner",
        "gmi_auth_runtime",
        "gmi_auth_function_owner",
    )
    for specification in CAPABILITY_ROLE_SPECIFICATIONS:
        assert specification.login is False
        assert specification.superuser is False
        assert specification.createdb is False
        assert specification.createrole is False
        assert specification.replication is False
        assert specification.bypassrls is False
        with pytest.raises(FrozenInstanceError):
            setattr(specification, "login", True)


def test_membership_manifest_has_exact_g16e_semantics() -> None:
    assert tuple(
        (
            membership.login_class,
            membership.target,
            membership.inherit,
            membership.set_role,
            membership.admin,
        )
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
    ) == (
        ("authenticated", "gmi_authenticated_runtime", True, False, False),
        ("pre_auth", "gmi_preauth_runtime", True, False, False),
        ("operator", "gmi_operator_runtime", True, False, False),
        ("auth", "gmi_auth_runtime", True, False, False),
        ("migration", "gmi_schema_owner", False, True, False),
    )


def test_capability_role_memberships_have_exact_owner_transition_semantics() -> None:
    assert tuple(field.name for field in fields(CAPABILITY_ROLE_MEMBERSHIPS[0])) == (
        "granted_role",
        "member_role",
        "inherit",
        "set_role",
        "admin",
    )
    assert tuple(
        (
            membership.granted_role,
            membership.member_role,
            membership.inherit,
            membership.set_role,
            membership.admin,
        )
        for membership in CAPABILITY_ROLE_MEMBERSHIPS
    ) == (
        (
            "gmi_preauth_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
        (
            "gmi_operator_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
        (
            "gmi_auth_function_owner",
            "gmi_schema_owner",
            False,
            True,
            False,
        ),
    )


def test_request_roles_have_no_direct_or_indirect_owner_set_chain() -> None:
    set_edges: dict[str, set[str]] = {}
    for membership in CAPABILITY_ROLE_MEMBERSHIPS:
        if membership.set_role:
            set_edges.setdefault(membership.member_role, set()).add(
                membership.granted_role
            )
    request_roles = {
        membership.target
        for membership in ENVIRONMENT_LOGIN_MEMBERSHIPS
        if membership.login_class != "migration"
    }
    owner_roles = {
        "gmi_schema_owner",
        "gmi_preauth_function_owner",
        "gmi_operator_function_owner",
        "gmi_auth_function_owner",
    }
    for request_role in request_roles:
        frontier: list[str] = [request_role]
        reached: set[str] = set()
        while frontier:
            member = frontier.pop()
            for granted in set_edges.get(member, set()):
                if granted not in reached:
                    reached.add(granted)
                    frontier.append(granted)
        assert reached.isdisjoint(owner_roles)


def test_database_privilege_requirement_is_create_only_without_database_name() -> None:
    assert SCHEMA_OWNER_DATABASE_PRIVILEGE.role == "gmi_schema_owner"
    assert SCHEMA_OWNER_DATABASE_PRIVILEGE.create is True
    assert SCHEMA_OWNER_DATABASE_PRIVILEGE.grant_option is False
    assert tuple(field.name for field in fields(SCHEMA_OWNER_DATABASE_PRIVILEGE)) == (
        "role",
        "create",
        "grant_option",
    )


def test_function_owner_schema_privileges_are_exact() -> None:
    assert tuple(
        field.name for field in fields(FUNCTION_OWNER_SCHEMA_PRIVILEGES[0])
    ) == (
        "role",
        "schema",
        "usage",
        "create",
        "grant_option",
    )
    assert tuple(
        (
            requirement.role,
            requirement.schema,
            requirement.usage,
            requirement.create,
            requirement.grant_option,
        )
        for requirement in FUNCTION_OWNER_SCHEMA_PRIVILEGES
    ) == (
        ("gmi_preauth_function_owner", "gmi", True, True, False),
        ("gmi_operator_function_owner", "gmi", True, True, False),
        ("gmi_auth_function_owner", "gmi", True, True, False),
    )


def test_manifest_has_no_credential_or_environment_login_field() -> None:
    forbidden = {"credential", "database_url", "login_name", "password", "url"}
    values = (
        *CAPABILITY_ROLE_SPECIFICATIONS,
        *ENVIRONMENT_LOGIN_MEMBERSHIPS,
        *CAPABILITY_ROLE_MEMBERSHIPS,
        SCHEMA_OWNER_DATABASE_PRIVILEGE,
        *FUNCTION_OWNER_SCHEMA_PRIVILEGES,
    )
    for value in values:
        assert forbidden.isdisjoint(field.name for field in fields(value))
        rendered = repr(value).lower()
        assert not any(fragment in rendered for fragment in ("password", "://"))
        with pytest.raises(FrozenInstanceError):
            setattr(value, fields(value)[0].name, "mutated")
        assert not hasattr(value, "__dict__")


def test_manifest_module_contains_no_sql_execution_surface() -> None:
    import game_market_intel.storage.postgresql.security_roles as module

    assert not any(
        name in vars(module)
        for name in (
            "Connection",
            "Engine",
            "Session",
            "create_engine",
            "execute",
            "text",
        )
    )

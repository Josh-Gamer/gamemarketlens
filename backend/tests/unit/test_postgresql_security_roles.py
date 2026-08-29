from __future__ import annotations

from dataclasses import FrozenInstanceError, fields

import pytest

from game_market_intel.storage.postgresql.security_roles import (
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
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
        ("migration", "gmi_schema_owner", False, True, False),
    )


def test_manifest_has_no_credential_or_environment_login_field() -> None:
    forbidden = {"credential", "database_url", "login_name", "password", "url"}
    for value in (*CAPABILITY_ROLE_SPECIFICATIONS, *ENVIRONMENT_LOGIN_MEMBERSHIPS):
        assert forbidden.isdisjoint(field.name for field in fields(value))
        rendered = repr(value).lower()
        assert not any(fragment in rendered for fragment in ("password", "://"))

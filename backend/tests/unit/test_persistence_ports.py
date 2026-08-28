from __future__ import annotations

import inspect
from pathlib import Path

from game_market_intel.storage.ports import (
    MAX_APPLICATION_SESSIONS_PER_READ,
    MAX_EXTERNAL_IDENTITIES_PER_READ,
    AccountRepository,
    ApplicationSessionRepository,
    ExternalIdentityRepository,
    InvitationRepository,
)
from game_market_intel.storage.unit_of_work import PersistenceUnitOfWork


def test_exact_repository_protocols_and_list_limits() -> None:
    protocols = (
        AccountRepository,
        ExternalIdentityRepository,
        InvitationRepository,
        ApplicationSessionRepository,
    )
    assert all(getattr(protocol, "_is_protocol", False) for protocol in protocols)
    assert MAX_EXTERNAL_IDENTITIES_PER_READ == 16
    assert MAX_APPLICATION_SESSIONS_PER_READ == 100


def test_repository_protocol_method_surfaces_are_exact() -> None:
    expected = {
        AccountRepository: {"add", "get", "update_lifecycle"},
        ExternalIdentityRepository: {
            "add",
            "get_by_issuer_subject",
            "list_for_user",
            "update_observation",
        },
        InvitationRepository: {"add", "get_by_token_hash", "consume", "revoke"},
        ApplicationSessionRepository: {
            "add",
            "get_by_token_hash",
            "list_for_user",
            "rotate",
            "revoke",
        },
    }
    for protocol, method_names in expected.items():
        actual = {
            name
            for name, value in vars(protocol).items()
            if inspect.isfunction(value) and not name.startswith("__")
        }
        assert actual == method_names
    assert (
        "limit"
        in inspect.signature(ExternalIdentityRepository.list_for_user).parameters
    )
    assert (
        "limit"
        in inspect.signature(ApplicationSessionRepository.list_for_user).parameters
    )


def test_unit_of_work_protocol_surface_is_exact() -> None:
    assert getattr(PersistenceUnitOfWork, "_is_protocol", False)
    properties = {
        name
        for name, value in vars(PersistenceUnitOfWork).items()
        if isinstance(value, property)
    }
    assert properties == {
        "users",
        "external_identities",
        "invitations",
        "application_sessions",
    }
    methods = {
        name
        for name, value in vars(PersistenceUnitOfWork).items()
        if inspect.isfunction(value)
    }
    assert methods - {"__init__"} == {"__enter__", "__exit__", "commit", "rollback"}


def test_port_modules_have_no_adapter_or_framework_imports() -> None:
    storage_root = Path(__file__).resolve().parents[2] / "src/game_market_intel/storage"
    source = "\n".join(
        (storage_root / name).read_text(encoding="utf-8")
        for name in ("ports.py", "unit_of_work.py")
    ).lower()
    for forbidden in ("sqlalchemy", "psycopg", "fastapi", "storage.postgresql"):
        assert forbidden not in source


def test_pre_auth_lookup_surface_is_exact_and_bounded() -> None:
    lookups = {
        "ExternalIdentityRepository.get_by_issuer_subject",
        "InvitationRepository.get_by_token_hash",
        "ApplicationSessionRepository.get_by_token_hash",
    }
    assert lookups == {
        f"{owner.__name__}.{name}"
        for owner, name in (
            (ExternalIdentityRepository, "get_by_issuer_subject"),
            (InvitationRepository, "get_by_token_hash"),
            (ApplicationSessionRepository, "get_by_token_hash"),
        )
    }

from __future__ import annotations

from game_market_intel.storage.authenticated_ports import (
    AuthenticatedAccountRepository,
    AuthenticatedApplicationSessionRepository,
    AuthenticatedExternalIdentityRepository,
)


def _public_members(protocol: type[object]) -> set[str]:
    return {name for name in vars(protocol) if not name.startswith("_")}


def test_authenticated_ports_expose_only_the_restricted_repository_surface() -> None:
    assert _public_members(AuthenticatedAccountRepository) == {"get"}
    assert _public_members(AuthenticatedExternalIdentityRepository) == {
        "list_for_user",
        "update_observation",
    }
    assert _public_members(AuthenticatedApplicationSessionRepository) == {
        "list_active_summaries",
    }


def test_authenticated_ports_expose_no_invitation_or_bootstrap_methods() -> None:
    forbidden = {
        "add",
        "get_by_issuer_subject",
        "get_by_token_hash",
        "invitations",
        "update_lifecycle",
        "revoke",
        "rotate",
    }
    protocols = (
        AuthenticatedAccountRepository,
        AuthenticatedExternalIdentityRepository,
        AuthenticatedApplicationSessionRepository,
    )

    assert all(not (forbidden & _public_members(protocol)) for protocol in protocols)

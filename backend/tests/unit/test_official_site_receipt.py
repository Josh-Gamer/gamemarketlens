"""Issue site checks only from consistent, current, separately scoped evidence."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
)
from tools.diagnostics.official_site_receipt import (
    CheckedPage,
    DeclaredGameSite,
    LicensedSite,
    ReviewedGamePage,
    issue,
)

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_strategy_core import NOW
    from test_verified_official_sites import DECLARED, FINAL, page_use
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_verified_official_sites import DECLARED, FINAL, page_use


def evidence() -> tuple[
    DeclaredGameSite,
    ReviewedGamePage,
    CheckedPage,
    LicensedSite,
    UniformOfficialWebPolicy,
]:
    identity = dict(
        identity_stream="steam_store", provider_source_id="123", synthetic=True
    )
    source = DeclaredGameSite.model_validate(
        identity
        | dict(
            declared_url=DECLARED,
            source_sha256="a" * 64,
            observed_at=NOW - timedelta(minutes=4),
        )
    )
    review = ReviewedGamePage.model_validate(
        identity
        | dict(final_url=FINAL, page_sha256="b" * 64, subject_evidence_sha256="c" * 64)
    )
    page = CheckedPage(
        final_url=FINAL,
        page_sha256="b" * 64,
        certificate_sha256="d" * 64,
        checked_at=NOW - timedelta(minutes=1),
        certificate_not_before=NOW - timedelta(days=1),
        certificate_not_after=NOW + timedelta(hours=6),
        status=200,
        redirects=0,
        chain_and_hostname_verified=True,
        robots_allowed=True,
        synthetic=True,
    )
    grant = LicensedSite(host="www.stardewvalley.net", permission=page_use())
    original = web_policy().official_web
    assert original is not None
    active = UniformOfficialWebPolicy.model_validate(
        original.model_dump() | {"page_permission": page_use()}
    )
    return source, review, page, grant, active


def test_issuance_preserves_observation_time_and_narrower_grant() -> None:
    source, review, page, grant, policy = evidence()
    expiry = NOW + timedelta(minutes=15)
    grant = LicensedSite(
        host=grant.host,
        permission=grant.permission.model_copy(
            update={"expires_at": expiry, "authorization_reference": "site-license"}
        ),
    )
    proof = issue(
        source,
        review,
        page,
        grant,
        policy,
        now=NOW,
        valid_until=NOW + timedelta(days=1),
    )
    assert proof.checked_at == page.checked_at
    assert (
        proof.declared_url == source.declared_url and proof.final_url == page.final_url
    )
    assert (
        proof.valid_until == expiry
        and proof.certificate_not_after == page.certificate_not_after
    )
    assert policy.page_permission is not None
    assert (
        proof.authorization_reference == policy.page_permission.authorization_reference
    )
    assert grant.permission.authorization_reference != proof.authorization_reference
    changed = issue(
        source.model_copy(update={"source_sha256": "e" * 64}),
        review,
        page,
        grant,
        policy,
        now=NOW,
        valid_until=expiry,
    )
    assert changed.subject_evidence_sha256 != proof.subject_evidence_sha256
    assert changed.site_permission_sha256 == proof.site_permission_sha256


@pytest.mark.parametrize(
    "fault",
    (
        "changed_body",
        "wrong_game",
        "changed_path",
        "wrong_host",
        "site_export",
        "policy_model",
        "mixed_environment",
        "future_declaration",
        "expired_certificate",
        "expired_grant",
        "ended_window",
    ),
)
def test_issuance_refuses_unproven_use(fault: str) -> None:
    source, review, page, grant, policy = evidence()
    until = NOW + timedelta(hours=3)
    if fault == "changed_body":
        page = page.model_copy(update={"page_sha256": "e" * 64})
    if fault == "wrong_game":
        review = review.model_copy(update={"provider_source_id": "456"})
    if fault == "changed_path":
        page = page.model_copy(update={"final_url": FINAL + "news"})
    if fault == "wrong_host":
        grant = grant.model_copy(update={"host": "publisher.example.org"})
    if fault == "site_export":
        grant = grant.model_copy(
            update={"permission": grant.permission.model_copy(update={"export": False})}
        )
    if fault == "policy_model":
        policy = policy.model_copy(
            update={
                "page_permission": page_use().model_copy(update={"model_text": False})
            }
        )
    if fault == "mixed_environment":
        review = review.model_copy(update={"synthetic": False})
    if fault == "future_declaration":
        source = source.model_copy(update={"observed_at": NOW + timedelta(seconds=5)})
    if fault == "expired_certificate":
        page = page.model_copy(update={"certificate_not_after": NOW})
    if fault == "expired_grant":
        grant = grant.model_copy(
            update={
                "permission": grant.permission.model_copy(update={"expires_at": NOW})
            }
        )
    if fault == "ended_window":
        until = NOW
    with pytest.raises(ValueError):
        issue(source, review, page, grant, policy, now=NOW, valid_until=until)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("robots_allowed", False),
        ("chain_and_hostname_verified", False),
        ("status", 404),
        ("redirects", 1),
        ("certificate_not_before", NOW + timedelta(hours=1)),
    ),
)
def test_transport_needs_a_direct_verified_response(field: str, value: object) -> None:
    page = evidence()[2]
    with pytest.raises(ValueError):
        CheckedPage.model_validate(page.model_dump() | {field: value})

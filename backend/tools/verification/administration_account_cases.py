"""Synthetic account-directory isolation using the restricted management login."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text

from game_market_intel.administration_accounts import AdministrationAccountPage
from tools.verification import administration_identity_cases as identity
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data

READ = text("SELECT gmi.read_administration_accounts(:owner,:search,:after)")


def verify(resources, elevated, ordinary):
    admin, runtime, *_ = resources
    proof = elevated[0]
    now = datetime.now(UTC)
    ids = []
    for index in range(23):
        owner, _ = pg._seed_sign_in_identity(
            admin,
            seed=7100 + index,
            now=now,
            normalized_email=f"selector-{index:02}@example.invalid",
        )
        ids.append(owner)
    hidden, identity_id = pg._seed_sign_in_identity(
        admin,
        seed=7200,
        now=now,
        normalized_email="unverified-selector@example.invalid",
    )
    for seed, status in ((7201, "disabled"), (7202, "deleted")):
        pg._seed_sign_in_identity(
            admin,
            seed=seed,
            now=now,
            status=status,
            normalized_email=f"hidden-selector-{seed}@example.invalid",
        )
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.external_identities SET email_verified=false "
                "WHERE external_identity_id=:identity"
            ),
            {"identity": identity_id},
        )
    before = snapshot_data(admin)

    def read(search="", after=None):
        data = identity.invoke(
            runtime.operator_engine,
            proof,
            READ,
            dict(owner=proof.owner, search=search, after=after),
        )
        return AdministrationAccountPage.model_validate(data, strict=False)

    first = read("selector-")
    assert len(first.items) == 20 and first.next_user_id is not None
    second = read("selector-", first.next_user_id)
    assert len(second.items) == 3 and second.next_user_id is None
    assert {item.user_id for item in (*first.items, *second.items)} == set(ids)
    assert all(item.verified_email is not None for item in first.items)
    assert all(not item.exempt for item in first.items)
    assert read("SELECTOR-00").items[0].verified_email == "selector-00@example.invalid"
    assert read(str(ids[0])).items[0].user_id == ids[0]
    assert read("%").items == () and read("_").items == ()
    assert read("unverified-selector").items == ()
    hidden_page = read(str(hidden))
    assert len(hidden_page.items) == 1 and hidden_page.items[0].verified_email is None
    assert read("hidden-selector").items == ()
    assert read("not-present@example.invalid").items == ()
    assert first.policy_active
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text("UPDATE gmi.daily_product_control SET active_version=NULL"))
        c.execute(text("SET LOCAL ROLE gmi_administration_runtime"))
        result = identity.invoke(
            c, proof, READ, dict(owner=proof.owner, search="", after=None)
        )
        assert result["policy_active"] is False
        tx.rollback()
    # Browsing is passive; sensitive changes still require fresh assurance.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(
            text(
                "UPDATE gmi.administration_assurances SET authenticated_at="
                "clock_timestamp()-interval '6 minutes' WHERE session_id=:id"
            ),
            dict(id=proof.session),
        )
        c.execute(text("SET LOCAL ROLE gmi_administration_runtime"))
        result = identity.invoke(
            c, proof, READ, dict(owner=proof.owner, search="", after=None)
        )
        assert result["items"]
        tx.rollback()
    denials = 0
    for search, after in (
        ("x" * 321, None),
        (" x", None),
        ("x\ny", None),
        ("", UUID(int=0)),
    ):
        identity.refused(
            runtime.operator_engine,
            proof,
            READ,
            dict(owner=proof.owner, search=search, after=after),
        )
        denials += 1
    identity.refused(
        runtime.operator_engine,
        ordinary,
        READ,
        dict(owner=ordinary.owner, search="", after=None),
    )
    denials += 1
    for capabilities in (["observe"], []):
        with admin.connect() as c:
            tx = c.begin()
            c.execute(
                text(
                    "UPDATE gmi.administration_grants SET capabilities=:caps "
                    "WHERE user_id=:owner"
                ),
                dict(caps=capabilities, owner=proof.owner),
            )
            c.execute(text("SET LOCAL ROLE gmi_administration_runtime"))
            identity.refused(
                c, proof, READ, dict(owner=proof.owner, search="", after=None)
            )
            tx.rollback()
            denials += 1
    assert snapshot_data(admin) == before
    return dict(
        account_directory_keyset_pages=[20, 3],
        account_directory_literal_verified_search=True,
        account_directory_active_minimal_projection=True,
        account_directory_no_data_changes=True,
        account_directory_guard_refusals=denials,
    )

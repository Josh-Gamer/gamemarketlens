"""Pin scoped revision boundaries and independent task-PG regressions."""

import re
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from types import ModuleType
from unittest.mock import MagicMock, Mock, call, patch
from uuid import UUID, uuid4

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy.engine import URL, Connection, Engine

from game_market_intel.api.bff_study_host import LOOKUP_PROFILE, PROFILE
from game_market_intel.storage.postgresql import choice_panel_upgrade as choice
from game_market_intel.storage.postgresql import evaluation_catalog as catalog
from game_market_intel.storage.postgresql import (
    evaluation_choice_isolation,
    intake_upgrade,
)
from game_market_intel.storage.postgresql import panel_blocks_upgrade as blocks
from game_market_intel.storage.postgresql import panel_execution_upgrade as execution
from game_market_intel.storage.postgresql import panel_inline_upgrade as inline
from game_market_intel.storage.postgresql import panel_recovery_upgrade as recovery
from game_market_intel.storage.postgresql import panel_renewal_upgrade as renewal
from game_market_intel.storage.postgresql import (
    replacement_panel_upgrade as replacement,
)
from game_market_intel.storage.postgresql.evaluation_upgrade import install
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD
from game_market_intel.storage.postgresql.lookup_upgrade import (
    install as install_lookup,
)
from game_market_intel.storage.postgresql.observation_validity_upgrade import (
    install as install_validity,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.source_checkpoint_upgrade import (
    install as install_checkpoints,
)
from game_market_intel.storage.postgresql.standing_extension_upgrade import (
    install as install_extension,
)
from game_market_intel.storage.postgresql.standing_followon_upgrade import (
    install as install_followon,
)
from tools.verification import evaluation_postgresql as acceptance
from tools.verification import postgresql_foundation as pg


def test_controlled_comparison_revision_and_regression() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cp0157")
    assert revision is not None
    assert revision.revision == acceptance.candidate.REVISION
    assert revision.down_revision == acceptance.prior.REVISION == "r6ce0156"
    assert revision.module.install is install
    assert revision.module.verify_upgrade is catalog.verify_upgrade
    assert catalog.CONTRACT == "gml-security-v126-controlled-pairs"
    assert PROFILE == "gml-security-v127-source-checkpoints"
    assert PROFILE not in {catalog.CONTRACT, acceptance.prior.CONTRACT}
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_checkpoint_revision_and_regression() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sp0158")
    assert revision is not None
    assert revision.revision == acceptance.recovery.REVISION
    assert revision.down_revision == catalog.REVISION == "r6cp0157"
    assert revision.module.install is install_checkpoints
    assert revision.module.verify_upgrade is acceptance.recovery.verify_upgrade
    assert PROFILE == acceptance.recovery.CONTRACT
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_reviewed_lookup_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6al0159")
    assert revision is not None
    assert revision.revision == acceptance.lookup.REVISION
    assert revision.down_revision == acceptance.recovery.REVISION
    assert revision.module.install is install_lookup
    assert revision.module.verify_upgrade is acceptance.lookup.verify_upgrade
    assert LOOKUP_PROFILE == acceptance.lookup.CONTRACT
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_provider_disposition_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pd0164")
    assert revision is not None
    assert revision.revision == acceptance.disposition.REVISION
    assert revision.down_revision == acceptance.standing.REVISION == "r6pi0163"
    assert revision.module.verify_upgrade is acceptance.disposition.verify_upgrade
    assert acceptance.disposition.CONTRACT == "gml-security-v133-provider-disposition"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_recheck_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6rc0172")
    assert revision is not None
    assert revision.revision == acceptance.recheck.REVISION
    assert revision.down_revision == acceptance.draft.REVISION == "r6dr0171"
    assert revision.module.verify_upgrade is acceptance.recheck.verify_upgrade
    assert acceptance.recheck.CONTRACT == "gml-security-v141-draft-recheck"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_review_transfer_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6rt0176")
    assert revision is not None
    latest = acceptance.review_transfer
    assert revision.revision == latest.REVISION
    assert (
        revision.down_revision == acceptance.inventory_transfer.REVISION == "r6it0175"
    )
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v145-review-transfer"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_key_order_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ko0177")
    assert revision is not None
    latest = acceptance.key_order
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.review_transfer.REVISION == "r6rt0176"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v146-key-order"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_sealed_pair_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sp0180")
    assert revision is not None
    latest = acceptance.sealed_pair
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.client_delivery.REVISION == "r6cd0179"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v149-sealed-pair"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_lookup_retry_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6lr0181")
    assert revision is not None
    latest = acceptance.lookup_retry
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.sealed_pair.REVISION == "r6sp0180"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v150-lookup-retry"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_source_lease_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sl0182")
    assert revision is not None
    latest = acceptance.source_lease
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.lookup_retry.REVISION == "r6lr0181"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v151-source-lease"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_observer_retry_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6or0183")
    assert revision is not None
    latest = acceptance.observer_retry
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.source_lease.REVISION == "r6sl0182"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v152-observer-retry"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_comparison_resume_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cr0184")
    assert revision is not None
    latest = acceptance.comparison_resume
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.observer_retry.REVISION == "r6or0183"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v153-comparison-resume"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_citation_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cy0185")
    assert revision is not None
    latest = acceptance.citation_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.comparison_resume.REVISION == "r6cr0184"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v154-citation-recovery"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_dispatch_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6dr0186")
    assert revision is not None
    latest = acceptance.dispatch_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.citation_recovery.REVISION == "r6cy0185"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v155-dispatch-recovery"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_registered_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6rg0187")
    assert revision is not None
    latest = acceptance.registered_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.dispatch_recovery.REVISION == "r6dr0186"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v156-registered-recovery"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_seal_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sr0190")
    assert revision is not None
    latest = acceptance.seal_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.operator_recovery.REVISION == "r6or0189"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v159-seal-recovery"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_third_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6th0191")
    assert revision is not None
    latest = acceptance.third_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.seal_recovery.REVISION == "r6sr0190"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v160-third-recovery"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_frozen_segments_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6fs0192")
    assert revision is not None
    latest = acceptance.frozen_segments
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.third_recovery.REVISION == "r6th0191"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v161-frozen-segments"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_citation_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ct0196")
    assert revision is not None
    latest = acceptance.citation_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.ordered_panel.REVISION == "r6op0195"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v165-citation-panel"
    with pytest.raises(RuntimeError):
        revision.module.downgrade()


def test_replacement_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6rp0197")
    assert revision is not None
    latest = acceptance.replacement_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.citation_panel.REVISION == "r6ct0196"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v166-replacement-panel"
    with pytest.raises(RuntimeError):
        revision.module.downgrade()


def test_choice_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pc0198")
    assert revision is not None
    latest = acceptance.choice_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.replacement_panel.REVISION == "r6rp0197"
    assert revision.module.install is choice.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v167-choice-panel"
    assert choice.Preview is replacement.Preview
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_panel_execution_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pe0199")
    assert revision is not None
    latest = acceptance.panel_execution
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.choice_panel.REVISION == "r6pc0198"
    assert revision.module.install is execution.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v168-panel-execution"
    assert execution.Preview is choice.Preview
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_panel_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pr0200")
    assert revision is not None
    latest = acceptance.panel_recovery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.panel_execution.REVISION == "r6pe0199"
    assert revision.module.install is recovery.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v169-panel-recovery"
    assert recovery.Preview is execution.Preview
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_panel_inline_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pi0201")
    assert revision is not None
    latest = acceptance.panel_inline
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.panel_recovery.REVISION == "r6pr0200"
    assert revision.module.install is inline.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v170-panel-inline"
    assert inline.Preview is recovery.Preview
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_panel_blocks_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pb0202")
    assert revision is not None
    latest = acceptance.panel_blocks
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.panel_inline.REVISION == "r6pi0201"
    assert revision.module.install is blocks.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v171-panel-blocks"
    assert blocks.Preview is inline.Preview
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_panel_renewal_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6pn0203")
    assert revision is not None
    latest = acceptance.panel_renewal
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.panel_blocks.REVISION == "r6pb0202"
    assert revision.module.install is renewal.install
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v172-panel-renewal"
    assert issubclass(renewal.Preview, blocks.Preview)
    # Supply the old object through Alembic's untyped handoff.
    with patch.object(revision.module, "op") as operations:
        connection = operations.get_bind.return_value
        operations.get_context.return_value.config.attributes = {
            "gmi_panel_renewal_seal": "a" * 64,
            "gmi_panel_renewal_decision": "b" * 64,
            "gmi_panel_renewal_preview": _preview(),
        }
        with pytest.raises(ValueError):
            revision.module.upgrade()
        connection.exec_driver_sql.assert_not_called()
        connection.execute.assert_not_called()
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def _preview() -> replacement.Preview:
    return replacement.Preview(
        uuid4(),
        uuid4(),
        "c" * 64,
        "d" * 40,
        uuid4(),
        "e" * 64,
        "f" * 64,
        "1" * 64,
        datetime.now(UTC) + timedelta(hours=1),
    )


def _renewal_preview() -> renewal.Preview:
    return renewal.Preview(**asdict(_preview()), fingerprint="2" * 64, reader="3" * 64)


def test_renewal_custody_pins_before_sql() -> None:
    connection = Mock(spec=Connection)
    seal, decision = "a" * 64, "b" * 64
    permit = _renewal_preview()
    permit.validate(seal, decision)
    for invalid in (
        replace(permit, fingerprint="0" * 64),
        replace(permit, reader="x" * 64),
        replace(permit, fingerprint=permit.reader),
        replace(permit, reader=permit.ledger),
        replace(permit, fingerprint=seal),
        replace(permit, reader=decision),
        replace(permit, projection=permit.history),
        replace(permit, cutoff=datetime.now(UTC) - timedelta(seconds=1)),
    ):
        with pytest.raises(ValueError):
            renewal.install(connection, seal=seal, decision=decision, preview=invalid)
    connection.exec_driver_sql.assert_not_called()
    connection.execute.assert_not_called()


@pytest.mark.parametrize(
    "target,prefix,earlier",
    [
        ("r6ct0196", "citation", ("panel", "combined", "ordered")),
        ("r6rp0197", "replacement", ("panel", "combined", "ordered", "citation")),
        (
            "r6pc0198",
            "choice",
            ("panel", "combined", "ordered", "citation", "replacement"),
        ),
        (
            "r6pe0199",
            "execution",
            ("panel", "combined", "ordered", "citation", "replacement", "choice"),
        ),
        (
            "r6pr0200",
            "panel_recovery",
            (
                "panel",
                "combined",
                "ordered",
                "citation",
                "replacement",
                "choice",
                "execution",
            ),
        ),
        (
            "r6pi0201",
            "panel_inline",
            (
                "panel",
                "combined",
                "ordered",
                "citation",
                "replacement",
                "choice",
                "execution",
                "panel_recovery",
            ),
        ),
        (
            "r6pb0202",
            "panel_blocks",
            (
                "panel",
                "combined",
                "ordered",
                "citation",
                "replacement",
                "choice",
                "execution",
                "panel_recovery",
                "panel_inline",
            ),
        ),
        (
            "r6pn0203",
            "panel_renewal",
            (
                "panel",
                "combined",
                "ordered",
                "citation",
                "replacement",
                "choice",
                "execution",
                "panel_recovery",
                "panel_inline",
                "panel_blocks",
            ),
        ),
    ],
)
def test_citation_revision_rejects_old_authority_and_consumes_only_its_pins(
    target: str, prefix: str, earlier: tuple[str, ...]
) -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision(target)
    assert revision is not None
    module = revision.module
    pins: dict[str, object] = {"seal": "a" * 64, "decision": "b" * 64}
    with_preview = prefix in (
        "replacement",
        "choice",
        "execution",
        "panel_recovery",
        "panel_inline",
        "panel_blocks",
        "panel_renewal",
    )
    if with_preview:
        pins["preview"] = (
            _renewal_preview() if prefix == "panel_renewal" else _preview()
        )
    attributes = {f"gmi_{prefix}_{k}": v for k, v in pins.items()}
    with (
        patch.object(module, "op") as operations,
        patch.object(module, "install") as install_panel,
        patch.object(module, "verify_upgrade") as check,
    ):
        operations.get_context.return_value.config.attributes = attributes
        if with_preview:
            for key, value in attributes.copy().items():
                del attributes[key]
                partial = attributes.copy()
                with pytest.raises(RuntimeError, match="Incomplete"):
                    module.upgrade()
                assert attributes == partial
                attributes[key] = value
        for previous in earlier:
            fields = ["seal", "decision"]
            if previous in (
                "replacement",
                "choice",
                "execution",
                "panel_recovery",
                "panel_inline",
                "panel_blocks",
            ):
                fields.append("preview")
            for field in fields:
                key = f"gmi_{previous}_{field}"
                attributes[key] = "f" * 64
                before = attributes.copy()
                with pytest.raises(RuntimeError, match="earlier panel"):
                    module.upgrade()
                assert attributes == before
                del attributes[key]
        install_panel.assert_not_called()
        check.assert_not_called()
        module.upgrade()
        connection = operations.get_bind.return_value
        install_panel.assert_called_once_with(connection, **pins)
        check.assert_called_once_with(connection)
        assert not attributes


_PREVIEW_PAIRS = (
    (replacement, acceptance.citation_panel),
    (choice, acceptance.replacement_panel),
    (execution, acceptance.choice_panel),
)


@pytest.mark.parametrize("upgrade", [replacement, choice, execution])
def test_replacement_preview_checks_bindings_and_time_before_sql(
    upgrade: ModuleType,
) -> None:
    c = Mock(spec=Connection)
    permit = _preview()
    seal, decision = "a" * 64, "b" * 64
    for invalid in (
        None,
        replace(permit, owner=UUID(int=0)),
        replace(permit, study=permit.owner),
        replace(permit, task=permit.study),
        replace(permit, release="a" * 64),
        replace(permit, release="0" * 40),
        replace(permit, ledger="0" * 64),
        replace(permit, history=permit.ledger),
        replace(permit, projection=permit.history),
        replace(permit, seal=seal),
        replace(permit, seal=decision),
        replace(permit, cutoff=permit.cutoff.replace(tzinfo=None)),
        replace(permit, cutoff=datetime.now(UTC) - timedelta(seconds=1)),
        replace(permit, cutoff=datetime.now(UTC) + timedelta(hours=4)),
    ):
        with pytest.raises(ValueError):
            upgrade.install(c, seal=seal, decision=decision, preview=invalid)
    with pytest.raises(ValueError):
        upgrade.install(c, preview=permit)
    c.exec_driver_sql.assert_not_called()
    c.execute.assert_not_called()


@pytest.mark.parametrize(
    "rowcount,admitted", [(1, True), (1, False), (1, None), (0, True), (2, True)]
)
@pytest.mark.parametrize("upgrade,prior", _PREVIEW_PAIRS)
def test_replacement_requires_one_verified_preview(
    upgrade: ModuleType, prior: ModuleType, rowcount: int, admitted: bool | None
) -> None:
    c = Mock(spec=Connection)
    permit = _preview()
    seal, decision = "a" * 64, "b" * 64
    c.execute.return_value.rowcount = rowcount
    c.execute.return_value.scalar_one.return_value = admitted
    with (
        patch.object(prior, "admit_catalog"),
        patch.object(upgrade, "_definitions", return_value=()),
        patch.object(upgrade, "_closed") as closed,
    ):
        if rowcount == 1 and admitted is True:
            upgrade.install(c, seal=seal, decision=decision, preview=permit)
        else:
            with pytest.raises(ValueError, match="preview"):
                upgrade.install(c, seal=seal, decision=decision, preview=permit)
    closed.assert_called_once_with(c, seal, decision)
    pins = {**asdict(permit), "old_seal": seal, "decision": decision}
    assert c.execute.call_count == (2 if rowcount == 1 else 1)
    for query in c.execute.call_args_list:
        assert query.args[1] == pins
        assert permit.seal not in str(query.args[0])
    c.commit.assert_not_called()


@pytest.mark.parametrize("upgrade,prior", _PREVIEW_PAIRS)
def test_fresh_replacement_cannot_grant_preview_or_adopt_history(
    upgrade: ModuleType, prior: ModuleType
) -> None:
    c = Mock(spec=Connection)
    with (
        patch.object(prior, "admit_catalog"),
        patch.object(upgrade, "_definitions", return_value=()),
        patch.object(intake_upgrade, "require_idle"),
    ):
        history = c.exec_driver_sql.return_value.scalar_one
        for unknown_or_present in (None, True):
            history.return_value = unknown_or_present
            with pytest.raises(ValueError, match="Existing panel"):
                upgrade.install(c)
        history.return_value = False
        upgrade.install(c)
    c.execute.assert_not_called()
    c.commit.assert_not_called()


@pytest.mark.parametrize("upgrade", [replacement, choice, execution])
def test_replacement_history_rejects_incomplete_or_uncertain_proof(
    upgrade: ModuleType,
) -> None:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    seal, decision = "a" * 64, "b" * 64
    for invalid in ("", seal, "0" * 64, "x" * 64):
        with pytest.raises(ValueError):
            upgrade._closed(c, seal, invalid)
    c.in_transaction.return_value = False
    with pytest.raises(ValueError):
        upgrade._closed(c, seal, decision)
    c.exec_driver_sql.assert_not_called()
    c.execute.assert_not_called()

    c.in_transaction.return_value = True
    answer = c.exec_driver_sql.return_value.one
    if upgrade is execution:
        proof = c.execute.return_value.scalar_one
        for absent in (None, False):
            proof.return_value = absent
            with pytest.raises(ValueError, match="Missing current execution"):
                upgrade._closed(c, seal, decision)
            answer.assert_not_called()
        proof.return_value = True
    clear = (False,) * (6 if upgrade is execution else 7)
    for row in (clear[:-1], (*clear, False)):
        answer.return_value = row
        with pytest.raises(ValueError):
            upgrade._closed(c, seal, decision)
    for i in range(len(clear)):
        for risk in (True, None):
            answer.return_value = (*clear[:i], risk, *clear[i + 1 :])
            with pytest.raises(ValueError):
                upgrade._closed(c, seal, decision)
    answer.return_value = clear
    upgrade._closed(c, seal, decision)
    assert c.execute.call_args.args[1] == {"seal": seal, "decision": decision}
    query = c.exec_driver_sql.call_args.args[0]
    assert seal not in query and decision not in query


def test_execution_stops_before_preview_on_failed_isolation() -> None:
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    seal, decision = "a" * 64, "b" * 64
    with (
        patch.object(acceptance.choice_panel, "admit_catalog"),
        patch.object(
            evaluation_choice_isolation, "isolate", side_effect=TimeoutError
        ) as isolate,
        patch.object(execution, "_definitions") as definitions,
        pytest.raises(TimeoutError),
    ):
        execution.install(c, seal=seal, decision=decision, preview=_preview())
    isolate.assert_called_once_with(c, seal, decision)
    definitions.assert_not_called()
    c.execute.assert_not_called()
    c.commit.assert_not_called()


def test_ordered_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6op0195")
    assert revision is not None
    latest = acceptance.ordered_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.combined_panel.REVISION == "r6cp0194"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v164-ordered-panel"
    with pytest.raises(RuntimeError):
        revision.module.downgrade()


def test_combined_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cp0194")
    assert revision is not None
    latest = acceptance.combined_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.independent_panel.REVISION == "r6ip0193"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v163-combined-panel"
    with pytest.raises(RuntimeError, match="Keep"):
        revision.module.downgrade()


def test_independent_panel_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ip0193")
    assert revision is not None
    latest = acceptance.independent_panel
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.frozen_segments.REVISION == "r6fs0192"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v162-independent-panel"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_operator_recovery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6or0189")
    assert revision is not None
    latest = acceptance.operator_recovery
    assert revision.revision == latest.REVISION
    assert (
        revision.down_revision == acceptance.standing_extension.REVISION == "r6sx0188"
    )
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v158-operator-recovery"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_time_only_standing_extension_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sx0188")
    assert revision is not None
    prior, latest = acceptance.registered_recovery, acceptance.standing_extension
    assert revision.revision == latest.REVISION
    assert revision.down_revision == prior.REVISION == "r6rg0187"
    assert revision.module.install is install_extension
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v157-standing-extension"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_standing_followon_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sf0205")
    assert revision is not None
    latest = acceptance.standing_followon
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.panel_retirement.REVISION == "r6pa0204"
    assert revision.module.install is install_followon
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v174-standing-followon"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_observation_validity_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ov0207")
    assert revision is not None
    latest = acceptance.observation_validity
    assert revision.revision == latest.REVISION
    assert (
        revision.down_revision == acceptance.review_preparation.REVISION == "r6rp0206"
    )
    assert revision.module.install is install_validity
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v176-observation-validity"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


@pytest.mark.parametrize(
    "version,other_key",
    [
        ("r6pa0204", "gmi_standing_followon"),
        ("r6sf0205", "gmi_panel_retirement"),
        ("r6sf0205", "gmi_review_preparation"),
        ("r6rp0206", "gmi_standing_followon"),
        ("r6rp0206", "gmi_observation_validity"),
        ("r6ov0207", "gmi_review_preparation"),
        ("r6ov0207", "gmi_standing_final"),
        ("r6fz0208", "gmi_observation_validity"),
        ("r6fz0208", "gmi_standing_continuation"),
        ("r6nz0209", "gmi_standing_final"),
        ("r6nz0209", "gmi_standing_successor"),
        ("r6sz0210", "gmi_standing_continuation"),
        ("r6sz0210", "gmi_standing_resume"),
        ("r6sr0211", "gmi_standing_successor"),
        ("r6sr0211", "gmi_standing_reentry"),
        ("r6re0212", "gmi_standing_resume"),
        ("r6re0212", "gmi_standing_return"),
        ("r6rt0213", "gmi_standing_reentry"),
        ("r6rt0213", "gmi_position_zero"),
        ("r6pz0214", "gmi_standing_return"),
        ("r6pz0214", "gmi_standing_tenth"),
        ("r6tn0215", "gmi_position_zero"),
        ("r6tn0215", "gmi_standing_eleventh"),
        ("r6el0216", "gmi_standing_tenth"),
        ("r6el0216", "gmi_standing_twelfth"),
        ("r6tw0217", "gmi_standing_eleventh"),
        ("r6tw0217", "gmi_standing_successions"),
        ("r6su0218", "gmi_standing_twelfth"),
        ("r6su0218", "gmi_standing_expired"),
        ("r6ex0219", "gmi_standing_successions"),
        ("r6ex0219", "gmi_standing_replacement"),
        ("r6rp0220", "gmi_standing_expired"),
    ],
)
def test_standing_and_retirement_grants_cannot_substitute(
    version: str, other_key: str
) -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision(version)
    assert revision is not None
    module = revision.module
    with (
        patch.object(module, "op") as operations,
        patch.object(module, "install") as install_step,
        patch.object(module, "verify_upgrade") as verify,
    ):
        connection = operations.get_bind.return_value
        connection.exec_driver_sql.return_value.one.return_value = ("public", 9, 9)
        binding = object()
        attrs = {"connection": connection, other_key: binding}
        operations.get_context.return_value.config.attributes = attrs
        with pytest.raises(RuntimeError, match="Unexpected secondary authority"):
            module.upgrade()
        assert attrs == {"connection": connection, other_key: binding}
        install_step.assert_not_called()
        verify.assert_not_called()
        connection.execute.assert_not_called()


@pytest.mark.parametrize(
    "before,after",
    [
        (acceptance.registered_recovery, acceptance.standing_extension),
        (acceptance.standing_extension, acceptance.operator_recovery),
        (acceptance.operator_recovery, acceptance.seal_recovery),
        (acceptance.seal_recovery, acceptance.third_recovery),
        (acceptance.third_recovery, acceptance.frozen_segments),
        (acceptance.frozen_segments, acceptance.independent_panel),
        (acceptance.independent_panel, acceptance.combined_panel),
        (acceptance.combined_panel, acceptance.ordered_panel),
        (acceptance.ordered_panel, acceptance.citation_panel),
        (acceptance.citation_panel, acceptance.replacement_panel),
        (acceptance.replacement_panel, acceptance.choice_panel),
        (acceptance.choice_panel, acceptance.panel_execution),
        (acceptance.panel_execution, acceptance.panel_recovery),
        (acceptance.panel_recovery, acceptance.panel_inline),
        (acceptance.panel_inline, acceptance.panel_blocks),
        (acceptance.panel_blocks, acceptance.panel_renewal),
        (acceptance.panel_renewal, acceptance.panel_retirement),
        (acceptance.panel_retirement, acceptance.standing_followon),
        (acceptance.standing_followon, acceptance.review_preparation),
        (acceptance.review_preparation, acceptance.observation_validity),
        (acceptance.observation_validity, acceptance.standing_final),
        (acceptance.standing_final, acceptance.standing_continuation),
        (acceptance.standing_continuation, acceptance.standing_successor),
        (acceptance.standing_successor, acceptance.standing_resume),
        (acceptance.standing_resume, acceptance.standing_reentry),
        (acceptance.standing_reentry, acceptance.standing_return),
        (acceptance.standing_return, acceptance.position_zero),
        (acceptance.position_zero, acceptance.standing_tenth),
        (acceptance.standing_tenth, acceptance.standing_eleventh),
        (acceptance.standing_eleventh, acceptance.standing_twelfth),
        (acceptance.standing_twelfth, acceptance.standing_successions),
        (acceptance.standing_successions, acceptance.standing_expired),
        (acceptance.standing_expired, acceptance.standing_replacement),
    ],
)
def test_rehearsal_rolls_back_before_readback(
    before: ModuleType, after: ModuleType
) -> None:
    database, login = "gmi_g16w_0123456789ab", "gmi_g16k_migration_0123456789ab"
    migration = Mock(spec=Engine)
    migration.url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", database=database, username=login
    )
    writer, reader = MagicMock(spec=Connection), MagicMock(spec=Connection)
    writer.exec_driver_sql.return_value.one.return_value = (database, login, login)
    reader.__enter__.return_value = reader
    migration.connect.side_effect = [writer, reader]
    with pytest.raises(ValueError, match="Unexpected revision pair"):
        acceptance._exercise(migration, acceptance.dispatch_recovery, after)
    migration.connect.assert_not_called()
    steps = Mock()
    writer.begin.return_value.rollback = steps.rollback
    with (
        patch.object(acceptance, "_check", steps.check),
        patch("alembic.command.upgrade", steps.upgrade),
    ):
        if after is acceptance.standing_extension:
            acceptance.verify_standing_extension(migration)
        elif after is acceptance.operator_recovery:
            acceptance.verify_operator_recovery(migration)
        elif after is acceptance.seal_recovery:
            acceptance.verify_seal_recovery(migration)
        elif after is acceptance.third_recovery:
            acceptance.verify_third_recovery(migration)
        elif after is acceptance.frozen_segments:
            acceptance.verify_frozen_segments(migration)
        elif after is acceptance.independent_panel:
            acceptance.verify_independent_panel(migration)
        elif after is acceptance.combined_panel:
            acceptance.verify_combined_panel(migration)
        elif after is acceptance.ordered_panel:
            acceptance.verify_ordered_panel(migration)
        elif after is acceptance.citation_panel:
            acceptance.verify_citation_panel(migration)
        elif after is acceptance.replacement_panel:
            acceptance.verify_replacement_panel(migration)
        elif after is acceptance.choice_panel:
            acceptance.verify_choice_panel(migration)
        elif after is acceptance.panel_execution:
            acceptance.verify_panel_execution(migration)
        elif after is acceptance.panel_recovery:
            acceptance.verify_panel_recovery(migration)
        elif after is acceptance.panel_inline:
            acceptance.verify_panel_inline(migration)
        elif after is acceptance.panel_blocks:
            acceptance.verify_panel_blocks(migration)
        elif after is acceptance.panel_renewal:
            acceptance.verify_panel_renewal(migration)
        elif after is acceptance.panel_retirement:
            acceptance.verify_panel_retirement(migration)
        elif after is acceptance.standing_followon:
            acceptance.verify_standing_followon(migration)
        elif after is acceptance.review_preparation:
            acceptance.verify_review_preparation(migration)
        elif after is acceptance.observation_validity:
            acceptance.verify_observation_validity(migration)
        elif after is acceptance.standing_final:
            acceptance.verify_standing_final(migration)
        elif after is acceptance.standing_continuation:
            acceptance.verify_standing_continuation(migration)
        elif after is acceptance.standing_successor:
            acceptance.verify_standing_successor(migration)
        elif after is acceptance.standing_resume:
            acceptance.verify_standing_resume(migration)
        elif after is acceptance.standing_reentry:
            acceptance.verify_standing_reentry(migration)
        elif after is acceptance.standing_return:
            acceptance.verify_standing_return(migration)
        elif after is acceptance.position_zero:
            acceptance.verify_position_zero(migration)
        elif after is acceptance.standing_tenth:
            acceptance.verify_standing_tenth(migration)
        elif after is acceptance.standing_eleventh:
            acceptance.verify_standing_eleventh(migration)
        elif after is acceptance.standing_twelfth:
            acceptance.verify_standing_twelfth(migration)
        elif after is acceptance.standing_successions:
            acceptance.verify_standing_successions(migration)
        elif after is acceptance.standing_expired:
            assert before is acceptance.standing_successions
            acceptance.verify_standing_expired(migration)
        else:
            assert after is acceptance.standing_replacement
            acceptance.verify_standing_replacement(migration)
    config = steps.upgrade.call_args.args[0]
    assert config.attributes["connection"] is writer
    writer.commit.assert_not_called()
    assert steps.mock_calls == [
        call.check(writer, before),
        call.upgrade(config, after.REVISION),
        call.check(writer, after),
        call.rollback(),
        call.check(reader, before),
    ]


def test_client_delivery_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cd0179")
    assert revision is not None
    latest = acceptance.client_delivery
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.scoped_review.REVISION == "r6sr0178"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v148-client-delivery"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_scoped_review_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sr0178")
    assert revision is not None
    latest = acceptance.scoped_review
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.key_order.REVISION == "r6ko0177"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v147-scoped-review"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_inventory_transfer_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision(acceptance.inventory_transfer.REVISION)
    assert revision is not None
    latest = acceptance.inventory_transfer
    assert revision.revision == latest.REVISION
    assert revision.down_revision == acceptance.revisit.REVISION == "r6rv0174"
    assert revision.module.verify_upgrade is latest.verify_upgrade
    assert latest.CONTRACT == "gml-security-v144-inventory-transfer"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_revisit_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision(acceptance.revisit.REVISION)
    assert revision is not None
    assert revision.revision == acceptance.revisit.REVISION
    assert revision.down_revision == acceptance.resume.REVISION == "r6rr0173"
    assert revision.module.verify_upgrade is acceptance.revisit.verify_upgrade
    assert acceptance.revisit.CONTRACT == "gml-security-v143-review-revisit"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_resume_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision(acceptance.resume.REVISION)
    assert revision is not None
    assert revision.revision == acceptance.resume.REVISION
    assert revision.down_revision == acceptance.recheck.REVISION == "r6rc0172"
    assert revision.module.verify_upgrade is acceptance.resume.verify_upgrade
    assert acceptance.resume.CONTRACT == "gml-security-v142-review-resume"
    with pytest.raises(RuntimeError, match="Preserve"):
        revision.module.downgrade()


def test_draft_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6dr0171")
    assert revision is not None
    assert revision.revision == acceptance.draft.REVISION
    assert revision.down_revision == acceptance.acquisition.REVISION == "r6ac0170"
    assert revision.module.verify_upgrade is acceptance.draft.verify_upgrade
    assert acceptance.draft.CONTRACT == "gml-security-v140-retained-draft"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_acquisition_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ac0170")
    assert revision is not None
    assert revision.revision == acceptance.acquisition.REVISION
    assert revision.down_revision == acceptance.transfer.REVISION == "r6st0169"
    assert revision.module.verify_upgrade is acceptance.acquisition.verify_upgrade
    assert acceptance.acquisition.CONTRACT == "gml-security-v139-acquisition-lease"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_transfer_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6st0169")
    assert revision is not None
    assert revision.revision == acceptance.transfer.REVISION
    assert revision.down_revision == acceptance.reviewed.REVISION == "r6sr0168"
    assert revision.module.verify_upgrade is acceptance.transfer.verify_upgrade
    assert acceptance.transfer.CONTRACT == "gml-security-v138-study-transfer"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_reviewed_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sr0168")
    assert revision is not None
    assert revision.revision == acceptance.reviewed.REVISION
    assert revision.down_revision == acceptance.cited.REVISION == "r6cc0167"
    assert revision.module.verify_upgrade is acceptance.reviewed.verify_upgrade
    assert acceptance.reviewed.CONTRACT == "gml-security-v137-source-review"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_cited_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6cc0167")
    assert revision is not None
    assert revision.revision == acceptance.cited.REVISION
    assert revision.down_revision == acceptance.continuation.REVISION == "r6sc0166"
    assert revision.module.verify_upgrade is acceptance.cited.verify_upgrade
    assert acceptance.cited.CONTRACT == "gml-security-v136-cited-custody"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_study_continuation_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6sc0166")
    assert revision is not None
    assert revision.revision == acceptance.continuation.REVISION
    assert revision.down_revision == acceptance.intake.REVISION == "r6it0165"
    assert revision.module.verify_upgrade is acceptance.continuation.verify_upgrade
    assert acceptance.continuation.CONTRACT == "gml-security-v135-study-continuation"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


def test_provider_intake_revision() -> None:
    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6it0165")
    assert revision is not None
    assert revision.revision == acceptance.intake.REVISION
    assert revision.down_revision == acceptance.disposition.REVISION == "r6pd0164"
    assert revision.module.verify_upgrade is acceptance.intake.verify_upgrade
    assert acceptance.intake.CONTRACT == "gml-security-v134-provider-intake"
    with pytest.raises(RuntimeError, match="Retain"):
        revision.module.downgrade()


@pytest.mark.parametrize("offset", range(5))
@pytest.mark.parametrize("flag", [None, True])
def test_idle_requires_five_explicit_negatives(offset: int, flag: bool | None) -> None:
    connection = Mock(spec=Connection)
    answer = connection.exec_driver_sql.return_value.one
    values: list[bool | None] = [False] * 5
    values[offset] = flag
    answer.return_value = tuple(values)
    with pytest.raises(ValueError, match="Unsettled"):
        intake_upgrade.require_idle(connection)
    lock, query = connection.exec_driver_sql.call_args_list
    assert lock.args[0].count("pg_advisory_xact_lock(") == 3
    for gate in (
        STUDY_GUARD,
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
    ):
        assert query.args[0].count(gate) == 1
    answer.return_value = (False,) * 4
    with pytest.raises(ValueError, match="Unsettled"):
        intake_upgrade.require_idle(connection)
    answer.return_value = (False,) * 5
    intake_upgrade.require_idle(connection)
    answer.return_value = tuple(values)
    with pytest.raises(ValueError, match="Unsettled"):
        intake_upgrade.require_idle(connection, closed_lookup=True)
    retry = connection.exec_driver_sql.call_args_list[-1].args[0]
    assert retry.endswith(query.args[0].split(STUDY_GUARD)[1])
    assert "pending WHERE slot<>47)>1" in retry and "pending WHERE slot=47)>1" in retry
    assert "q.slot NOT IN (17,47)" in retry
    assert "tr.provider='itad'" in retry and "tr.state='cancelled'" in retry
    assert "r.samples[2]=q.sample" in retry and "d.sealed_pair" in retry
    assert "count(b.permit)=5" in retry and "ARRAY[42,43]" in retry
    assert "lookup_retry" not in retry  # Column absent on SC149.


@pytest.mark.parametrize(
    "catalog",
    [
        acceptance.candidate,
        acceptance.recovery,
        acceptance.lookup,
        acceptance.provider,
        acceptance.standing,
        acceptance.disposition,
        acceptance.intake,
        acceptance.continuation,
        acceptance.cited,
        acceptance.reviewed,
        acceptance.transfer,
        acceptance.inventory_transfer,
        acceptance.review_transfer,
        acceptance.key_order,
        acceptance.scoped_review,
        acceptance.client_delivery,
        acceptance.sealed_pair,
        acceptance.lookup_retry,
        acceptance.source_lease,
        acceptance.observer_retry,
        acceptance.comparison_resume,
        acceptance.citation_recovery,
        acceptance.dispatch_recovery,
        acceptance.registered_recovery,
        acceptance.standing_extension,
        acceptance.operator_recovery,
        acceptance.seal_recovery,
        acceptance.third_recovery,
        acceptance.frozen_segments,
        acceptance.independent_panel,
        acceptance.combined_panel,
        acceptance.ordered_panel,
        acceptance.citation_panel,
        acceptance.replacement_panel,
        acceptance.choice_panel,
        acceptance.panel_execution,
        acceptance.panel_recovery,
        acceptance.panel_inline,
        acceptance.panel_blocks,
        acceptance.panel_renewal,
        acceptance.panel_retirement,
        acceptance.standing_followon,
        acceptance.review_preparation,
        acceptance.observation_validity,
        acceptance.standing_final,
        acceptance.standing_continuation,
        acceptance.standing_successor,
        acceptance.standing_resume,
        acceptance.standing_reentry,
        acceptance.standing_return,
        acceptance.position_zero,
        acceptance.standing_tenth,
        acceptance.standing_eleventh,
        acceptance.standing_twelfth,
        acceptance.standing_successions,
        acceptance.standing_expired,
        acceptance.standing_replacement,
    ],
)
def test_full_and_compact_catalog_sentinels(catalog: ModuleType) -> None:
    def bounds(sql: str) -> list[int]:
        return [int(i) for i in re.findall(r"(?<=LIMIT )\d+\b", sql)]

    assert bounds(catalog.CATALOG_SQL) == list(catalog.LIMITS)
    assert bounds(catalog.FUNCTION_NAMES_SQL) == [catalog.FUNCTION_LIMIT]
    assert bounds(catalog.RELATIONS_SQL) == [catalog.RELATION_LIMIT]
    assert bounds(catalog.COMPACT_SQL) == [
        catalog.RELATION_LIMIT,
        catalog.FUNCTION_LIMIT,
        catalog.TRIGGER_LIMIT,
        *catalog.LIMITS,
    ]
    for digest in (catalog.COMPACT_SHA256, catalog.FULL_SHA256):
        assert re.fullmatch("[a-f0-9]{64}", digest)
    assert catalog.COMPACT_SHA256 != catalog.FULL_SHA256
    connection = Mock(spec=Connection)
    connection.execute.return_value.scalar_one.return_value = {
        "function_count": catalog.FUNCTION_LIMIT,
        "snapshot": {},
    }
    with pytest.raises(ValueError, match="oversized"):
        catalog.admit_catalog(connection)

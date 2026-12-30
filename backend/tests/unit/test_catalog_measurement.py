"""Offline catalog-measurement checks, without any database connection."""

import ast
import inspect
import json
from dataclasses import replace
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from sqlalchemy import URL, Connection

from game_market_intel.storage.postgresql import choice_panel_catalog as choice
from game_market_intel.storage.postgresql import citation_panel_catalog as cited
from game_market_intel.storage.postgresql import citation_recovery_catalog as citation
from game_market_intel.storage.postgresql import combined_panel_catalog as combined
from game_market_intel.storage.postgresql import comparison_resume_catalog as comparison
from game_market_intel.storage.postgresql import dispatch_recovery_catalog as dispatch
from game_market_intel.storage.postgresql import frozen_segments_catalog as segments
from game_market_intel.storage.postgresql import independent_panel_catalog as panel
from game_market_intel.storage.postgresql import inventory_transfer_catalog as prior
from game_market_intel.storage.postgresql import key_order_catalog as key_order
from game_market_intel.storage.postgresql import lookup_retry_catalog as retry
from game_market_intel.storage.postgresql import (
    observation_validity_catalog as validity,
)
from game_market_intel.storage.postgresql import observer_retry_catalog as observer
from game_market_intel.storage.postgresql import operator_recovery_catalog as handoff
from game_market_intel.storage.postgresql import ordered_panel_catalog as ordered
from game_market_intel.storage.postgresql import panel_blocks_catalog as blocks
from game_market_intel.storage.postgresql import panel_execution_catalog as execution
from game_market_intel.storage.postgresql import panel_inline_catalog as inline
from game_market_intel.storage.postgresql import panel_recovery_catalog as recovery
from game_market_intel.storage.postgresql import panel_renewal_catalog as renewed
from game_market_intel.storage.postgresql import panel_retirement_catalog as retired
from game_market_intel.storage.postgresql import provider_catalog as provider
from game_market_intel.storage.postgresql import recheck_transfer_catalog as scoped
from game_market_intel.storage.postgresql import (
    registered_recovery_catalog as registered,
)
from game_market_intel.storage.postgresql import (
    replacement_panel_catalog as replacement,
)
from game_market_intel.storage.postgresql import (
    review_preparation_catalog as preparation,
)
from game_market_intel.storage.postgresql import review_transfer_catalog as catalog
from game_market_intel.storage.postgresql import seal_recovery_catalog as closing
from game_market_intel.storage.postgresql import sealed_pair_catalog as sealed
from game_market_intel.storage.postgresql import source_lease_catalog as lease
from game_market_intel.storage.postgresql import (
    standing_continuation_catalog as paired,
)
from game_market_intel.storage.postgresql import standing_delivery_catalog as delivery
from game_market_intel.storage.postgresql import standing_extension_catalog as renewal
from game_market_intel.storage.postgresql import standing_final_catalog as final
from game_market_intel.storage.postgresql import standing_followon_catalog as followon
from game_market_intel.storage.postgresql import standing_reentry_catalog as reentry
from game_market_intel.storage.postgresql import standing_resume_catalog as resume
from game_market_intel.storage.postgresql import standing_return_catalog as returned
from game_market_intel.storage.postgresql import standing_successor_catalog as successor
from game_market_intel.storage.postgresql import (
    third_recovery_catalog as third_recovery,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    CatalogLimits,
    catalog_fingerprint,
)
from tools.verification import catalog_measurement as lab
from tools.verification.offline_isolation import installed_offline_cli_guards

TASK = UUID("00983452-1170-4666-9ae9-416fee0b0be1")
SUFFIX = TASK.hex[:12]
DB = "gmi_g16w_" + SUFFIX
LOGIN = "gmi_g16k_migration_" + SUFFIX
PRIVATE = "synthetic-private-definition"
COUNTS = CatalogLimits(1, 13, 2, 1, 3, 2)._asdict()
ENVELOPE = dict(
    relations=[["a", "r"], ["z", "i"]],
    triggers=[["a", "test", "O", PRIVATE]],
    schema=[["owner", None]],
    extra_types=False,
)
COMPACT = dict(**ENVELOPE, catalog=dict(sha256="a" * 64, counts=COUNTS))


def _connection(*, installed: bool) -> MagicMock:
    c = MagicMock(spec=Connection)
    c.engine = SimpleNamespace()
    c.engine.url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", port=5432, database=DB, username=LOGIN
    )
    c.connection.driver_connection = SimpleNamespace(
        autocommit=False,
        info=SimpleNamespace(hostaddr="127.0.0.1", port=5432, dbname=DB, user=LOGIN),
    )
    c.in_transaction.return_value = True
    c.invalidated = False
    marker = catalog.REVISION if installed else prior.REVISION
    c.exec_driver_sql.return_value.one.return_value = (
        DB,
        LOGIN,
        LOGIN,
        True,
        5432,
        180007,
    )
    c.exec_driver_sql.return_value.scalars.return_value = (marker,)
    c.execute.return_value.scalar_one.side_effect = [
        f"SELECT '{catalog.CONTRACT}'::text",
        {"function_count": 1, "snapshot": COMPACT},
        f"SELECT '{catalog.CONTRACT}'::text",
    ]
    c.execute.return_value.one.side_effect = [
        (["fn"], ENVELOPE["relations"], ENVELOPE["triggers"], False, [["owner", None]]),
        ("b" * 64, 5_200_030, COUNTS),
    ]
    return c


def _measure(c: MagicMock, *, installing: bool = False) -> lab.Measurement:
    with (
        patch.object(lab, "namespace_suffix", return_value=SUFFIX),
        installed_offline_cli_guards(),
    ):
        return lab.measure(c, TASK, catalog, installing=installing)


@pytest.mark.parametrize("installing", [True, False])
def test_measures_current_or_in_transaction_upgrade(installing: bool) -> None:
    c = _connection(installed=not installing)
    row = _measure(c, installing=installing)
    assert row.revision == catalog.REVISION
    assert row.contract == catalog.CONTRACT
    assert row.observed_revision == (prior.REVISION if installing else catalog.REVISION)
    assert row.full_sha256 == "b" * 64 and row.full_bytes == 5_200_030
    assert row.compact_sha256 == catalog_fingerprint(COMPACT)
    assert row.counts == COUNTS
    marker, compact, inventory, canonical, final = c.execute.call_args_list
    assert marker.args[0] is final.args[0]
    sql = str(marker.args[0])
    assert "pg_catalog.pg_proc" in sql and "n.nspname='gmi'" in sql
    assert "p.pronargs=0" in sql and "p.prokind='f'" in sql
    assert "p.proname='security_contract_version'" in sql
    assert "to_regprocedure" not in sql
    assert str(compact.args[0]) == catalog.COMPACT_SQL
    assert catalog.FUNCTION_NAMES_SQL in str(inventory.args[0])
    assert catalog.RELATIONS_SQL in str(inventory.args[0])
    assert str(canonical.args[0]).endswith(provider._CANONICAL)
    assert canonical.args[1] == {
        "functions": ["fn"],
        "tables": ["a"],
        "rest": json.dumps(ENVELOPE, sort_keys=True, separators=(",", ":"))[1:],
    }
    assert PRIVATE not in repr(row) + row.literal()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
    with pytest.raises(ValueError):
        row.verify(catalog)


def test_grouped_verification_starts_at_review_transfer() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert len(LEGACY_PAIRS) == 19
    assert LEGACY_PAIRS[-1][1] is prior
    assert (prior, catalog) not in LEGACY_PAIRS
    assert (catalog, key_order) not in LEGACY_PAIRS
    assert all(int(target.REVISION[-4:]) <= 175 for _, target in LEGACY_PAIRS)
    assert lab._expected(key_order, installing=True) == catalog.REVISION
    assert lab._expected(key_order, installing=False) == key_order.REVISION
    assert (key_order, scoped) not in LEGACY_PAIRS
    assert lab._expected(scoped, installing=True) == key_order.REVISION
    assert lab._expected(scoped, installing=False) == scoped.REVISION
    assert (scoped, delivery) not in LEGACY_PAIRS
    assert lab._expected(delivery, installing=True) == scoped.REVISION
    assert lab._expected(delivery, installing=False) == delivery.REVISION
    assert (delivery, sealed) not in LEGACY_PAIRS
    assert lab._expected(sealed, installing=True) == delivery.REVISION
    assert lab._expected(sealed, installing=False) == sealed.REVISION
    assert (sealed, retry) not in LEGACY_PAIRS
    assert lab._expected(retry, installing=True) == sealed.REVISION
    assert lab._expected(retry, installing=False) == retry.REVISION
    assert (retry, lease) not in LEGACY_PAIRS
    assert lab._expected(lease, installing=True) == retry.REVISION
    assert lab._expected(lease, installing=False) == lease.REVISION
    assert (lease, observer) not in LEGACY_PAIRS
    assert lab._expected(observer, installing=True) == lease.REVISION
    assert lab._expected(observer, installing=False) == observer.REVISION
    assert (observer, comparison) not in LEGACY_PAIRS
    assert lab._expected(comparison, installing=True) == observer.REVISION
    assert lab._expected(comparison, installing=False) == comparison.REVISION
    assert (comparison, citation) not in LEGACY_PAIRS
    assert lab._expected(citation, installing=True) == comparison.REVISION
    assert lab._expected(citation, installing=False) == citation.REVISION
    assert (citation, dispatch) not in LEGACY_PAIRS
    assert lab._expected(dispatch, installing=True) == citation.REVISION
    assert lab._expected(dispatch, installing=False) == dispatch.REVISION
    assert (dispatch, registered) not in LEGACY_PAIRS
    assert lab._expected(registered, installing=True) == dispatch.REVISION
    assert lab._expected(registered, installing=False) == registered.REVISION
    assert (registered, renewal) not in LEGACY_PAIRS
    assert lab._expected(renewal, installing=True) == registered.REVISION
    assert lab._expected(renewal, installing=False) == renewal.REVISION
    assert (renewal, handoff) not in LEGACY_PAIRS
    assert lab._expected(handoff, installing=True) == renewal.REVISION
    assert lab._expected(handoff, installing=False) == handoff.REVISION
    assert (handoff, closing) not in LEGACY_PAIRS
    assert lab._expected(closing, installing=True) == handoff.REVISION
    assert lab._expected(closing, installing=False) == closing.REVISION
    assert (closing, third_recovery) not in LEGACY_PAIRS
    assert lab._expected(third_recovery, installing=True) == closing.REVISION
    assert lab._expected(third_recovery, installing=False) == third_recovery.REVISION
    assert (third_recovery, segments) not in LEGACY_PAIRS
    assert lab._expected(segments, installing=True) == third_recovery.REVISION
    assert lab._expected(segments, installing=False) == segments.REVISION
    assert (segments, panel) not in LEGACY_PAIRS
    assert lab._expected(panel, installing=True) == segments.REVISION
    assert lab._expected(panel, installing=False) == panel.REVISION
    assert (panel, combined) not in LEGACY_PAIRS
    assert lab._expected(combined, installing=True) == panel.REVISION
    assert lab._expected(combined, installing=False) == combined.REVISION
    assert (combined, ordered) not in LEGACY_PAIRS
    assert lab._expected(ordered, installing=True) == combined.REVISION
    assert lab._expected(ordered, installing=False) == ordered.REVISION
    assert (ordered, cited) not in LEGACY_PAIRS
    assert lab._expected(cited, installing=True) == ordered.REVISION
    assert lab._expected(cited, installing=False) == cited.REVISION
    assert (cited, replacement) not in LEGACY_PAIRS
    assert lab._expected(replacement, installing=True) == cited.REVISION
    assert lab._expected(replacement, installing=False) == replacement.REVISION
    assert (replacement, choice) not in LEGACY_PAIRS
    assert lab._expected(choice, installing=True) == replacement.REVISION
    assert lab._expected(choice, installing=False) == choice.REVISION
    assert (choice, execution) not in LEGACY_PAIRS
    assert lab._expected(execution, installing=True) == choice.REVISION
    assert lab._expected(execution, installing=False) == execution.REVISION
    assert (execution, recovery) not in LEGACY_PAIRS
    assert lab._expected(recovery, installing=True) == execution.REVISION
    assert lab._expected(recovery, installing=False) == recovery.REVISION
    assert (recovery, inline) not in LEGACY_PAIRS
    assert lab._expected(inline, installing=True) == recovery.REVISION
    assert lab._expected(inline, installing=False) == inline.REVISION
    assert (inline, blocks) not in LEGACY_PAIRS
    assert lab._expected(blocks, installing=True) == inline.REVISION
    assert lab._expected(blocks, installing=False) == blocks.REVISION
    assert (blocks, renewed) not in LEGACY_PAIRS
    assert lab._expected(renewed, installing=True) == blocks.REVISION
    assert lab._expected(renewed, installing=False) == renewed.REVISION
    assert (renewed, retired) not in LEGACY_PAIRS
    assert lab._expected(retired, installing=True) == renewed.REVISION
    assert lab._expected(retired, installing=False) == retired.REVISION
    assert retired.COUNTS == renewed.COUNTS
    assert retired.FULL_SHA256 != renewed.FULL_SHA256
    assert retired.COMPACT_SHA256 != renewed.COMPACT_SHA256
    _baseline(retired).verify(retired)
    assert (retired, followon) not in LEGACY_PAIRS
    assert lab._expected(followon, installing=True) == retired.REVISION
    assert lab._expected(followon, installing=False) == followon.REVISION
    assert followon.COUNTS == {
        "tables": retired.COUNTS["tables"] + 1,
        "columns": retired.COUNTS["columns"] + 13,
        "indexes": retired.COUNTS["indexes"] + 5,
        "policies": retired.COUNTS["policies"] + 1,
        "functions": retired.COUNTS["functions"],
        "constraints": retired.COUNTS["constraints"] + 29,
    }
    assert followon.RELATION_LIMIT == retired.RELATION_LIMIT + 6
    assert followon.FUNCTION_LIMIT == retired.FUNCTION_LIMIT
    assert followon.TRIGGER_LIMIT == retired.TRIGGER_LIMIT
    assert followon.FULL_SHA256 != retired.FULL_SHA256
    assert followon.COMPACT_SHA256 != retired.COMPACT_SHA256
    _baseline(followon).verify(followon)


def test_review_preparation_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (followon, preparation) not in LEGACY_PAIRS
    assert lab._expected(preparation, installing=True) == followon.REVISION
    assert lab._expected(preparation, installing=False) == preparation.REVISION
    deltas = {
        "tables": 2,
        "columns": 18,
        "indexes": 5,
        "policies": 3,
        "functions": 3,
        "constraints": 43,
    }
    assert preparation.COUNTS == {
        k: followon.COUNTS[k] + delta for k, delta in deltas.items()
    }
    assert preparation.RELATION_LIMIT == followon.RELATION_LIMIT + 7
    assert preparation.FUNCTION_LIMIT == followon.FUNCTION_LIMIT + 3
    assert preparation.TRIGGER_LIMIT == followon.TRIGGER_LIMIT
    assert preparation.FULL_SHA256 != followon.FULL_SHA256
    assert preparation.COMPACT_SHA256 != followon.COMPACT_SHA256
    _baseline(preparation).verify(preparation)


def test_observation_validity_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (preparation, validity) not in LEGACY_PAIRS
    assert lab._expected(validity, installing=True) == preparation.REVISION
    assert lab._expected(validity, installing=False) == validity.REVISION
    assert validity.COUNTS == preparation.COUNTS
    assert validity.LIMITS == preparation.LIMITS
    assert validity.RELATION_LIMIT == preparation.RELATION_LIMIT
    assert validity.FUNCTION_LIMIT == preparation.FUNCTION_LIMIT
    assert validity.TRIGGER_LIMIT == preparation.TRIGGER_LIMIT
    assert validity.FULL_SHA256 not in (preparation.FULL_SHA256, "0" * 64)
    assert validity.COMPACT_SHA256 not in (preparation.COMPACT_SHA256, "0" * 64)
    assert validity.FULL_BYTES > 0
    installed = _baseline(validity)
    installed.verify(validity)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=preparation.REVISION).verify(validity)


def test_standing_final_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (validity, final) not in LEGACY_PAIRS
    assert lab._expected(final, installing=True) == validity.REVISION
    assert lab._expected(final, installing=False) == final.REVISION
    assert final.COUNTS == validity.COUNTS
    assert final.LIMITS == validity.LIMITS
    assert final.RELATION_LIMIT == validity.RELATION_LIMIT
    assert final.FUNCTION_LIMIT == validity.FUNCTION_LIMIT
    assert final.TRIGGER_LIMIT == validity.TRIGGER_LIMIT
    assert final.FULL_SHA256 not in (validity.FULL_SHA256, "0" * 64)
    assert final.COMPACT_SHA256 not in (validity.COMPACT_SHA256, "0" * 64)
    assert final.FULL_BYTES > 0
    installed = _baseline(final)
    installed.verify(final)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=validity.REVISION).verify(final)


def test_standing_continuation_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (final, paired) not in LEGACY_PAIRS
    assert lab._expected(paired, installing=True) == final.REVISION
    assert lab._expected(paired, installing=False) == paired.REVISION
    assert paired.COUNTS == final.COUNTS
    assert paired.LIMITS == final.LIMITS
    assert paired.RELATION_LIMIT == final.RELATION_LIMIT
    assert paired.FUNCTION_LIMIT == final.FUNCTION_LIMIT
    assert paired.TRIGGER_LIMIT == final.TRIGGER_LIMIT
    assert paired.FULL_SHA256 not in (final.FULL_SHA256, "0" * 64)
    assert paired.COMPACT_SHA256 not in (final.COMPACT_SHA256, "0" * 64)
    assert paired.FULL_BYTES > 0
    installed = _baseline(paired)
    installed.verify(paired)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=final.REVISION).verify(paired)


def test_standing_successor_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (paired, successor) not in LEGACY_PAIRS
    assert lab._expected(successor, installing=True) == paired.REVISION
    assert lab._expected(successor, installing=False) == successor.REVISION
    assert successor.COUNTS == paired.COUNTS
    assert successor.LIMITS == paired.LIMITS
    assert successor.RELATION_LIMIT == paired.RELATION_LIMIT
    assert successor.FUNCTION_LIMIT == paired.FUNCTION_LIMIT
    assert successor.TRIGGER_LIMIT == paired.TRIGGER_LIMIT
    assert successor.FULL_SHA256 not in (paired.FULL_SHA256, "0" * 64)
    assert successor.COMPACT_SHA256 not in (paired.COMPACT_SHA256, "0" * 64)
    assert successor.FULL_BYTES > 0
    installed = _baseline(successor)
    installed.verify(successor)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=paired.REVISION).verify(successor)


def test_standing_resume_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (successor, resume) not in LEGACY_PAIRS
    assert lab._expected(resume, installing=True) == successor.REVISION
    assert lab._expected(resume, installing=False) == resume.REVISION
    assert resume.COUNTS == successor.COUNTS
    assert resume.LIMITS == successor.LIMITS
    assert resume.RELATION_LIMIT == successor.RELATION_LIMIT
    assert resume.FUNCTION_LIMIT == successor.FUNCTION_LIMIT
    assert resume.TRIGGER_LIMIT == successor.TRIGGER_LIMIT
    assert resume.FULL_SHA256 not in (successor.FULL_SHA256, "0" * 64)
    assert resume.COMPACT_SHA256 not in (successor.COMPACT_SHA256, "0" * 64)
    assert resume.FULL_BYTES > 0
    installed = _baseline(resume)
    installed.verify(resume)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=successor.REVISION).verify(resume)


def test_standing_reentry_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (resume, reentry) not in LEGACY_PAIRS
    assert lab._expected(reentry, installing=True) == resume.REVISION
    assert lab._expected(reentry, installing=False) == reentry.REVISION
    assert reentry.COUNTS == resume.COUNTS
    assert reentry.LIMITS == resume.LIMITS
    assert reentry.RELATION_LIMIT == resume.RELATION_LIMIT
    assert reentry.FUNCTION_LIMIT == resume.FUNCTION_LIMIT
    assert reentry.TRIGGER_LIMIT == resume.TRIGGER_LIMIT
    assert reentry.FULL_SHA256 not in (resume.FULL_SHA256, "0" * 64)
    assert reentry.COMPACT_SHA256 not in (resume.COMPACT_SHA256, "0" * 64)
    assert reentry.FULL_BYTES > 0
    installed = _baseline(reentry)
    installed.verify(reentry)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=resume.REVISION).verify(reentry)


def test_standing_return_measurement() -> None:
    from tools.verification.evaluation_postgresql import LEGACY_PAIRS

    assert (reentry, returned) not in LEGACY_PAIRS
    assert lab._expected(returned, installing=True) == reentry.REVISION
    assert lab._expected(returned, installing=False) == returned.REVISION
    assert returned.COUNTS == reentry.COUNTS
    assert returned.LIMITS == reentry.LIMITS
    assert returned.RELATION_LIMIT == reentry.RELATION_LIMIT
    assert returned.FUNCTION_LIMIT == reentry.FUNCTION_LIMIT
    assert returned.TRIGGER_LIMIT == reentry.TRIGGER_LIMIT
    assert returned.FULL_SHA256 not in (reentry.FULL_SHA256, "0" * 64)
    assert returned.COMPACT_SHA256 not in (reentry.COMPACT_SHA256, "0" * 64)
    assert returned.FULL_BYTES > 0
    installed = _baseline(returned)
    installed.verify(returned)
    with pytest.raises(ValueError, match="Versioned catalog pins differ"):
        replace(installed, observed_revision=reentry.REVISION).verify(returned)


@pytest.mark.parametrize(
    "before,after,count",
    [
        (combined, ordered, 654),
        (ordered, cited, 656),
        (cited, replacement, 657),
        (replacement, choice, 659),
        (choice, execution, 660),
        (execution, recovery, 664),
        (recovery, inline, 667),
        (inline, blocks, 670),
        (blocks, renewed, 673),
    ],
)
def test_panel_measurement_uses_the_new_functions_and_a_strict_bound(
    before: ModuleType, after: ModuleType, count: int
) -> None:
    expected = {**before.COUNTS, "functions": count}
    if after is replacement:
        # One preflight row type, its primary index and two role policies.
        expected.update(
            tables=expected["tables"] + 1,
            columns=expected["columns"] + 13,
            indexes=expected["indexes"] + 1,
            policies=expected["policies"] + 2,
            constraints=expected["constraints"] + 20,
        )
    elif after is recovery:
        expected.update(
            tables=expected["tables"] + 1,
            columns=expected["columns"] + 9,
            indexes=expected["indexes"] + 2,
            policies=expected["policies"] + 1,
            constraints=expected["constraints"] + 20,
        )
    elif after is renewed:
        # The assessment journal and single-use relay are separate from holds.
        expected.update(
            tables=expected["tables"] + 2,
            columns=expected["columns"] + 20,
            indexes=expected["indexes"] + 6,
            policies=expected["policies"] + 3,
            constraints=expected["constraints"] + 36,
        )
    assert after.COUNTS == expected
    assert after.FUNCTION_LIMIT == after.LIMITS.functions == count + 1
    c = MagicMock(spec=Connection)
    compact = dict(**ENVELOPE, catalog=dict(sha256="a" * 64, counts=after.COUNTS))
    observed = {"function_count": count, "snapshot": compact}
    c.execute.return_value.scalar_one.return_value = observed
    assert after.snapshot(c, compact=True) == compact
    assert str(c.execute.call_args.args[0]) == after.COMPACT_SQL
    with pytest.raises(ValueError, match="oversized"):
        before.snapshot(c, compact=True)
    observed["function_count"] = count + 1
    with pytest.raises(ValueError, match="oversized"):
        after.snapshot(c, compact=True)

    row = _baseline(after)
    with (
        patch.object(after, "COUNTS", dict(after.COUNTS, functions=count - 1)),
        pytest.raises(ValueError, match="Versioned catalog pins differ"),
    ):
        row.verify(after)


def _baseline(module: ModuleType = catalog) -> lab.Measurement:
    return lab.Measurement(
        module.REVISION,
        module.CONTRACT,
        module.REVISION,
        module.FULL_SHA256,
        module.COMPACT_SHA256,
        module.FULL_BYTES,
        CatalogLimits(**module.COUNTS),
    )


@pytest.mark.parametrize(
    "module",
    [
        catalog,
        key_order,
        scoped,
        delivery,
        sealed,
        retry,
        registered,
        renewal,
        handoff,
        closing,
        third_recovery,
        segments,
        panel,
        combined,
        ordered,
        cited,
        replacement,
        choice,
        execution,
        recovery,
    ],
)
def test_complete_literal_matches_the_reviewed_assignment(module: ModuleType) -> None:
    row = _baseline(module)
    row.verify(module)
    note, group = row.literal().split("\n", 1)
    assert note == f"# {module.REVISION} / {module.CONTRACT}"
    assert inspect.getsource(module).count(group) == 1
    (assignment,) = ast.parse(group).body
    assert isinstance(assignment, ast.Assign)
    assert ast.literal_eval(assignment.value) == (
        module.FULL_SHA256,
        module.COMPACT_SHA256,
        module.FULL_BYTES,
        module.COUNTS,
    )
    detached = row.counts
    detached["columns"] -= 1
    with pytest.raises(ValueError):
        replace(row, observed_revision=prior.REVISION).verify(module)
    row.verify(module)


@pytest.mark.parametrize(
    "name", ["FULL_SHA256", "COMPACT_SHA256", "FULL_BYTES", "COUNTS"]
)
@pytest.mark.parametrize(
    "before,after",
    [
        (registered, renewal),
        (renewal, handoff),
        (handoff, closing),
        (closing, third_recovery),
        (third_recovery, segments),
        (segments, panel),
        (panel, combined),
        (combined, ordered),
        (ordered, cited),
        (cited, replacement),
        (replacement, choice),
        (choice, execution),
        (execution, recovery),
    ],
)
def test_rejects_a_mixed_catalog(
    name: str, before: ModuleType, after: ModuleType
) -> None:
    row = _baseline(after)
    with (
        patch.object(after, name, getattr(before, name)),
        pytest.raises(ValueError, match="Versioned catalog pins differ"),
    ):
        row.verify(after)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("REVISION", prior.REVISION),
        ("CONTRACT", prior.CONTRACT),
        ("FULL_SHA256", "c" * 64),
        ("COMPACT_SHA256", "c" * 64),
        ("FULL_BYTES", catalog.FULL_BYTES - 1),
        ("FULL_BYTES", float(catalog.FULL_BYTES)),
        ("COUNTS", dict(catalog.COUNTS, columns=catalog.COUNTS["columns"] - 1)),
        ("COUNTS", dict(catalog.COUNTS, policies=float(catalog.COUNTS["policies"]))),
        ("COUNTS", dict(catalog.COUNTS, other=0)),
    ],
)
def test_single_pin_or_profile_change_refused(name: str, value: object) -> None:
    baseline = _baseline()
    with patch.object(catalog, name, value), pytest.raises(ValueError):
        baseline.verify(catalog)


@pytest.mark.parametrize("fault", ["url", "role", "driver", "transaction", "task"])
def test_non_task_connections_rejected_before_sql(fault: str) -> None:
    c = _connection(installed=True)
    if fault == "url":
        c.engine.url = c.engine.url.set(host="remote.invalid")
    elif fault == "role":
        c.engine.url = c.engine.url.set(username="owner")
    elif fault == "driver":
        c.connection.driver_connection.info.hostaddr = "192.0.2.1"
    elif fault == "transaction":
        c.in_transaction.return_value = False
    else:
        c.engine.url = c.engine.url.set(
            database="gmi_g16w_" + "f" * 12,
            username="gmi_g16k_migration_" + "f" * 12,
        )
    with pytest.raises(ValueError):
        _measure(c)
    c.execute.assert_not_called()
    c.exec_driver_sql.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    ["identity", "before", "after", "contract", "counts", "envelope", "size", "tx"],
)
def test_rejects_unverified_or_inconsistent_evidence(fault: str) -> None:
    c = _connection(installed=True)
    if fault == "identity":
        c.exec_driver_sql.return_value.one.return_value = (
            DB,
            LOGIN,
            "owner",
            True,
            5432,
            180007,
        )
    elif fault == "before":
        c = _connection(installed=False)
    elif fault == "after":
        c.exec_driver_sql.return_value.scalars.side_effect = [
            (catalog.REVISION,),
            (prior.REVISION,),
        ]
    elif fault == "contract":
        c.execute.return_value.scalar_one.side_effect = [
            f"SELECT '{prior.CONTRACT}'::text"
        ]
    elif fault == "tx":
        c.get_transaction.side_effect = [1, 1, 2]
    else:
        changed = dict(COUNTS, tables=True) if fault == "counts" else COUNTS
        extra = fault == "envelope"
        size = -1 if fault == "size" else 5_200_030
        c.execute.return_value.one.side_effect = [
            (
                ["fn"],
                ENVELOPE["relations"],
                ENVELOPE["triggers"],
                extra,
                [["owner", None]],
            ),
            ("b" * 64, size, changed),
        ]
    with pytest.raises(ValueError) as failure:
        _measure(c)
    assert PRIVATE not in str(failure.value)

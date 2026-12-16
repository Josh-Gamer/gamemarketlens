"""A validated image witness is request-local; every release reauthorizes."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.publication.durable_visual_codec import decode_bundle
from game_market_intel.publication.saved_image_read import (
    SavedImageRead,
    SavedImageSnapshot,
)
from game_market_intel.publication.visual_configuration import VisualUse
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_contract import STREAMS, JointBinding
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.postgresql_foundation import _report_projection
from tools.verification.publication_fixtures import canonical

if TYPE_CHECKING:
    import test_joint_source_matrix as matrix
    from test_durable_visual_cache import durable_config
    from test_joint_game_evidence import scope
    from test_saved_visual_configuration import NOW
else:
    from tests.unit import test_joint_source_matrix as matrix
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_saved_visual_configuration import NOW


@pytest.fixture
def image_case() -> Any:
    return _image_case(JointReportExport.model_validate_json(canonical("rich-artwork")))


def _image_case(value: JointReportExport, *, report_bound: bool = False) -> Any:
    owner, trial = uuid4(), uuid4()
    candidate = normalize_joint_publication(
        AutomaticReportHistorySaveRequest(
            operation=value.descriptor.operation,
            rendered_markdown=value.markdown,
            json_export=value,
            run_metadata=joint_run_metadata(value),
            operation_metadata=JointOperationMetadata(
                run_id=UUID(int=173),
                manifest_id=UUID(int=171),
                scope_sha256=value.descriptor.scope.sha256,
            ),
            regeneration_descriptor=value.descriptor,
        )
    )
    row = _report_projection(candidate, owner, NOW)
    artifacts = tuple(
        {
            "owner_user_id": owner,
            "report_id": candidate.report_id,
            "artifact_kind": kind,
            "media_type": media,
            "content": data,
            "byte_count": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "created_at": NOW,
        }
        for kind, media, data in (
            ("json", "application/json", candidate.report_json_bytes),
            (
                "markdown",
                "text/markdown; charset=utf-8",
                candidate.report_markdown_bytes,
            ),
        )
    )
    snapshot = StoredAutomaticReportSnapshot(row, artifacts, owner)
    original = snapshot.validate()
    game = bound_visual_game_id(value)
    assert game is not None
    config = replace(
        durable_config(),
        owner_user_id=owner,
        report_id=candidate.report_id,
        canonical_sha256=original.json_sha256,
        game_id=game,
    )
    if report_bound:
        config = replace(config, version="saved-report-visual-v3", display_ends_at=None)
    units: list[MagicMock] = []

    def transaction(user: UUID) -> MagicMock:
        assert user == owner
        unit = MagicMock()
        unit.__enter__.return_value = unit
        unit.__exit__.return_value = False
        unit.automatic_reports.read_active_snapshot.return_value = current[0]
        unit.read_saved_image.side_effect = lambda *args: (
            "available",
            config.document(),
            None if args[-1] else b"synthetic cache",
        )
        units.append(unit)
        return unit

    current = [snapshot]
    factory = MagicMock(side_effect=transaction)
    admission = PrivateVisualAdmission(factory, trial)
    args = (owner, config.report_id, config.canonical_sha256, config.game_id, "web")
    return admission, args, factory, units, current, row, artifacts, config


def test_missing_type_is_not_explicit_unknown() -> None:
    native = next(row for row in scope(STREAMS).bindings if row.stream == "igdb")
    legacy = JointBinding.model_validate(native.model_dump(exclude={"edition"}))
    assert legacy.edition == "base_game"
    with pytest.raises(ValidationError) as error:
        JointBinding.model_validate(legacy.model_dump(exclude={"game_type"}))
    assert [(e["loc"], e["type"]) for e in error.value.errors()] == [
        (("game_type",), "missing")
    ]


@pytest.mark.parametrize("channel", ("web", "pdf"))
def test_legacy_unknown_type_keeps_native_artwork_link(channel: VisualUse) -> None:
    selected = scope(STREAMS)
    bindings = tuple(
        row.model_copy(update={"game_type": "unknown"}) if row.stream == "igdb" else row
        for row in selected.bindings
    )
    legacy = selected.model_copy(update={"bindings": bindings})
    with patch.object(matrix, "scope", return_value=legacy):
        raw = canonical("rich-artwork")
    value = JointReportExport.model_validate_json(raw, strict=True)
    native = next(
        row for row in value.descriptor.scope.bindings if row.stream == "igdb"
    )
    assert native.game_type == "unknown"
    game = int(native.provider_id)
    assert bound_visual_game_id(value) == game

    admission, args, factory, units, _, _, artifacts, config = _image_case(
        value, report_bound=True
    )
    owner, report, digest = args[:3]
    assert config.game_id == game
    stored = artifacts[0]["content"]
    assert config.canonical_sha256 == hashlib.sha256(stored).hexdigest()
    assert JointReportExport.model_validate_json(stored, strict=True) == value
    target = owner, report, digest, game, channel
    assert not config.permits(*target, config.ends_at)
    assert config.permits_release(*target, config.ends_at)
    assert not config.permits_release(uuid4(), *target[1:], config.ends_at)

    # The synthetic database reports a spent channel with saved bytes.
    # Status is read-only. Neither a ready flag nor a blob proves delivery.
    transaction = factory.side_effect

    def recorded(user: UUID) -> MagicMock:
        unit = transaction(user)
        assert isinstance(unit, MagicMock)
        unit.read_artwork_status.return_value = {"state": "ready", "can_prepare": False}
        return unit

    factory.side_effect = recorded
    status = admission.artwork_status(*target)
    assert status.state == "ready" and not status.can_prepare
    units[-1].read_artwork_status.assert_called_once_with(admission.trial, *target[1:])
    read, clear = admission.saved_reader(*target)
    cached = read(False)
    units[-1].read_saved_image.assert_called_once_with(
        admission.trial, *target[1:], False
    )
    assert cached.state == "available" and cached.configuration == config
    assert cached.payload is not None
    with pytest.raises(ValueError, match="Invalid private visual cache"):
        decode_bundle(cached.payload, config)
    clear()
    for wrong in ((owner, report, "0" * 64, game), (owner, report, digest, game + 1)):
        refused = admission.artwork_status(*wrong, channel)
        assert refused.state == "unavailable" and not refused.can_prepare
        units[-1].read_artwork_status.assert_not_called()
    for unit in units:
        unit.rollback.assert_called_once()
        unit.__exit__.assert_called_once()
        unit.private_visual_configuration.assert_not_called()
        unit.commit.assert_not_called()


@contextmanager
def validated_snapshots(image_case: Any) -> Iterator[MagicMock]:
    units = image_case[3]
    validate = StoredAutomaticReportSnapshot.validate
    calls = MagicMock()

    def detached(snapshot: StoredAutomaticReportSnapshot) -> Any:
        units[-1].rollback.assert_called_once()
        units[-1].__exit__.assert_called_once()
        calls(snapshot)
        return validate(snapshot)

    with patch.object(StoredAutomaticReportSnapshot, "validate", detached):
        yield calls


def test_recheck_uses_exact_witness_but_new_authorized_transaction(
    image_case: Any,
) -> None:
    admission, args, factory, units, _, _, _, _ = image_case
    read, clear = admission.saved_reader(*args)
    with validated_snapshots(image_case) as original:
        assert read(False).state == "available"
        assert read(True).state == "available"
        assert original.call_count == 1
        assert factory.call_count == 2  # load and independently authorized recheck
        assert len({id(unit) for unit in units}) == 2
        for unit in units:
            unit.rollback.assert_called_once()
            unit.__exit__.assert_called_once()
            unit.commit.assert_not_called()
        for unit, check in zip(units, (False, True), strict=True):
            unit.bound_saved_visual_queries.assert_called_once()
            unit.automatic_reports.read_active_snapshot.assert_called_once_with(
                args[1], shared_read=True
            )
            unit.read_saved_image.assert_called_once_with(
                admission.trial, *args[1:], check
            )
        clear()
        assert read(True).state == "available"
        assert original.call_count == 2


@pytest.mark.parametrize("changed", ["owner", "metadata", "artifact", "type"])
def test_changed_snapshot_rejects_before_cache_release(
    image_case: Any, changed: str
) -> None:
    admission, args, _, units, current, row, artifacts, _ = image_case
    read, _ = admission.saved_reader(*args)
    assert read(False).state == "available"
    modified, contents, owner = deepcopy(row), deepcopy(artifacts), args[0]
    if changed == "owner":
        owner = uuid4()
    elif changed == "metadata":
        modified["research_object_title"] = "changed"
    elif changed == "type":
        modified["generation_number"] = False
    else:
        contents[0]["content"] += b" "
    current[0] = StoredAutomaticReportSnapshot(modified, contents, owner)
    assert read(True).state == "changed"
    units[-1].read_saved_image.assert_not_called()
    units[-1].__exit__.assert_called_once()


@pytest.mark.parametrize(
    "state", ["denied", "expired", "not_saved", "changed", "exception"]
)
def test_failed_recheck_invalidates_witness(image_case: Any, state: str) -> None:
    admission, args, factory, _, _, _, _, _ = image_case
    read, _ = admission.saved_reader(*args)
    with validated_snapshots(image_case) as original:
        assert read(False).state == "available"
        transaction = factory.side_effect

        def denied(user: UUID) -> MagicMock:
            unit = transaction(user)
            assert isinstance(unit, MagicMock)
            if state == "exception":
                unit.__enter__.side_effect = PersistenceUnavailableError()
            else:
                unit.read_saved_image.side_effect = None
                unit.read_saved_image.return_value = (state, None, None)
            return unit

        factory.side_effect = denied
        if state == "exception":
            with pytest.raises(PersistenceUnavailableError):
                read(True)
        else:
            assert read(True).state == state
        factory.side_effect = transaction
        assert read(True).state == "available"
        assert original.call_count == 2


def test_independent_reader_and_new_load_never_inherit_witness(image_case: Any) -> None:
    admission, args, _, _, _, _, _, _ = image_case
    first, _ = admission.saved_reader(*args)
    second, _ = admission.saved_reader(*args)
    with validated_snapshots(image_case) as original:
        assert first(False).state == "available"
        assert second(True).state == "available"
        assert first(False).state == "available"
        assert original.call_count == 3


@pytest.mark.parametrize("failure", ["rollback", "close"])
def test_capture_must_close_before_validation_or_release(
    image_case: Any, failure: str
) -> None:
    admission, args, factory, _, _, _, _, _ = image_case
    transaction = factory.side_effect

    def failing(user: UUID) -> MagicMock:
        unit = transaction(user)
        assert isinstance(unit, MagicMock)
        target = unit.rollback if failure == "rollback" else unit.__exit__
        target.side_effect = PersistenceUnavailableError()
        return unit

    factory.side_effect = failing
    read, _ = admission.saved_reader(*args)
    with patch.object(StoredAutomaticReportSnapshot, "validate") as validate:
        with pytest.raises(PersistenceUnavailableError):
            read(False)
        validate.assert_not_called()
    factory.side_effect = transaction
    with validated_snapshots(image_case) as validate:
        assert read(True).state == "available"
        validate.assert_called_once()


def test_close_and_load_clear_request_witness(image_case: Any) -> None:
    _, args, _, _, _, _, _, config = image_case
    clear, read = MagicMock(), MagicMock()
    read.return_value = SavedImageSnapshot("not_saved")
    reader = SavedImageRead(
        read,
        lambda: NOW,
        owner=args[0],
        report=args[1],
        digest=args[2],
        game=args[3],
        use="web",
        clear_read=clear,
    )
    reader.configuration = config
    reader.close()
    assert reader.configuration is None and not reader.bundle.images
    clear.assert_called_once()
    assert reader.load() == "not_saved"
    assert clear.call_count == 2

from pathlib import Path

from game_market_intel.ingestion import load_sample_inputs, normalize_inputs

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_normalization_assigns_stable_unique_evidence_ids() -> None:
    loaded = load_sample_inputs(SAMPLE_DIR)

    first = normalize_inputs(*loaded)
    second = normalize_inputs(*loaded)

    first_ids = [
        *(item.evidence_id for item in first.competitors),
        *(item.evidence_id for item in first.player_feedback),
    ]
    second_ids = [
        *(item.evidence_id for item in second.competitors),
        *(item.evidence_id for item in second.player_feedback),
    ]
    assert first_ids == second_ids
    assert len(first_ids) == len(set(first_ids))
    assert all(item.startswith(("cmp-", "fb-")) for item in first_ids)


def test_normalization_preserves_source_labels() -> None:
    game, competitors, feedback = load_sample_inputs(SAMPLE_DIR)

    normalized = normalize_inputs(game, competitors, feedback)

    assert normalized.game.source_label == game.source_label
    assert [item.source_label for item in normalized.competitors] == [
        item.source_label for item in competitors
    ]
    assert [item.source_label for item in normalized.player_feedback] == [
        item.source_label for item in feedback
    ]

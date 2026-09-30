"""Previously saved derivative reports retain their exact historical price wording."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.joint_publication import joint_run_metadata
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    validate_prepared_publication,
)

if TYPE_CHECKING:
    import test_joint_game_evidence as joint
    import test_private_selected_product_report as product
    import test_private_source_failures as service
else:
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit import test_private_selected_product_report as product
    from tests.unit import test_private_source_failures as service


def historical_export(kind: str, binding: str) -> dict[str, Any]:
    fixture = product.ProductFixtures(kind, edition=binding == "version")
    admission = service.Admission()
    admission.scope = admission.scope.model_copy(
        update={
            "bindings": tuple(
                b.model_copy(
                    update={
                        "game_type": binding,
                        "edition": "selected_edition"
                        if binding == "version"
                        else "base_game",
                    }
                )
                if b.stream == "igdb"
                else b
                for b in admission.scope.bindings
            )
        }
    )
    result, _, _ = service.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    value = result.model_dump(mode="json")
    current = "ITAD catalog mapping; US / USD / selected Windows product;"
    historic = "ITAD catalog mapping; US / USD / Windows base game;"
    assert value["markdown"].count(current) == 1
    value["markdown"] = value["markdown"].replace(current, historic, 1)
    value["report"]["markdown"] = value["markdown"]
    return value


@pytest.mark.parametrize(
    "kind,binding",
    [
        ("Remake", "remake"),
        ("Remaster", "remaster"),
        ("Port", "port"),
        ("Expanded Game", "expanded_game"),
        ("Standalone Expansion", "standalone_expansion"),
        ("DLC Addon", "dlc"),
        ("Expansion", "expansion"),
        ("Episode", "episode"),
        ("Main Game", "version"),
    ],
)
def test_historical_price_wording_survives_saved_export(
    kind: str, binding: str
) -> None:
    value = historical_export(kind, binding)
    reopened = JointReportExport.model_validate_json(json.dumps(value))
    assert reopened.model_dump(mode="json") == value
    prepared = prepare_automatic_report_publication(
        AutomaticReportHistorySaveRequest(
            operation=reopened.descriptor.operation,
            rendered_markdown=reopened.markdown,
            json_export=reopened,
            run_metadata=joint_run_metadata(reopened),
            operation_metadata=JointOperationMetadata(
                run_id=joint.RUN,
                manifest_id=joint.MANIFEST,
                scope_sha256=reopened.descriptor.scope.sha256,
            ),
            regeneration_descriptor=reopened.descriptor,
        )
    )
    validate_prepared_publication(prepared)
    assert prepared.report_markdown_bytes == value["markdown"].encode("utf-8")
    assert JointReportExport.model_validate_json(prepared.report_json_bytes) == reopened


@pytest.mark.parametrize("mutation", ["outer_only", "extra_text", "wrong_price"])
def test_historical_compatibility_still_rejects_changed_evidence(mutation: str) -> None:
    value = historical_export("Expanded Game", "expanded_game")
    if mutation == "outer_only":
        value["report"]["markdown"] += "\n"
    elif mutation == "extra_text":
        value["markdown"] += "\nUnsupported conclusion."
        value["report"]["markdown"] = value["markdown"]
    else:
        value["pricing"]["offers"][0]["price"]["amount"] = "0.01"
    with pytest.raises(ValueError):
        JointReportExport.model_validate_json(json.dumps(value))

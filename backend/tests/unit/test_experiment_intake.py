"""Dynamic admission is independent of the existing product and trial paths."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection, Engine

from game_market_intel.api import bff_application_resources as resources
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Authorization,
    Declaration,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
    Grant,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql.experiment_registration import require_closed

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_experiment_input import reconstructed_sample
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_experiment_input import reconstructed_sample


def test_inventory_cannot_supply_a_plan_grant_or_external_input() -> None:
    declaration = Declaration.from_custody(reconstructed_sample())
    wire = declaration.model_dump_json().encode()
    assert Declaration.parse(wire) == declaration
    for bad in (
        wire + b" ",
        b'{"version":"experiment-sample-v1",' + wire[1:],
        b'{"sql":"select",' + wire[1:],
        b'{"grant":true,' + wire[1:],
        b'{"model":"other",' + wire[1:],
        b'{"url":"https://example.invalid",' + wire[1:],
        wire.replace(PLAN.encode(), b"0" * 64),
    ):
        with pytest.raises(ValueError):
            Declaration.parse(bad)
    start = datetime.now(UTC)
    registration = Registration(
        registration_id=uuid4(),
        owner=uuid4(),
        declaration=declaration,
        registered_at=start,
        expires_at=start + timedelta(minutes=5),
    )
    grant = Grant(
        grant_id=uuid4(),
        owner=registration.owner,
        spec_sha256=declaration.spec.root,
        plan_sha256=PLAN,
        pricing_sha256=POSTREVIEW_POLICY,
        policy_revision=39,
        budget=MAXIMUM,
        opened=start,
        deadline=registration.expires_at,
        revoked=None,
        closed=None,
    )
    decision = Authorization(
        registration_id=registration.registration_id,
        declaration_sha256=declaration.key,
        grant=grant,
    )
    decision.check(registration, start)
    assert len(set(decision.operations)) == 16
    for change in (
        {"owner": uuid4()},
        {"registration_id": uuid4()},
        {"expires_at": start + timedelta(seconds=10)},
        {"declaration": declaration.model_copy(update={"subject_sha256": "0" * 64})},
    ):
        with pytest.raises(ValueError, match="scope"):
            decision.check(registration.model_copy(update=change), start)
    with pytest.raises(ValueError):
        decision.check(registration, registration.expires_at)


def test_only_positive_absence_evidence_allows_startup() -> None:
    probe = Mock(spec=Connection)
    for value in (False, None, 1):
        probe.scalar.return_value = value
        with pytest.raises(ValueError):
            require_closed(probe)
    probe.scalar.return_value = True
    require_closed(probe)


@pytest.mark.parametrize(
    "profile",
    [
        "gml-security-v124-reading-recovery",
        "gml-security-v125-coverage-editions",
        "gml-security-v126-controlled-pairs",
        "gml-security-v127-source-checkpoints",
        "gml-security-v128-application-lookup",
        "gml-security-v129-provider-turns",
        "gml-security-v130-search-observation",
        "gml-security-v131-product-observation",
        "gml-security-v132-provider-intervals",
        "gml-security-v133-provider-disposition",
        "gml-security-v134-provider-intake",
        "gml-security-v135-study-continuation",
        "gml-security-v136-cited-custody",
        "gml-security-v137-source-review",
        "gml-security-v138-study-transfer",
        "gml-security-v139-acquisition-lease",
        "gml-security-v140-retained-draft",
        "gml-security-v141-draft-recheck",
        "gml-security-v142-review-resume",
        "gml-security-v143-review-revisit",
        "gml-security-v144-inventory-transfer",
        "gml-security-v145-review-transfer",
        "gml-security-v146-key-order",
        "gml-security-v147-scoped-review",
        "gml-security-v148-client-delivery",
        "gml-security-v149-sealed-pair",
    ],
)
def test_closed_receipt_follows_three_matching_admissions(
    profile: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    messages: list[str] = []
    observer = BffResearchObservation(messages.append)
    current = profile == "gml-security-v125-coverage-editions"

    def admit(engine: Engine, category: str) -> str:
        assert not messages
        probe.admit(engine, category)
        return profile

    monkeypatch.setattr(resources, "admit_application_database", admit)
    monkeypatch.setattr(
        resources, "require_policy_configuration", lambda *_a, **_k: True
    )
    monkeypatch.setattr(
        resources, "require_revalidation_configuration", lambda *_: None
    )
    monkeypatch.setattr(resources, "BffResearchObservation", lambda: observer)
    config = load_bff_application_configuration(
        {
            **synthetic_configuration(),
            "GMI_BFF_RESEARCH_MODE": "closed",
            "GMI_BFF_PRODUCT_QUEUE_ENABLED": "false",
        }
    )
    assert config
    app = resources.BffApplicationResources(config, probe.factories())

    async def run() -> None:
        async with app.history():
            assert probe.admissions == 3
            assert app._queue_store is None and app._queue_worker is None

    asyncio.run(run())
    events = [json.loads(m) for m in messages if "fixed-input-boundary-v1" in m]
    assert len(events) == int(current)
    if current:
        row = events[0]
        assert row["catalog"] == profile and row["principals_checked"] == 3
        assert row["sample_registration"] == row["experiment_execution"] == "closed"

    adapters = [json.loads(m) for m in messages if "controlled-pair-boundary-v1" in m]
    assert len(adapters) == int(
        profile
        in {
            "gml-security-v126-controlled-pairs",
            "gml-security-v127-source-checkpoints",
            "gml-security-v128-application-lookup",
            "gml-security-v129-provider-turns",
            "gml-security-v130-search-observation",
            "gml-security-v131-product-observation",
            "gml-security-v132-provider-intervals",
            "gml-security-v133-provider-disposition",
            "gml-security-v134-provider-intake",
            "gml-security-v135-study-continuation",
            "gml-security-v136-cited-custody",
            "gml-security-v137-source-review",
            "gml-security-v138-study-transfer",
            "gml-security-v139-acquisition-lease",
            "gml-security-v140-retained-draft",
            "gml-security-v141-draft-recheck",
            "gml-security-v142-review-resume",
            "gml-security-v143-review-revisit",
            "gml-security-v144-inventory-transfer",
            "gml-security-v145-review-transfer",
            "gml-security-v146-key-order",
            "gml-security-v147-scoped-review",
            "gml-security-v148-client-delivery",
            "gml-security-v149-sealed-pair",
        }
    )
    if adapters:
        assert adapters[0]["adapter"] == "closed"
        assert adapters[0]["principals_checked"] == 3
        assert adapters[0]["catalog"] == profile
        assert "experiment_execution" not in adapters[0]

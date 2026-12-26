"""Synthetic independent audit of a standing identity and its companion runs."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_audit import (
    AuditReceipt,
    AuditUnconfirmed,
    audit,
)
from game_market_intel.api.bff_standing_client_audit import ClientResult
from game_market_intel.api.bff_standing_delivery import challenge_pin
from game_market_intel.api.bff_standing_preparation import STEPS, companion_id
from game_market_intel.api.bff_standing_selection import Selection
from game_market_intel.identity.discovery_recovery import _CAPS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.research_trial import selection_manifest

if TYPE_CHECKING:
    from test_standing_audit import Snapshot
else:
    from tests.unit.test_standing_audit import Snapshot


class SelectedRun:
    def __init__(self) -> None:
        s = self.source = Snapshot(True)
        t = s.target = replace(
            s.target,
            selection=True,
            window=s.target.window.model_copy(update={"uses": ("name", "identity")}),
        )
        d = s.draw
        d.http, d.bytes_reserved = 10, 2_900_992
        s.history[-1].lane = "identity"
        s.history[-1].http = 10
        s.history[-1].bytes_reserved = d.bytes_reserved
        history = s.summary["history"]
        assert isinstance(history, list) and isinstance(history[-1], dict)
        history[-1].update(lane="identity", http=10, bytes=d.bytes_reserved)
        q = GameRead(
            purpose="identity",
            selected_product=True,
            trial=t.trial,
            owner=t.owner,
            slot=0,
            game=405,
            target=405,
            parent=t.parent,
            rights=t.intent,
            until=d.valid_until,
        )
        d.operation = digest(["provider-draw-v1", t.window.pin, str(q.request)])
        d.request = q.request
        d.binding = q.key
        for row in s.calls:
            row.request = row.operation_id = q.request
        projection = digest(["selected", d.operation, q.key])
        s.facts[8].proof = projection
        self.out = Selection(
            t.parent,
            405,
            q.key,
            projection,
            17,
            digest("scope"),
            s.facts[-1].recorded + timedelta(seconds=2),
            d.valid_until,
            10,
        )
        self.extra = []
        for key in STEPS:
            provider, size = _CAPS[key]
            self.extra.append(
                SimpleNamespace(
                    confirmed=True,
                    permit_id=uuid4(),
                    operation_id=companion_id(t.parent, provider),
                    provider=provider,
                    request_key=key,
                    maximum_bytes=size,
                    received_bytes=3,
                    completed=True,
                    response_observed=True,
                    at_us=1_700_000_000_000_001,
                )
            )
        self.manifest = SimpleNamespace(
            revision=self.out.revision,
            scope=self.out.scope,
            verified_at=self.out.verified,
            expires_at=self.out.expires,
        )

    def run(
        self, client: ClientResult | None = None, ack: object = None
    ) -> AuditReceipt:
        s = self.source
        s.c.scalar.side_effect = [True]
        draw, history, facts, calls, companions = (MagicMock() for _ in range(5))
        draw.one.return_value = s.draw
        history.all.return_value = s.history
        facts.all.return_value = s.facts
        calls.all.return_value = s.calls
        companions.all.return_value = self.extra
        manifest = MagicMock()
        manifest.one.return_value = self.manifest
        rows = [draw, history, facts, manifest, companions]
        if client is not None:
            saved = MagicMock()
            saved.one.return_value = ack
            rows.append(saved)
        s.c.execute.side_effect = [*rows, calls]
        return audit(s.c, s.target, summary=s.summary, result=client or self.out)


@pytest.mark.parametrize("n", [0, 1, 3, 6])
def test_identity_exact_parent_receipt_and_distinct_metering(n: int) -> None:
    sample = SelectedRun()
    sample.extra = sample.extra[:n]
    sample.out = replace(sample.out, calls=n + 4)
    receipt = sample.run()
    assert receipt.lane == "identity" and receipt.bound_result
    assert receipt.selection == sample.out.seal
    for invalid in (None, "", "0" * 64, "1" * 63):
        assert not replace(receipt, selection=invalid).bound_result
    assert not replace(receipt, lane="profile").bound_result
    assert receipt.calls == 4 + n and receipt.received == 400 + 3 * n
    assert receipt.reserved == 541696 + sum(i.maximum_bytes for i in sample.extra)
    assert (receipt.charged_http, receipt.charged_bytes) == (10, 2900992)
    c = sample.source.c
    auth = c.execute.call_args_list[3].args[1]
    assert auth["manifest"] == selection_manifest(sample.out.parent)
    assert auth["owner"] == sample.source.target.owner
    assert sample.out.query not in repr(receipt)
    c.commit.assert_not_called()


@pytest.mark.parametrize("n", [0, 1, 3, 6])
@pytest.mark.parametrize(
    "fault",
    [
        None,
        "missing",
        "changed-seal",
        "wrong-lane",
        "swapped",
        "wrong-review",
        "early",
        "expired",
        "later-renewal",
        "new-revision",
        "other-scope",
        "missing-permit",
    ],
)
def test_rebuild_identity_from_commitments_and_client_return(
    n: int, fault: str | None
) -> None:
    sample = SelectedRun()
    sample.extra = sample.extra[:n]
    original = replace(sample.out, calls=4 + n)
    t = sample.source.target
    received = original.verified + timedelta(seconds=1)
    result = ClientResult(original.projection, received)
    pin = challenge_pin(
        t.window.permission,
        t.ordinal,
        t.parent,
        t.observation,
        original.projection,
        original.seal,
        None,
    )
    ack = SimpleNamespace(
        received=digest("client answer"),
        original=original.seal,
        review=None,
        challenge="2" + pin[1:],
        presented=original.verified,
        confirmed=received,
    )
    # The independent process only receives the draw receipt and its timestamp.
    sample.out = replace(original, query=digest("unavailable"))
    if fault is None:
        receipt = sample.run(result, ack)
        assert receipt.bound_result and receipt.selection == original.seal
        assert receipt.client_receipt == digest(
            ["standing-client-receipt-v1", ack.challenge, ack.received]
        )
        assert receipt.calls == n + 4 and receipt.received == 400 + 3 * n
        sample.source.c.commit.assert_not_called()
        return
    if fault == "changed-seal":
        ack.original = digest("another manifest")
    elif fault == "wrong-lane":
        ack.challenge = pin
    elif fault == "swapped":
        ack.challenge = "2" + digest("another task")[1:]
    elif fault == "wrong-review":
        ack.review = digest("review")
    elif fault == "early":
        ack.presented -= timedelta(microseconds=1)
    elif fault == "expired":
        ack.confirmed = original.expires
    elif fault == "later-renewal":
        sample.manifest.expires_at += timedelta(microseconds=1)
    elif fault == "new-revision":
        sample.manifest.revision += 1
    elif fault == "other-scope":
        sample.manifest.scope = digest("new scope")
    elif fault == "missing-permit":
        if n:
            sample.extra.pop()
        else:
            sample.source.calls.pop()
    with pytest.raises(AuditUnconfirmed) as failed:
        sample.run(result, None if fault == "missing" else ack)
    assert failed.value.__context__ is None
    sample.source.c.commit.assert_not_called()


@pytest.mark.parametrize("field", ["game", "revision", "calls"])
def test_identity_legacy_receipt_keeps_exact_integer_types(field: str) -> None:
    class CoercedInt(int):
        pass

    sample = SelectedRun()
    original = sample.out
    if field == "game":
        sample.out = replace(original, game=CoercedInt(original.game))
    elif field == "revision":
        sample.out = replace(original, revision=CoercedInt(original.revision))
    else:
        sample.out = replace(original, calls=CoercedInt(original.calls))
    # JSON and ordinary Python equality cannot detect this substitution.
    assert original == sample.out and original.seal == sample.out.seal
    with pytest.raises(AuditUnconfirmed):
        sample.run()


@pytest.mark.parametrize(
    "issue",
    [
        "manifest",
        "scope",
        "proof",
        "lane",
        "target",
        "count",
        "wrong-parent",
        "extra",
        "late",
        "early",
        "unknown",
        "inflated",
        "mixed",
        "reused",
        "limit",
        "replay",
        "moved",
        "alias",
        "receipt",
    ],
)
def test_no_success_for_unverified_identity_or_related_permit(issue: str) -> None:
    sample = SelectedRun()
    s = sample.source
    row = sample.extra[0]
    if issue == "manifest":
        sample.manifest.revision = 0
    elif issue == "scope":
        sample.out = replace(sample.out, scope="0" * 64)
    elif issue == "proof":
        sample.out = replace(sample.out, projection=digest("other projection"))
    elif issue == "lane":
        s.target = replace(s.target, selection=False)
    elif issue == "target":
        sample.out = replace(sample.out, game=406)
    elif issue == "count":
        sample.out = replace(sample.out, calls=9)
    elif issue == "wrong-parent":
        sample.out = replace(sample.out, parent=uuid4())
    elif issue == "extra":
        sample.extra.append(row)
    elif issue == "late":
        sample.out = replace(sample.out, verified=s.draw.expires)
    elif issue == "early":
        sample.out = replace(sample.out, verified=s.draw.claimed)
    elif issue == "unknown":
        row.confirmed = False
    elif issue == "inflated":
        row.maximum_bytes += 1
    elif issue == "mixed":
        row.operation_id = companion_id(uuid4(), row.provider)
    elif issue == "reused":
        row.permit_id = sample.extra[1].permit_id
    elif issue == "limit":
        row.received_bytes = row.maximum_bytes + 1
    elif issue == "replay":
        sample.extra[-1].request_key = sample.extra[-2].request_key
        sample.extra[-1].maximum_bytes = sample.extra[-2].maximum_bytes
    elif issue == "moved":
        sample.out = replace(sample.out, query=digest("other query"))
    elif issue == "alias":
        row.request_key = "wikidata:alias_search"
        row.maximum_bytes = 131072
    elif issue == "receipt":
        row.response_observed = False
        row.received_bytes = None
    with pytest.raises(AuditUnconfirmed) as failed:
        sample.run()
    assert failed.value.__context__ is None
    assert sample.out.query not in str(failed.value)
    s.c.commit.assert_not_called()

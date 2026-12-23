"""Join the already acquired target quote with the three remaining streams.

Only server-side projections can enter here. No request, cache fallback, new
authorization or model call occurs while sealing or checking the collection.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.research_reports.joint_contract import (
    ACQUISITION_SECONDS,
    REQUEST_CAPS,
    STREAM_SECONDS,
    STREAMS,
    JointDescriptor,
    JointStop,
    SourceOutcome,
    Stream,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    project_joint_source,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import Batch
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
    schedule,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Intake
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.sources.igdb_critic_identity import CriticBoundIgdbProfile
from game_market_intel.sources.itad_prices import LOOKUP_GROUP_SECONDS
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from game_market_intel.sources.joint_transport import JointTransportReceipt

from ..research_reports.quality_pair.experiment_release_consistency import check_profile
from .joint_game_evidence import (
    JointCollectorResources,
    Projection,
    receipt_outcome,
)


def _stream_receipts(trace: Trace) -> dict[Stream, tuple[Attempt, ...]]:
    # The first four calls are the independent identity lookup, outside
    # the root report. ITAD runs before the other three streams.
    by_call = {r.call: r for r in trace.receipts}
    calls = schedule(0)[:16]
    if len(trace.receipts) != len(calls) or set(by_call) != set(calls):
        raise JointStop("dispatch_unknown")
    rows = tuple(by_call[c] for c in calls)
    return {
        "igdb": rows[4:8],
        "steam_store": rows[8:9],
        "steam_reviews": rows[9:13],
        "itad": rows[13:16],
    }


def _observation(
    rows: tuple[Attempt, ...],
    stream: Stream,
    row: JointCollected,
    grant: UUID,
    manifest: UUID,
    at: datetime,
    *,
    mapping: NativePriceBinding | None = None,
    lookup_retry: bool = False,
) -> SourceOutcome:
    expected = REQUEST_CAPS[stream]
    limit: float = STREAM_SECONDS[stream]
    if lookup_retry:
        if (
            stream != "itad"
            or mapping is not None
            or tuple(r.call.stage for r in rows) != ("lookup", "info", "prices")
        ):
            raise JointStop("identity_conflict")
        limit = LOOKUP_GROUP_SECONDS
    if mapping is not None:
        if (
            stream != "itad"
            or mapping.native_identity != "steam"
            or not row.prices
            or row.prices.binding != mapping
            or tuple(r.call.stage for r in rows) != ("info", "prices")
        ):
            raise JointStop("identity_conflict")
        expected -= 1
    count = len(rows)
    if count != expected:
        raise JointStop("dispatch_unknown")
    start = min(r.issued for r in rows)
    observed = [r.observed for r in rows if r.observed is not None]
    if len(observed) != count or not all(r.confirmed for r in rows):
        raise JointStop("dispatch_unknown")
    last = max(observed)
    end = max(last, row.source.retrieved_at)
    if (
        not start <= row.source.retrieved_at <= at
        or not start <= end <= at
        or end - start > timedelta(seconds=limit)
        or not row.facts
        or row.source.stream != stream
    ):
        raise JointStop("internal_contract")
    return receipt_outcome(
        stream,
        "partial_evidence" if row.partial else "substantive_evidence",
        requested=True,
        collected=row,
        manifest=manifest,
        grant=grant,
        started=start,
        ended=end,
        receipt=JointTransportReceipt(
            attempts=count,
            dispatches=count,
            responses=count,
            first_attempt=start,
            last_response=last,
        ),
    )


@dataclass(frozen=True, repr=False)
class Projected:
    """Only approved publication facts and the independently matched cross-ID."""

    row: JointCollected
    steam: int | None
    igdb: int | None


def project(
    intake: Intake, stream: Stream, value: Projection, *, synthetic: bool
) -> Projected:
    scope = intake.manifest.scope
    use = next(u for u in scope.use_versions if u.stream == stream)
    if not (use.storage and use.display and use.export):
        raise JointStop("use_policy")
    steam = igdb = None
    if stream == "igdb":
        if not isinstance(value, CriticBoundIgdbProfile):
            raise JointStop("identity_conflict")
        steam = value.steam_app_id
        igdb = value.source_game_id
        if (
            steam != intake.target.steam
            or str(igdb) != scope.research_object.canonical_source_id
        ):
            raise JointStop("identity_conflict")
        check_profile(intake, value.structured_projection, value.release_assessment)
    row = project_joint_source(scope, stream, value, use, synthetic=synthetic)
    return Projected(row, steam, igdb)


def capture(
    intake: Intake,
    batch: Batch,
    trace: Trace,
    resources: JointCollectorResources,
    values: Mapping[Stream, Projection | Projected],
    grants: dict[Stream, UUID],
    *,
    expected_intake: str,
    expected_batch: str,
    expected_trace: str,
    run: UUID,
    at: datetime,
) -> Collection:
    """Consume one set of typed observations from the controlled source service."""
    batch.validate_caps()
    identity = intake.manifest
    identity.require_current(at)
    scope = identity.scope
    requested = set(scope.requested_streams)
    uses = {u.stream: u for u in scope.use_versions}
    groups = _stream_receipts(trace)
    if (
        batch.key != expected_batch
        or intake.historical_release
        or trace.key != expected_trace
        or not batch.opens <= at < batch.closes
        or at - min(r.issued for r in trace.receipts)
        > timedelta(seconds=ACQUISITION_SECONDS)
        or set(values) != requested
        or set(groups) != requested
        or set(grants) != requested
        or set(uses) != requested
        or not requested <= set(resources.configured_streams)
        or not all(g.int for g in grants.values())
        or any(
            not (u.storage and u.display and u.export)
            or u.retention_until is not None
            and u.retention_until <= batch.closes
            for u in uses.values()
        )
    ):
        raise JointStop("use_policy")
    if not isinstance(values["itad"], ItadSnapshot):
        raise JointStop("identity_conflict")
    rows: list[JointCollected] = []
    outcomes: list[SourceOutcome] = []
    for stream in STREAMS:
        if stream not in requested:
            outcomes.append(
                receipt_outcome(
                    stream,
                    "not_requested",
                    requested=False,
                    manifest=identity.manifest_id,
                )
            )
            continue
        value = values[stream]
        piece = (
            value
            if isinstance(value, Projected)
            else project(intake, stream, value, synthetic=resources.synthetic)
        )
        if stream == "igdb" and (
            piece.steam != intake.target.steam
            or str(piece.igdb) != scope.research_object.canonical_source_id
        ):
            raise JointStop("identity_conflict")
        row = piece.row
        rows.append(row)
        outcomes.append(
            _observation(
                groups[stream], stream, row, grants[stream], identity.manifest_id, at
            )
        )
    if not all(r.has_substantive_evidence for r in rows):
        raise JointStop("internal_contract")
    data = Collection(
        version="paired-collection-v1",
        owner=batch.owner,
        study=batch.rules.study,
        sample=intake.target.sample,
        run=run,
        generated=at,
        descriptor=JointDescriptor(scope=scope),
        outcomes=tuple(outcomes),
        sources=tuple(PublicationSource.capture(r) for r in rows),
        eligible=tuple(f for r in rows for f in r.facts if f.model_eligible),
        evidence=expected_trace,
    )
    intake.check(batch, data, trace, expected=expected_intake, at=at)
    if resources.synthetic:
        data.resolve(expected=data.key, deadline=batch.closes, synthetic=True)
    else:
        batch.verify_collection(
            data, expected=expected_batch, collection_key=data.key, at=at
        )
    return data

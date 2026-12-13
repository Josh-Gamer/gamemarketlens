"""Independent control arm. Consume actual five-stage packets, never candidate text."""

from __future__ import annotations

from hashlib import sha256
from uuid import UUID

from game_market_intel.publication.study_reading import project_reading

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import fingerprint
from .claim_graph import Link
from .content import Row
from .core import Answer
from .editions import LOCALE
from .experiment_input import Prepared, reconstruct
from .experiment_protocol import Spec
from .experiment_stream import Inputs, Strategy
from .material import Material
from .workflow import process


def pair_inputs(
    fixed: Material,
    common: tuple[Answer, Answer, Answer],
    controls: tuple[Answer, Answer, Answer, Answer],
    links: tuple[Link, ...],
    study: UUID,
    sample: UUID,
) -> Inputs:
    prepared = reconstruct(fixed, common)
    editions: Row = {}
    flow = process(
        fixed.seed, fixed.captured, fixed.now, fixed.protocol, editions=editions
    )
    replies = (*common, *controls)
    ids = {a.response_id for a in replies if a.response_id}
    if len(ids) != 7:
        raise ValueError("Control needs independent observations.")
    try:
        ask = next(flow)
        for i, ans in enumerate(replies, 1):
            if ask.ordinal != i or ask.packet.fingerprint != ans.request_hash:
                raise ValueError("Control request differs.")
            ask = flow.send(ans)
        # Stop at the existing workflow's first candidate request.
        if ask.ordinal != 8 or ask.evidence != prepared.packet or editions["candidate"]:
            raise ValueError("Unequal paired evidence or upstream lineage.")
    finally:
        flow.close()
    return assemble(prepared, common, controls, editions, links, study, sample)


def assemble(
    prepared: Prepared,
    common: tuple[Answer, Answer, Answer],
    controls: tuple[Answer, Answer, Answer, Answer],
    editions: Row,
    links: tuple[Link, ...],
    study: UUID,
    sample: UUID,
) -> Inputs:
    """Project only the independent control made by the verified workflow."""
    replies = (*common, *controls)
    if (
        len({a.response_id for a in replies if a.response_id}) != 7
        or editions["candidate"]
    ):
        raise ValueError("Control needs independent observations.")
    graph = prepared.compile(links)
    pins = [
        digest([i, a.request_hash, a.response_id, fingerprint(a.value)])
        for i, a in enumerate(replies, 1)
    ]
    if tuple(pins[:3]) != prepared.pins:
        raise ValueError("Unequal upstream receipts.")
    original = sha256(prepared.canonical).hexdigest()
    packet = prepared.packet
    evidence = packet["evidence"]
    units = {u["unit_id"]: u for u in packet["units"]}
    control_root = digest(["control-v1", original, digest(evidence), pins])
    rows = []
    for lang in LOCALE:
        reading = project_reading(
            prepared.original,
            original,
            "baseline",
            lang,
            editions,
            {},
            units,
            evidence,
            study_root=control_root,
        )
        if not reading.sections or any(e.key not in evidence for e in reading.evidence):
            raise ValueError("Control outside the evidence intersection.")
        rows.append(reading)
    en, cn, tw = rows
    keys = [digest(x.model_dump(mode="json")) for x in rows]
    spec = Spec(
        protocol="fixed-input-v1",
        executor="restricted-execution-v1",
        workflow="claim-editions-v1",
        study=study,
        sample=sample,
        report_id=prepared.original.report.report_id,
        original_sha256=original,
        evidence_sha256=digest(evidence),
        graph_sha256=graph.sha256,
        upstream=prepared.pins,
        baseline=(keys[0], keys[1], keys[2]),
    )
    strategy = Strategy(draft=common[2].value, bundle=prepared.bundle, now=prepared.now)
    return Inputs(
        spec=spec,
        canonical=prepared.canonical,
        packet=packet,
        links=links,
        baseline=(en, cn, tw),
        strategy=strategy,
        lineage=digest(
            [
                spec.root,
                "control-v1",
                "claim-editions-v1",
                digest(strategy.model_dump(mode="json")),
            ]
        ),
    )

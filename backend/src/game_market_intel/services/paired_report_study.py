"""Execute only the next attributable node of the one matched study."""

from __future__ import annotations

import json
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from threading import Lock
from typing import Any, Protocol, cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
    _no_nonfinite,
    _unique_object,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import JointResultInvalid
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.quality_pair.core import MODEL, Answer
from game_market_intel.research_reports.quality_pair.graph import NODES, OUTPUT, Node
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import Awaiting, process
from game_market_intel.services.quality_study import _submit
from game_market_intel.storage.postgresql.paired_report_ledger import (
    History,
    PairedReportLedger,
)

type ReportData = dict[str, Any]
type Flow = Generator[Awaiting, Answer, tuple[ReportData, ReportData]]


class TrialTransaction(Protocol):
    @property
    def paired_report(self) -> PairedReportLedger: ...
    def commit(self) -> None: ...


def binding(node: Node, request: str) -> ModelRequestBinding:
    return ModelRequestBinding(
        operation_id=node.operation,
        stage="synthesis",
        model=MODEL,
        request_sha256=request,
    )


def answer_text(raw: object) -> ReportData:
    if not isinstance(raw, dict) or raw.get("status") != "completed":
        raise ValueError("No completed sample.")
    output = raw.get("output")
    if not isinstance(output, list) or not all(
        isinstance(x, dict) and x.get("type") in {"message", "reasoning"}
        for x in output
    ):
        raise ValueError("Unexpected paired trial output.")
    messages = [x for x in output if x["type"] == "message"]
    if len(messages) != 1 or messages[0].get("status") != "completed":
        raise ValueError("No complete response message.")
    content = messages[0].get("content")
    if (
        not isinstance(content, list)
        or len(content) != 1
        or not isinstance(content[0], dict)
        or content[0].get("type") != "output_text"
    ):
        raise ValueError("Missing structured output.")
    value = content[0].get("text")
    if not isinstance(value, str) or len(value.encode("utf8")) > 1048576:
        raise ValueError("Study response exceeds its bound.")
    answer = json.loads(
        value, object_pairs_hook=_unique_object, parse_constant=_no_nonfinite
    )
    if not isinstance(answer, dict):
        raise ValueError("Invalid structured output.")
    return answer


def outcome(current: Awaiting, upcoming: Awaiting | None) -> str:
    if upcoming is not None:
        node = NODES[upcoming.ordinal - 1]
        if node.gate == current.ordinal and node.trigger in ("revise", "patched"):
            return node.trigger
    return "usable"


def advance(
    flow: Flow, request: Awaiting, a: Answer
) -> tuple[str, Awaiting | None, dict[str, Any]]:
    try:
        following = flow.send(a)
    except StopIteration as done:
        editions, proof = done.value
        return "usable", None, dict(editions=editions, review=proof)
    # Any branch change comes from the checked provider decision.
    return outcome(request, following), following, {}


class PairedReportStudy:
    def __init__(
        self,
        factory: Callable[[UUID], AbstractContextManager[TrialTransaction]],
        client_factory: Callable[[], OpenAIClient],
    ) -> None:
        self.factory = factory
        self.client_factory = client_factory
        # One fixed synthetic study. A process restart falls back to the original
        # response ID.
        self._lock = Lock()
        self._answers: dict[tuple[UUID, str, str], Answer] = {}

    def run(
        self,
        owner: UUID,
        ordinal: int,
        ticket: UUID | None,
        authorize: Callable[[], None],
    ) -> ReportData:
        if not 1 <= ordinal <= len(NODES):
            raise ValueError("Unknown study node.")
        node = NODES[ordinal - 1]
        authorize()
        with self.factory(owner) as tx:
            history = tx.paired_report.history(node)
            policy = tx.paired_report.policy()
        if history.owner != owner:
            raise ValueError("Different study owner.")
        if history.deadline <= datetime.now(UTC) or (
            history.stopped and (not history.response_bound or ticket is not None)
        ):
            with self._lock:
                self._answers.clear()
            return {
                "state": "closed",
                "ordinal": ordinal,
                "operation": str(node.operation),
            }
        client = cast(OpenAI, self.client_factory())
        try:
            lookup = OpenAIResponseLookup(client)
            editions: ReportData = {}
            flow, req = self._restore(history, lookup, authorize, editions)
            if req.ordinal != ordinal:
                raise ValueError("Wrong graph transition.")
            p = req.packet
            cost = ResearchCostPolicy.model_validate(
                {**policy.model_dump(), "synthesis_output": OUTPUT[node.role]}
            )
            if cost.reserve("synthesis") != node.reserve:
                raise ValueError("Paired reservation schedule differs.")
            meta = dict(
                gml_operation_id=str(node.operation),
                gml_stage="synthesis",
                gml_request_sha256=p.fingerprint,
            )
            wire = {**p.wire, "metadata": meta}
            cost.check_request("synthesis", wire)
            authorize()
            with self.factory(owner) as tx:
                claim = tx.paired_report.reserve(
                    node, p.fingerprint, history.lineage, None
                )
                tx.commit()
            common = dict(
                ordinal=ordinal,
                operation=str(node.operation),
                request_sha256=p.fingerprint,
            )
            if claim.deadline != history.deadline:
                raise ValueError("Study deadline changed.")
            if claim.state == "reserved" and ticket is not None:
                authorize()
                with self.factory(owner) as tx:
                    permit = tx.paired_report.reserve(
                        node, p.fingerprint, history.lineage, ticket
                    )
                    tx.commit()
                if permit.state != "dispatch":
                    return {**common, "state": permit.state}
                remaining = (claim.deadline - datetime.now(UTC)).total_seconds()
                if remaining <= 0:
                    return {**common, "state": "unknown_dispatch"}
                raw = _submit(client, wire, min(30.0, remaining), node.operation)
            elif claim.state in {"settled", "bound"} and claim.response_id is not None:
                raw = self._retrieve(
                    lookup, node, claim.response_id, history, authorize
                )
            else:
                return {**common, "state": claim.state}
            obs = bound_observation(
                binding(node, p.fingerprint), raw, response_id=claim.response_id
            )
            if not isinstance(raw, dict) or obs is None:
                return {**common, "state": "unattributed_response"}
            with self.factory(owner) as tx:
                tx.paired_report.finish(obs, None, None, None)
                tx.commit()
            if not obs.terminal:
                return {**common, "state": "bound", "provider_status": obs.status}
            amount = cost.usage_cost("synthesis", raw)
            if amount is None:
                return {
                    **common,
                    "state": "usage_unknown",
                    "provider_status": obs.status,
                }
            result: ReportData = {}
            checked: Answer | None
            try:
                checked = Answer(p.fingerprint, obs.response_id, answer_text(raw))
                verdict, nxt, result = advance(flow, req, checked)
                parsed = canonical_sha256(checked.value)
            except (
                ValueError,
                TypeError,
                KeyError,
                ProviderExecutionError,
                ResponseLookupInvalid,
                JointResultInvalid,
            ):
                checked = None
                result = {"partial_editions": editions}
                verdict, nxt = "invalid", None
                parsed = canonical_sha256([obs.status, obs.response_sha256, "unusable"])
            with self.factory(owner) as tx:
                tx.paired_report.finish(
                    obs,
                    {k: raw[k] for k in ("model", "service_tier", "usage")},
                    verdict,
                    parsed,
                )
                tx.commit()
            if checked is not None:
                with self._lock:
                    self._answers[node.operation, obs.response_id, parsed] = checked
            authorize()
            return {
                **common,
                **result,
                "state": "settled",
                "verdict": verdict,
                "response_sha256": obs.response_sha256,
                "parsed_sha256": parsed,
                "actual_nano_usd": amount,
                "provider_status": obs.status,
                "next_ordinal": nxt.ordinal if nxt else None,
            }
        finally:
            client.close()

    def _retrieve(
        self,
        lookup: OpenAIResponseLookup,
        node: Node,
        rid: str,
        history: History,
        authorize: Callable[[], None],
    ) -> object:
        authorize()
        remaining = (history.deadline - datetime.now(UTC)).total_seconds()
        if remaining <= 0:
            raise ValueError("Study expired.")
        return lookup.retrieve(
            rid,
            f"gml-recovery-{node.operation}",
            min(remaining, float(RECOVERY_HTTP_SECONDS)),
        )

    def _restore(
        self,
        history: History,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
    ) -> tuple[Flow, Awaiting]:
        fixed = material()
        flow = process(
            fixed.seed, fixed.captured, fixed.now, fixed.protocol, editions=editions
        )
        pending: Awaiting | None = next(flow)
        for row in history.parents:
            node = NODES[row.ordinal - 1]
            if (
                row.verdict == "invalid"
                or node.operation != row.operation
                or pending is None
                or row.ordinal != pending.ordinal
                or row.request != pending.packet.fingerprint
            ):
                raise ValueError("Study predecessor differs.")
            key = (node.operation, row.response, row.parsed)
            with self._lock:
                answer = self._answers.get(key)
            if answer is None:
                raw = self._retrieve(lookup, node, row.response, history, authorize)
                observed = bound_observation(
                    binding(node, row.request), raw, response_id=row.response
                )
                if observed is None or observed.response_sha256 != row.observation:
                    raise ValueError("Study receipt differs.")
                answer = Answer(row.request, row.response, answer_text(raw))
                if canonical_sha256(answer.value) != row.parsed:
                    raise ValueError("Saved parsed study output differs.")
                with self._lock:
                    self._answers[key] = answer
            decision, pending, _ = advance(flow, pending, answer)
            if decision != row.verdict:
                raise ValueError("Previously settled transition changed.")
        if pending is None:
            raise ValueError("Study finished.")
        return flow, pending

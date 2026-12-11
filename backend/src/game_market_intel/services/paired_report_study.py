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
from game_market_intel.research_reports.quality_pair.graph import NODES, Node
from game_market_intel.research_reports.quality_pair.language_final import (
    UnusableLanguageFinal,
)
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import Awaiting, process
from game_market_intel.services.quality_study import _submit
from game_market_intel.storage.postgresql.paired_report_ledger import (
    History,
    PairedReportLedger,
    Parent,
)

type ReportData = dict[str, Any]
type Flow = Generator[Awaiting, Answer, tuple[ReportData, ReportData]]


class TrialTransaction(Protocol):
    @property
    def paired_report(self) -> PairedReportLedger: ...
    @property
    def paired_followup(self) -> PairedReportLedger: ...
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
    flow: Flow, request: Awaiting, a: Answer, *, followup: bool = False
) -> tuple[str, Awaiting | None, dict[str, Any]]:
    try:
        following = flow.send(a)
    except StopIteration as done:
        editions, proof = done.value
        return "usable", None, dict(editions=editions, review=proof)
    # Any branch change comes from the checked provider decision.
    return ("usable" if followup else outcome(request, following)), following, {}


class PairedReportStudy:
    nodes: tuple[Node, ...] = NODES
    followup = False

    @staticmethod
    def ledger(tx: TrialTransaction) -> PairedReportLedger:
        return tx.paired_report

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
        self._answers: dict[tuple[UUID, str, str, str], Answer] = {}

    def node_for(self, ordinal: int) -> Node:
        for node in self.nodes:
            if node.ordinal == ordinal:
                return node
        raise ValueError("Unknown study node.")

    def run(
        self,
        owner: UUID,
        ordinal: int,
        ticket: UUID | None,
        authorize: Callable[[], None],
    ) -> ReportData:
        return self._run(owner, ordinal, ticket, authorize, {})

    def _run(
        self,
        owner: UUID,
        ordinal: int,
        ticket: UUID | None,
        authorize: Callable[[], None],
        editions: ReportData,
    ) -> ReportData:
        node = self.node_for(ordinal)
        authorize()
        with self.factory(owner) as tx:
            ledger = self.ledger(tx)
            history = ledger.history(node)
            policy = ledger.policy_for_node(node)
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
            flow, req = self._restore(node, history, lookup, authorize, editions)
            if req.ordinal != ordinal:
                raise ValueError("Wrong graph transition.")
            p = req.packet
            cost = ResearchCostPolicy.model_validate(
                {**policy.model_dump(), "synthesis_output": node.output_cap}
            )
            if (
                p.wire["max_output_tokens"] != node.output_cap
                or cost.reserve("synthesis") != node.reserve
            ):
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
                claim = self.ledger(tx).reserve(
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
                    permit = self.ledger(tx).reserve(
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
                    lookup, node, claim.response_id, history.deadline, authorize
                )
            else:
                return {**common, "state": claim.state}
            obs = bound_observation(
                binding(node, p.fingerprint), raw, response_id=claim.response_id
            )
            if not isinstance(raw, dict) or obs is None:
                return {**common, "state": "unattributed_response"}
            with self.factory(owner) as tx:
                self.ledger(tx).finish(obs, None, None, None)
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
                verdict, nxt, result = advance(
                    flow, req, checked, followup=self.followup
                )
                if (
                    self.followup
                    and ordinal >= 60
                    and node.role == "final_review"
                    and nxt is not None
                ):
                    result = {
                        "language_final": editions["review_progress"]["final"][
                            node.language
                        ],
                        "published": editions["candidate"][node.language],
                    }
                parsed = canonical_sha256(checked.value)
            except (
                ValueError,
                TypeError,
                KeyError,
                ProviderExecutionError,
                ResponseLookupInvalid,
                JointResultInvalid,
            ) as error:
                checked = None
                if isinstance(error, UnusableLanguageFinal):
                    editions["review_progress"]["final"][node.language] = {
                        "decisions": error.checked,
                        "invalid": error.errors,
                    }
                result = {"partial_editions": editions}
                verdict, nxt = "invalid", None
                parsed = canonical_sha256([obs.status, obs.response_sha256, "unusable"])
            with self.factory(owner) as tx:
                self.ledger(tx).finish(
                    obs,
                    {k: raw[k] for k in ("model", "service_tier", "usage")},
                    verdict,
                    parsed,
                    nxt.ordinal if self.followup and nxt else None,
                )
                tx.commit()
            if checked is not None and not (self.followup and node.ordinal >= 11):
                with self._lock:
                    self._answers[
                        node.operation, obs.response_id, obs.response_sha256, parsed
                    ] = checked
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
        deadline: datetime,
        authorize: Callable[[], None],
    ) -> object:
        authorize()
        remaining = (deadline - datetime.now(UTC)).total_seconds()
        if remaining <= 0:
            raise ValueError("Study expired.")
        return lookup.retrieve(
            rid,
            f"gml-recovery-{node.operation}",
            min(remaining, float(RECOVERY_HTTP_SECONDS)),
        )

    def initial_flow(
        self,
        owner: UUID,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
        *,
        ordinal: int = 1,
    ) -> Flow:
        fixed = material()
        return process(
            fixed.seed, fixed.captured, fixed.now, fixed.protocol, editions=editions
        )

    def receipt_answer(
        self,
        node: Node,
        row: Parent,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
    ) -> Answer:
        if row.operation != node.operation:
            raise ValueError("Mismatched predecessor operation.")
        key = (node.operation, row.response, row.observation, row.parsed)
        with self._lock:
            cached = self._answers.get(key)
        if cached is not None:
            return cached
        raw = self._retrieve(lookup, node, row.response, deadline, authorize)
        observed = bound_observation(
            binding(node, row.request), raw, response_id=row.response
        )
        if observed is None or observed.response_sha256 != row.observation:
            raise ValueError("Study receipt differs.")
        answer = Answer(row.request, row.response, answer_text(raw))
        parsed = canonical_sha256(
            [observed.status, observed.response_sha256, "unusable"]
            if row.verdict == "invalid"
            else answer.value
        )
        if parsed != row.parsed:
            raise ValueError("Saved parsed study output differs.")
        if not (self.followup and node.ordinal >= 11):
            with self._lock:
                self._answers[key] = answer
        return answer

    def _restore(
        self,
        node: Node,
        history: History,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
        editions: ReportData,
    ) -> tuple[Flow, Awaiting]:
        flow = self.initial_flow(
            history.owner,
            history.deadline,
            lookup,
            authorize,
            editions,
            ordinal=node.ordinal,
        )
        return self.replay_parents(flow, history, history.deadline, lookup, authorize)

    def replay_parents(
        self,
        flow: Flow,
        history: History,
        deadline: datetime,
        lookup: OpenAIResponseLookup,
        authorize: Callable[[], None],
    ) -> tuple[Flow, Awaiting]:
        """Rebuild a generator exclusively from its bound, settled predecessors."""
        try:
            pending: Awaiting | None = next(flow)
            for row in history.parents:
                node = self.node_for(row.ordinal)
                if (
                    row.verdict == "invalid"
                    or node.operation != row.operation
                    or pending is None
                    or row.ordinal != pending.ordinal
                    or row.request != pending.packet.fingerprint
                ):
                    raise ValueError("Study predecessor differs.")
                answer = self.receipt_answer(node, row, deadline, lookup, authorize)
                decision, pending, _ = advance(
                    flow, pending, answer, followup=self.followup
                )
                if decision != row.verdict or (
                    self.followup
                    and row.next_ordinal != (pending.ordinal if pending else None)
                ):
                    raise ValueError("Previously settled transition changed.")
            if pending is None:
                raise ValueError("Study finished.")
            return flow, pending
        except BaseException:
            flow.close()
            raise

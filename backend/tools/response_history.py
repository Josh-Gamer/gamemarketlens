"""One server-pinned archived observation. No dispatch, replay, or secret output."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import certifi
import httpx
from pydantic import BaseModel

from game_market_intel.research_reports.automatic_model_lookup import (
    read_bounded_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
    RECOVERY_RESPONSE_BYTES,
)
from game_market_intel.research_reports.joint_synthesis import (
    EXTRACTION_INSTRUCTIONS,
    SYNTHESIS_INSTRUCTIONS,
    _bound_extraction,
    _bound_synthesis,
)
from game_market_intel.research_reports.joint_translation import JointTranslationContent
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.research_reports.quality_pair.core import wire
from game_market_intel.research_reports.quality_pair.coverage_manifest import SAMPLES
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.services.experiment_archive import Settled
from game_market_intel.services.paired_report_study import answer_text
from tools.database_archive import BATCH
from tools.database_diagnostics import Denied, Role
from tools.database_plan import Purpose, Scope, _unique, checksum, digest
from tools.database_readback import CONTRACT, REVISION
from tools.database_resolution import ResolutionChannel
from tools.database_session import Permit, Reason, Target
from tools.history_binding import _binding
from tools.project_credentials import Api, _use

_HOST = "https://api.openai.com/v1/responses/"


@dataclass(frozen=True, repr=False)
class HistoryPlan:
    """Independent, two-GET approval for an archived binding."""

    owner: Scope
    purpose: str
    subject: int
    ordinal: int
    edition: str | None
    observation: str
    approval: str
    prior_requests: int
    aggregate_limit: int

    @property
    def key(self) -> str:
        return digest(
            [
                "original-project-responses-read/v1",
                self.owner.key,
                self.purpose,
                self.subject,
                self.ordinal,
                self.edition,
                self.observation,
                self.approval,
                self.prior_requests,
                self.aggregate_limit,
            ]
        )

    def check(self, target: Target, pin: str) -> None:
        self.owner.check(target, Role.OWNER, Purpose.ORIGIN, self.owner.valid_until)
        if (
            self.key != pin
            or self.owner.environment != "neon-production"
            or self.owner.goal != "GameMarketLens/Goal-3"
            or self.owner.batch_sha256 != BATCH
            or (self.owner.revision, self.owner.contract) != (REVISION, CONTRACT)
            or self.purpose not in ("history", "supplement")
            or not checksum(self.approval)
            or not checksum(self.observation)
            or self.approval
            in (
                self.owner.safety_receipt,
                self.owner.fee_receipt,
                self.owner.mapping_receipt,
            )
            or type(self.subject) is not int
            or not 1 <= self.subject <= len(SAMPLES)
            or type(self.ordinal) is not int
            or not 1 <= self.ordinal <= 7
            or type(self.prior_requests) is not int
            or type(self.aggregate_limit) is not int
            or self.prior_requests < 0
            or self.aggregate_limit != self.prior_requests + 2
            or self.aggregate_limit > 28
        ):
            raise Denied
        if self.ordinal >= 5:
            fixed = SAMPLES[self.subject - 1].translations[self.ordinal - 5]
            if (
                not self.edition
                or not checksum(self.edition)
                or (self.purpose == "history" and self.edition != fixed)
            ):
                raise Denied
        elif self.edition is not None:
            raise Denied


def _verify(row: Settled, ordinal: int, body: object, items: object) -> str:
    if (
        not isinstance(items, dict)
        or not isinstance(body, dict)
        or items["object"] != "list"
        or items["has_more"] is not False
    ):
        raise Denied
    messages = items["data"]
    if not isinstance(messages, list) or len(messages) != 1:
        raise Denied
    m = messages[0]
    if m["type"] != "message" or m["role"] != "user" or len(m["content"]) != 1:
        raise Denied
    part = m["content"][0]
    prompt = body["instructions"]
    if (
        part["type"] != "input_text"
        or not isinstance(part["text"], str)
        or not isinstance(prompt, str)
    ):
        raise Denied
    text = part["text"]
    schema: type[BaseModel]
    if ordinal < 3:
        if prompt != (
            EXTRACTION_INSTRUCTIONS if ordinal == 1 else SYNTHESIS_INSTRUCTIONS
        ):
            raise Denied
        payload = json.loads(text, object_pairs_hook=_unique)
        ids = tuple(
            f["fact_id"] for f in payload["facts" if ordinal == 1 else "candidates"]
        )
        if (
            not 0 < len(ids) <= 2048
            or len(ids) != len(set(ids))
            or not all(re.fullmatch("fact-[0-9a-f]{12}", key) for key in ids)
        ):
            raise Denied
        if ordinal == 1:
            critics = {k: tuple(v) for k, v in payload["critic_candidates"].items()}
            if critics.keys() != {"high", "low"} or not all(
                set(v) <= set(ids) for v in critics.values()
            ):
                raise Denied
            schema = _bound_extraction(ids, critics)
        else:
            schema = _bound_synthesis(ids)
    elif ordinal == 3:
        schema = DraftSynthesis
    elif ordinal == 4:
        schema = DraftReview
    else:
        schema = JointTranslationContent
    binding = row.remote.binding
    packet = wire(prompt, text, schema, row.policy.output_limit(binding.stage))
    row.policy.check_request(binding.stage, packet.wire)
    if packet.fingerprint != binding.request_sha256:
        raise Denied
    value = answer_text(body)
    packet.validate(value)
    return digest(
        [ordinal, binding.request_sha256, row.remote.response_id, fingerprint(value)]
    )


async def _get(client: httpx.AsyncClient, reference: str, *, inputs: bool) -> object:
    suffix = "/input_items?order=asc&limit=10" if inputs else "?stream=false"
    until = time.monotonic() + RECOVERY_HTTP_SECONDS
    async with asyncio.timeout(RECOVERY_HTTP_SECONDS):
        async with client.stream(
            "GET",
            _HOST + reference + suffix,
            headers={"X-Client-Request-Id": "gml-recovery-" + str(uuid4())},
        ) as res:
            if (
                res.status_code != 200
                or res.headers.get("content-type", "").split(";")[0].strip()
                != "application/json"
                or res.headers.get("content-encoding", "identity") != "identity"
            ):
                raise Denied
            chunks = []
            size = 0
            async for chunk in res.aiter_bytes(chunk_size=16384):
                size += len(chunk)
                if size > RECOVERY_RESPONSE_BYTES:
                    raise Denied
                chunks.append(chunk)
            return read_bounded_response(chunks, until)


class HistoryAudit:
    """The trusted operator supplies the independent approval pin."""

    def __init__(
        self, target: Target, plan: HistoryPlan, approved_pin: str, directory: Path
    ):
        plan.check(target, approved_pin)
        if (
            not directory.is_absolute()
            or not directory.is_dir()
            or directory.is_symlink()
            or directory.is_junction()
            or any(k.startswith("PG") or k == "SSLKEYLOGFILE" for k in os.environ)
        ):
            raise Denied
        self._target = target
        self.resolution = ResolutionChannel(series=ResolutionChannel.current())
        self._plan = plan
        self._pin = approved_pin
        self._pid = os.getpid()
        self._revoked = False
        self._used = False
        self._until = plan.owner.valid_until
        self._end = time.monotonic() + (self._until - datetime.now(UTC)).total_seconds()
        self._journal = directory / (
            digest([plan.approval, plan.observation]) + ".responses.jsonl"
        )

    def revoke(self) -> None:
        self._revoked = True

    def _check(self) -> None:
        if (
            self._revoked
            or self._pid != os.getpid()
            or time.monotonic() >= self._end
            or any(
                logging.getLogger(n).isEnabledFor(logging.INFO)
                for n in (
                    "httpx",
                    "httpcore",
                    "httpcore.connection",
                    "httpcore.http11",
                    "httpcore.proxy",
                )
            )
            or any(k.startswith("PG") or k == "SSLKEYLOGFILE" for k in os.environ)
        ):
            raise Denied
        self._plan.check(self._target, self._pin)

    async def run(self, wait: int = 15, reason: Reason = Reason.DEFAULT) -> str:
        """Always consume the permit before use. Failures never release it."""
        self._check()
        if self._used:
            raise Denied
        self._used = True
        operation = Permit(
            self._target,
            Role.OWNER,
            min(self._until, datetime.now(UTC) + timedelta(seconds=100)),
            wait,
            reason,
        )
        with self._journal.open("xb", buffering=0) as stream:
            ticket = uuid4().hex

            def audit(stage: str, seal: str | None = None) -> None:
                utc = datetime.now(UTC).isoformat()
                data = (
                    json.dumps(
                        dict(
                            plan=self._pin,
                            ticket=ticket,
                            stage=stage,
                            utc=utc,
                            seal=seal,
                        )
                    )
                    + "\n"
                ).encode()
                if stream.write(data) != len(data):
                    raise Denied
                os.fsync(stream.fileno())

            p = self._plan
            try:
                audit("owner")
                row = await _binding(
                    operation,
                    p.subject,
                    p.ordinal,
                    p.edition,
                    p.observation,
                    self._check,
                    self.resolution,
                )
                ref = row.remote.response_id
                if (
                    operation.remaining() <= 0
                    or digest(row.model_dump(mode="json")) != p.observation
                    or not re.fullmatch(r"resp_[A-Za-z0-9_-]{1,160}", ref)
                ):
                    raise Denied
                audit("bound")
                tls = ssl.create_default_context(cafile=certifi.where())
                if (
                    not tls.check_hostname
                    or tls.verify_mode != ssl.CERT_REQUIRED
                    or tls.keylog_filename
                ):
                    raise Denied
                result = None
                body: object = None
                for inputs in (False, True):
                    self._check()
                    now = datetime.now(UTC)
                    if (
                        min(
                            (self._until - now).total_seconds(),
                            self._end - time.monotonic(),
                        )
                        <= RECOVERY_HTTP_SECONDS
                    ):
                        raise Denied
                    with _use(self._target, Api.HISTORY) as key:
                        transport = httpx.AsyncHTTPTransport(
                            verify=tls, retries=0, trust_env=False
                        )
                        async with httpx.AsyncClient(
                            transport=transport,
                            timeout=5.0,
                            trust_env=False,
                            follow_redirects=False,
                            headers={
                                "Authorization": "Bearer " + key.decode("ascii"),
                                "Accept-Encoding": "identity",
                                "Accept": "application/json",
                            },
                        ) as client:
                            self._check()
                            audit("input" if inputs else "reply")
                            data = await _get(client, ref, inputs=inputs)
                    self._check()
                    if not inputs:
                        binding = row.remote.binding
                        if (
                            bound_observation(binding, data, response_id=ref)
                            != row.remote
                            or row.policy.usage_cost(binding.stage, data) != row.nano
                        ):
                            raise Denied
                        body = data
                    else:
                        result = _verify(row, p.ordinal, body, data)
                self._check()
                if result is None:
                    raise Denied
                audit("verified", result)
                return result
            except (Exception, asyncio.CancelledError) as exc:
                outcome = (
                    "cancelled"
                    if isinstance(exc, asyncio.CancelledError)
                    else "stopped"
                )
                if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
                    outcome = "timeout"
                audit(outcome)
        raise Denied

"""Synthetic plans. No URLs, credentials or database connections are needed."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import asdict, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import acquisition_catalog as acquisition
from game_market_intel.storage.postgresql import choice_panel_catalog as choice
from game_market_intel.storage.postgresql import citation_panel_catalog as citations
from game_market_intel.storage.postgresql import citation_recovery_catalog as citation
from game_market_intel.storage.postgresql import cited_catalog as cited
from game_market_intel.storage.postgresql import combined_panel_catalog as combined
from game_market_intel.storage.postgresql import comparison_resume_catalog as comparison
from game_market_intel.storage.postgresql import (
    continuation_catalog as continuation,
)
from game_market_intel.storage.postgresql import (
    coverage_editions_catalog as new,
)
from game_market_intel.storage.postgresql import dispatch_recovery_catalog as dispatch
from game_market_intel.storage.postgresql import (
    disposition_catalog as disposition,
)
from game_market_intel.storage.postgresql import draft_catalog as draft
from game_market_intel.storage.postgresql import (
    evaluation_catalog as controlled,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_assessment,
)
from game_market_intel.storage.postgresql import frozen_segments_catalog as segments
from game_market_intel.storage.postgresql import independent_panel_catalog as panel
from game_market_intel.storage.postgresql import (
    intake_catalog as intake,
)
from game_market_intel.storage.postgresql import (
    inventory_transfer_catalog as inventory_transfer,
)
from game_market_intel.storage.postgresql import key_order_catalog as key_order
from game_market_intel.storage.postgresql import (
    lookup_catalog as lookup,
)
from game_market_intel.storage.postgresql import lookup_retry_catalog as lookup_retry
from game_market_intel.storage.postgresql import observer_retry_catalog as observer
from game_market_intel.storage.postgresql import (
    operator_recovery_catalog as operator_recovery,
)
from game_market_intel.storage.postgresql import ordered_panel_catalog as ordered
from game_market_intel.storage.postgresql import panel_blocks_catalog as blocks
from game_market_intel.storage.postgresql import panel_execution_catalog as execution
from game_market_intel.storage.postgresql import panel_inline_catalog as inline
from game_market_intel.storage.postgresql import panel_recovery_catalog as recovery
from game_market_intel.storage.postgresql import panel_renewal_catalog as renewed
from game_market_intel.storage.postgresql import (
    product_observation_catalog as product,
)
from game_market_intel.storage.postgresql import (
    provider_catalog as provider,
)
from game_market_intel.storage.postgresql import (
    reading_recovery_catalog as old,
)
from game_market_intel.storage.postgresql import recheck_catalog as recheck
from game_market_intel.storage.postgresql import recheck_transfer_catalog as scoped
from game_market_intel.storage.postgresql import (
    registered_recovery_catalog as registered,
)
from game_market_intel.storage.postgresql import (
    replacement_panel_catalog as replacement,
)
from game_market_intel.storage.postgresql import resume_catalog as resume
from game_market_intel.storage.postgresql import (
    review_transfer_catalog as review_transfer,
)
from game_market_intel.storage.postgresql import reviewed_catalog as reviewed
from game_market_intel.storage.postgresql import revisit_catalog as revisit
from game_market_intel.storage.postgresql import seal_recovery_catalog as seal_recovery
from game_market_intel.storage.postgresql import sealed_pair_catalog as sealed
from game_market_intel.storage.postgresql import (
    search_catalog as serial,
)
from game_market_intel.storage.postgresql import (
    source_checkpoint_catalog as checkpoint,
)
from game_market_intel.storage.postgresql import source_lease_catalog as lease
from game_market_intel.storage.postgresql import (
    standing_catalog as standing,
)
from game_market_intel.storage.postgresql import standing_delivery_catalog as delivery
from game_market_intel.storage.postgresql import (
    standing_extension_catalog as extension,
)
from game_market_intel.storage.postgresql import (
    third_recovery_catalog as third_recovery,
)
from game_market_intel.storage.postgresql import transfer_catalog as transfer
from game_market_intel.storage.postgresql.panel_renewal_upgrade import (
    Preview as RenewalPreview,
)
from game_market_intel.storage.postgresql.replacement_panel_upgrade import Preview
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import (
    Confirmation,
    PlatformBudget,
    Reading,
    Step,
    Verified,
)
from tools.database_hosting import Transition as HostingAction
from tools.database_lifecycle import CHECKS, Lifecycle, Startup
from tools.database_migration import (
    Catalog,
    ChoiceUpgrade,
    CitationUpgrade,
    CombinedUpgrade,
    Coordinator,
    DispatchUpgrade,
    ExecutionUpgrade,
    HostedUpgrade,
    Observation,
    OrderedUpgrade,
    PanelBlocksUpgrade,
    PanelInlineUpgrade,
    PanelRecoveryUpgrade,
    PanelRenewalUpgrade,
    PanelUpgrade,
    ReplacementUpgrade,
    Upgrade,
    adapter_pin,
)
from tools.database_plan import (
    UPGRADE_ROLES,
    Authority,
    Purpose,
    Scope,
    digest,
    launch,
)
from tools.database_prewrite import Miss, renew
from tools.database_reconciliation import Reconciliation
from tools.database_session import Target
from tools.database_suspension import (
    ConnectRecovery,
    ReleaseRecovery,
    SuspensionRecovery,
)

TARGET = Target(
    "sandbox",
    "br-test",
    "ep-fake.zone.neon.tech",
    "demo",
    "alterer",
    "control",
    "reader",
)
BEFORE = Catalog(
    old.REVISION,
    old.CONTRACT,
    old.FULL_SHA256,
    old.COMPACT_SHA256,
    digest("old privileges"),
)
AFTER = Catalog(
    new.REVISION,
    new.CONTRACT,
    new.FULL_SHA256,
    new.COMPACT_SHA256,
    digest("new privileges"),
)
PLAN = Upgrade(
    BEFORE,
    AFTER,
    digest("app"),
    digest("recovery"),
    digest("paused"),
    digest("compatibility"),
    digest("plan"),
)
ACTIVE = digest("enabled")
FEES = digest("fees")


def scope() -> Scope:
    now = datetime.now(UTC)
    return Scope(
        "GameMarketLens/Goal-2",
        "isolated",
        digest(vars(TARGET)),
        Purpose.MIGRATE,
        old.REVISION,
        old.CONTRACT,
        tuple(Role),
        digest("mapping"),
        digest(asdict(PLAN)),
        FEES,
        now - timedelta(minutes=1),
        now + timedelta(hours=1),
    )


def manifest() -> dict[str, object]:
    original = scope()
    return {
        "goal": original.goal,
        "environment": "neon-production",
        "purpose": Purpose.READ,
        "revision": new.REVISION,
        "contract": new.CONTRACT,
        "roles": [Role.OWNER],
        "target": vars(TARGET),
        "mutations": 0,
        "provider_calls": 0,
        "from_utc": original.valid_from.isoformat(),
        "until_utc": original.valid_until.isoformat(),
        "mapping_receipt": original.mapping_receipt,
        "safety_receipt": digest("reviewed-readback"),
        "fee_receipt": FEES,
    }


def test_receipt_scope_is_not_an_upgrade_or_generic_read(tmp_path: Path) -> None:
    from tools.database_archive import BATCH, CHECKS

    path = tmp_path / "archive.json"
    plan = {
        **manifest(),
        "goal": "GameMarketLens/Goal-3",
        "purpose": Purpose.ARCHIVE,
        "batch_sha256": BATCH,
    }

    def pin(**changes: object) -> str:
        raw = json.dumps({**plan, **changes}).encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    for key, value in (
        ("goal", "GameMarketLens/Goal-2"),
        ("roles", [Role.OPERATOR]),
        ("roles", [Role.OWNER, Role.MIGRATION]),
        ("batch_sha256", digest("wrong pair")),
        ("provider_calls", 1),
        ("mutations", 1),
        ("purpose", Purpose.READ),
    ):
        with pytest.raises(Denied):
            launch(path, pin(**{key: value}))
    with pytest.raises(Denied):
        launch(
            path,
            pin(),
            prior=replace(scope(), goal="GameMarketLens/Goal-3", purpose=Purpose.READ),
        )
    target, auth = launch(path, pin())
    until = auth.scope.valid_until
    for purpose, action in [
        (Purpose.READ, "readback"),
        (Purpose.ARCHIVE, "readback"),
        (Purpose.ARCHIVE, "upgrade"),
        (Purpose.MIGRATE, "final"),
    ]:
        with pytest.raises(Denied):
            auth.issue(target, Role.OWNER, purpose, until, action)
    ticket = auth.issue(target, Role.OWNER, Purpose.ARCHIVE, until, "archive")
    for rows in (None, (), ((True,),), ((False,) * len(CHECKS),) * 2):
        with pytest.raises(Denied):
            auth.finish(ticket, Outcome.OK, inventory=rows)
    auth.finish(ticket, Outcome.OK, inventory=((True,) * len(CHECKS),) * 2)
    with pytest.raises(Denied):
        auth.finish(ticket, Outcome.DENIED)


def test_goal_three_cannot_issue_old_upgrade_permits(
    tmp_path: Path,
) -> None:
    reviewed = replace(scope(), goal="GameMarketLens/Goal-3")
    auth = Authority(reviewed, tmp_path / "upgrade.jsonl")
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, new.REVISION)
    assert not list(tmp_path.glob("*.upgrade"))
    for action, role in UPGRADE_ROLES.items():
        with pytest.raises(Denied):
            auth.issue(TARGET, role, Purpose.MIGRATE, reviewed.valid_until, action)
    assert not auth.events


@pytest.mark.parametrize("goal", ["GameMarketLens/Goal-2", "GameMarketLens/Goal-3"])
def test_launch_scope(tmp_path: Path, goal: str) -> None:
    path = tmp_path / "reviewed.json"
    raw = json.dumps({**manifest(), "goal": goal}).encode()
    path.write_bytes(raw)
    pin = hashlib.sha256(raw).hexdigest()
    with pytest.raises(Denied):
        launch(path, digest("another-plan"))
    target, auth = launch(path, pin)
    assert target == TARGET
    until = datetime.now(UTC) + timedelta(minutes=2)
    for role in (Role.MIGRATION, Role.OPERATOR):
        with pytest.raises(Denied):
            auth.issue(target, role, Purpose.READ, until, "readback")
    for action in ("readback", "arbitrary", "upgrade"):
        with pytest.raises(Denied):
            auth.issue(target, Role.OWNER, Purpose.MIGRATE, until, action)
    with pytest.raises(Denied):
        auth.issue(target, Role.OWNER, Purpose.READ, until, "upgrade")
    ticket = auth.issue(target, Role.OWNER, Purpose.READ, until, "readback")
    auth.finish(ticket, Outcome.OK)
    with pytest.raises(Denied):
        auth.finish(ticket, Outcome.OK)
    auth.revoke()
    with pytest.raises(Denied):
        auth.issue(target, Role.OWNER, Purpose.READ, until, "readback")
    audit = (tmp_path / f"{pin}.audit.jsonl").read_text(encoding="ascii")
    assert audit.count(ticket.hex) == 2
    assert all(s not in audit for s in vars(TARGET).values())


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("goal", "unrelated"),
        ("provider_calls", 1),
        ("mutations", True),
        ("fee_receipt", ""),
        ("safety_receipt", "invalid"),
        ("mapping_receipt", FEES),
        ("environment", "other"),
        ("purpose", Purpose.MIGRATE),
        ("revision", "unreviewed"),
        ("contract", "different"),
        ("roles", []),
        ("unexpected", 1),
        ("until_utc", "2020-01-01T00:00:00Z"),
    ],
)
def test_refuse_unsupported_plans(key: str, bad: object, tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    raw = json.dumps({**manifest(), key: bad}).encode()
    path.write_bytes(raw)
    with pytest.raises(Denied):
        launch(path, hashlib.sha256(raw).hexdigest())
    assert list(tmp_path.iterdir()) == [path]


class Fixture:
    def __init__(self, fault: str = "") -> None:
        self.row = Observation(
            uuid4(),
            scope().target_hash,
            Role.OWNER,
            BEFORE,
            PLAN.deployment,
            ACTIVE,
            digest("data"),
            FEES,
            digest("history"),
            digest("initial"),
            0,
            0,
            0,
            True,
            True,
        )
        self.fault = fault
        self.writes: list[str] = []
        self.reads: list[Role] = []

    async def observe(self, role: Role, until: datetime) -> Observation:
        assert datetime.now(UTC) < until
        self.reads.append(role)
        if self.fault != "reused":
            self.row = replace(self.row, connection=uuid4())
        return replace(self.row, role=role)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        assert previous.connection == self.row.connection and datetime.now(UTC) < until
        self.writes.append(action)
        assert ticket.version == 4
        if action == "pause":
            self.row = replace(
                self.row, controls=PLAN.paused_controls, audit=digest(action)
            )
        elif action in ("suspend", "resume"):
            live = action == "resume"
            self.row = replace(
                self.row,
                online=live,
                worker_ready=live,
                clients=int(self.fault == "peer"),
            )
        elif action == "upgrade":
            self.row = replace(self.row, catalog=AFTER)
            if self.fault == "loss":
                self.row = replace(self.row, protected=digest("loss"))
        else:
            assert action == "restore"
            self.row = replace(self.row, controls=ACTIVE, audit=digest(action))
        if self.fault == action:
            raise ConnectionResetError("lost-ack")
        return None


@pytest.mark.parametrize("fault", ["failure", "stale", "target", "ticket"])
def test_failed_readback_preserves_initial_write_failure(
    tmp_path: Path, fault: str
) -> None:
    from tools.database_diagnostics import Stage

    class LostReadback(Fixture):
        async def observe(self, role: Role, until: datetime) -> Observation:
            if "upgrade" in self.writes:
                if fault == "stale":
                    return replace(self.row, role=role)
                if fault == "target":
                    return replace(
                        self.row,
                        role=role,
                        connection=uuid4(),
                        target_hash=digest("wrong"),
                    )
                raise AssertionError("private-marker")
            return await super().observe(role, until)

    class BlockedTicket(Coordinator):
        def _issue(self, step: str, seconds: int) -> tuple[UUID, datetime]:
            if step == "reconcile" and fault == "ticket":
                raise Denied
            return super()._issue(step, seconds)

    fixture = LostReadback("upgrade")
    auth = Authority(scope(), tmp_path / "initial.jsonl")
    run = BlockedTicket(TARGET, auth, PLAN, fixture)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert [(f.stage, f.category) for f in run.failures] == [
        (Stage.UPGRADE, "transport"),
        (Stage.RECONCILE, "assertion" if fault == "failure" else "denied"),
    ]
    assert "private-marker" not in repr(run.failures)
    assert run.uncertain == "upgrade" and fixture.writes.count("upgrade") == 1
    assert auth.events[-1 if fault == "ticket" else -3].outcome is Outcome.UNKNOWN


BUDGET = PlatformBudget(
    210,
    330,
    45,
    digest("reviewed timings"),
    digest("service"),
    digest("prior"),
    (digest("detail"), digest("events")),
)


def hosted(before: Catalog, after: Catalog, pin: str) -> HostedUpgrade:
    def startup(catalog: Catalog) -> Startup:
        return Startup(
            digest("candidate")[:40],
            digest("scripts"),
            digest("mode"),
            180007,
            digest(catalog.pins),
            (503, 204, 503),
            6,
            CHECKS,
        )

    evidence = Lifecycle(
        digest("candidate")[:40],
        PLAN.deployment,
        digest("scripts"),
        digest("mode"),
        180007,
        (digest(before.pins), digest(after.pins)),
        (startup(before), startup(after)),
        CHECKS,
        digest("rollback rehearsal"),
    )
    return HostedUpgrade(
        before,
        after,
        PLAN.deployment,
        PLAN.recovery,
        PLAN.paused_controls,
        evidence.key,
        pin,
        BUDGET,
        evidence,
    )


def observed(action: str, ticket: UUID, until: datetime) -> Verified:
    step: Step = "resume" if action == "resume" else "suspend"
    at = datetime.now(UTC)
    live = action == "resume"
    request = HostingAction(
        ticket,
        step,
        BUDGET.service,
        PLAN.deployment,
        BUDGET.prior,
        until - timedelta(seconds=BUDGET.seconds(step)),
        at,
        until,
    )
    first = Reading(
        BUDGET.sources[0],
        ticket,
        BUDGET.service,
        PLAN.deployment,
        digest("next") if live else BUDGET.prior,
        "live" if live else "suspended",
        at,
        live,
        live,
    )
    second = replace(first, source=BUDGET.sources[1])
    return Verified(Confirmation(request, first, second, at), at, at, False)


class Transition(Fixture):
    """Exercise controlled plans without a live role or key."""

    def __init__(self, fault: str = "") -> None:
        super().__init__(fault)
        self.row = replace(self.row, catalog=AFTER)
        self.support: list[str] = []

    async def observe(self, role: Role, until: datetime) -> Observation:
        _, step = self.auth.in_flight(TARGET, role, until)
        if (step == "quiescent" and self.fault == "blocked_clients") or (
            step == "reconcile" and self.fault == "prewrite"
        ):
            raise Denied
        if role is not Role.OWNER:
            with pytest.raises(Denied):
                self.auth.issue(TARGET, role, Purpose.MIGRATE, until, "audit_read")
            audit = self.auth.issue(
                TARGET, Role.OWNER, Purpose.MIGRATE, until, "audit_read"
            )
            self.support.append(step)
            assert self.auth.in_flight(TARGET, Role.OWNER, until) == (
                audit,
                "audit_read",
            )
            self.auth.finish(audit, Outcome.OK)
        return await super().observe(role, until)

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        assert (ticket, action) == self.auth.in_flight(
            TARGET, UPGRADE_ROLES[action], until
        )
        with pytest.raises(Denied):
            self.auth.issue(TARGET, Role.OWNER, Purpose.MIGRATE, until, "audit_read")
        if action == "pause" and self.fault == "prewrite":
            raise ConnectionResetError("no connection")
        if action == "upgrade":
            self.writes.append(action)
            self.row = replace(self.row, catalog=self.successor)
            if self.fault == action:
                raise ConnectionResetError("lost-ack")
            return None
        await super().change(action, ticket, previous, until)
        if action in ("suspend", "resume"):
            return observed(action, ticket, until)
        return None

    def bind(self, path: Path, plan: Upgrade) -> Authority:
        self.row = replace(self.row, catalog=plan.before)
        self.successor = plan.after
        selected = replace(
            scope(),
            goal="GameMarketLens/Goal-3",
            environment="neon-production",
            revision=plan.before.revision,
            contract=plan.before.contract,
            safety_receipt=plan.receipt(),
        )
        self.auth = Authority(selected, path)
        return self.auth


NEXT = Catalog(
    controlled.REVISION,
    controlled.CONTRACT,
    controlled.FULL_SHA256,
    controlled.COMPACT_SHA256,
    digest("restricted study access"),
)
RECOVERY = Catalog(
    checkpoint.REVISION,
    checkpoint.CONTRACT,
    checkpoint.FULL_SHA256,
    checkpoint.COMPACT_SHA256,
    digest("restricted source projections"),
)
LOOKUP = Catalog(
    lookup.REVISION,
    lookup.CONTRACT,
    lookup.FULL_SHA256,
    lookup.COMPACT_SHA256,
    digest("restricted discovery and cleanup"),
)
PROVIDER = Catalog(
    provider.REVISION,
    provider.CONTRACT,
    provider.FULL_SHA256,
    provider.COMPACT_SHA256,
    digest("reviewed provider turns"),
)
OBSERVATION = Catalog(
    serial.REVISION,
    serial.CONTRACT,
    serial.FULL_SHA256,
    serial.COMPACT_SHA256,
    digest("serial search observation"),
)
PRODUCT = Catalog(
    product.REVISION,
    product.CONTRACT,
    product.FULL_SHA256,
    product.COMPACT_SHA256,
    digest("restricted product observation"),
)
STANDING = Catalog(
    standing.REVISION,
    standing.CONTRACT,
    standing.FULL_SHA256,
    standing.COMPACT_SHA256,
    digest("restricted provider intervals"),
)
DISPOSITION = Catalog(
    disposition.REVISION,
    disposition.CONTRACT,
    disposition.FULL_SHA256,
    disposition.COMPACT_SHA256,
    digest("restricted provider disposition"),
)
INTAKE = Catalog(
    intake.REVISION,
    intake.CONTRACT,
    intake.FULL_SHA256,
    intake.COMPACT_SHA256,
    digest("login-bound intake"),
)
CONTINUATION = Catalog(
    continuation.REVISION,
    continuation.CONTRACT,
    continuation.FULL_SHA256,
    continuation.COMPACT_SHA256,
    digest("retained study references"),
)
CITED = Catalog(
    cited.REVISION,
    cited.CONTRACT,
    cited.FULL_SHA256,
    cited.COMPACT_SHA256,
    digest("leased original access"),
)
REVIEWED = Catalog(
    reviewed.REVISION,
    reviewed.CONTRACT,
    reviewed.FULL_SHA256,
    reviewed.COMPACT_SHA256,
    digest("independent source review"),
)
TRANSFER = Catalog(
    transfer.REVISION,
    transfer.CONTRACT,
    transfer.FULL_SHA256,
    transfer.COMPACT_SHA256,
    digest("closed reference transfer"),
)
ACQUISITION = Catalog(
    acquisition.REVISION,
    acquisition.CONTRACT,
    acquisition.FULL_SHA256,
    acquisition.COMPACT_SHA256,
    digest("acquisition review lease"),
)
DRAFT = Catalog(
    draft.REVISION,
    draft.CONTRACT,
    draft.FULL_SHA256,
    draft.COMPACT_SHA256,
    digest("retained draft admission"),
)
RECHECK = Catalog(
    recheck.REVISION,
    recheck.CONTRACT,
    recheck.FULL_SHA256,
    recheck.COMPACT_SHA256,
    digest("closed review verification"),
)
RESUME = Catalog(
    resume.REVISION,
    resume.CONTRACT,
    resume.FULL_SHA256,
    resume.COMPACT_SHA256,
    digest("two closed reviews"),
)
REVISIT = Catalog(
    revisit.REVISION,
    revisit.CONTRACT,
    revisit.FULL_SHA256,
    revisit.COMPACT_SHA256,
    digest("three closed reviews"),
)
INVENTORY_TRANSFER = Catalog(
    inventory_transfer.REVISION,
    inventory_transfer.CONTRACT,
    inventory_transfer.FULL_SHA256,
    inventory_transfer.COMPACT_SHA256,
    digest("signed inventory and unsent release"),
)
REVIEW_TRANSFER = Catalog(
    review_transfer.REVISION,
    review_transfer.CONTRACT,
    review_transfer.FULL_SHA256,
    review_transfer.COMPACT_SHA256,
    digest("settled invalid review with signed inventory"),
)
KEY_ORDER = Catalog(
    key_order.REVISION,
    key_order.CONTRACT,
    key_order.FULL_SHA256,
    key_order.COMPACT_SHA256,
    digest("verified key order and prior settlement"),
)
SCOPED = Catalog(
    scoped.REVISION,
    scoped.CONTRACT,
    scoped.FULL_SHA256,
    scoped.COMPACT_SHA256,
    digest("scoped recheck and paid citation refusal"),
)
DELIVERY = Catalog(
    delivery.REVISION,
    delivery.CONTRACT,
    delivery.FULL_SHA256,
    delivery.COMPACT_SHA256,
    digest("account-bound client delivery"),
)
SEALED = Catalog(
    sealed.REVISION,
    sealed.CONTRACT,
    sealed.FULL_SHA256,
    sealed.COMPACT_SHA256,
    digest("one retained sealed pair"),
)
RETRY = Catalog(
    lookup_retry.REVISION,
    lookup_retry.CONTRACT,
    lookup_retry.FULL_SHA256,
    lookup_retry.COMPACT_SHA256,
    digest("one bounded lookup retry"),
)
LEASE = Catalog(
    lease.REVISION,
    lease.CONTRACT,
    lease.FULL_SHA256,
    lease.COMPACT_SHA256,
    digest("second lane acquisition lease"),
)
OBSERVER = Catalog(
    observer.REVISION,
    observer.CONTRACT,
    observer.FULL_SHA256,
    observer.COMPACT_SHA256,
    digest("one unendorsed observation successor"),
)
COMPARISON = Catalog(
    comparison.REVISION,
    comparison.CONTRACT,
    comparison.FULL_SHA256,
    comparison.COMPACT_SHA256,
    digest("one interrupted comparison continuation"),
)
CITATION = Catalog(
    citation.REVISION,
    citation.CONTRACT,
    citation.FULL_SHA256,
    citation.COMPACT_SHA256,
    digest("one unsigned comparison citation recovery"),
)
DISPATCH = Catalog(
    dispatch.REVISION,
    dispatch.CONTRACT,
    dispatch.FULL_SHA256,
    dispatch.COMPACT_SHA256,
    digest("one proven pre-wire registration"),
)
REGISTERED = Catalog(
    registered.REVISION,
    registered.CONTRACT,
    registered.FULL_SHA256,
    registered.COMPACT_SHA256,
    digest("one withdrawn registration successor"),
)
EXTENSION = Catalog(
    extension.REVISION,
    extension.CONTRACT,
    extension.FULL_SHA256,
    extension.COMPACT_SHA256,
    digest("one standing extension"),
)
OPERATOR_RECOVERY = Catalog(
    operator_recovery.REVISION,
    operator_recovery.CONTRACT,
    operator_recovery.FULL_SHA256,
    operator_recovery.COMPACT_SHA256,
    digest("interrupted comparison handoff"),
)
SEAL_RECOVERY = Catalog(
    seal_recovery.REVISION,
    seal_recovery.CONTRACT,
    seal_recovery.FULL_SHA256,
    seal_recovery.COMPACT_SHA256,
    digest("signed comparison without checkpoint"),
)
THIRD_RECOVERY = Catalog(
    third_recovery.REVISION,
    third_recovery.CONTRACT,
    third_recovery.FULL_SHA256,
    third_recovery.COMPACT_SHA256,
    digest("sealed comparison and settled third answer"),
)
SEGMENTS = Catalog(
    segments.REVISION,
    segments.CONTRACT,
    segments.FULL_SHA256,
    segments.COMPACT_SHA256,
    digest("sealed common input and frozen evidence segments"),
)
PANEL = Catalog(
    panel.REVISION,
    panel.CONTRACT,
    panel.FULL_SHA256,
    panel.COMPACT_SHA256,
    digest("two sealed lanes and a separate panel"),
)
COMBINED = Catalog(
    combined.REVISION,
    combined.CONTRACT,
    combined.FULL_SHA256,
    combined.COMPACT_SHA256,
    digest("original isolation with a settled second panel"),
)
ORDERED = Catalog(
    ordered.REVISION,
    ordered.CONTRACT,
    ordered.FULL_SHA256,
    ordered.COMPACT_SHA256,
    digest("original isolation and both settled predecessors"),
)
CITATIONS = Catalog(
    citations.REVISION,
    citations.CONTRACT,
    citations.FULL_SHA256,
    citations.COMPACT_SHA256,
    digest("closed R4 ledger and complete sealed language unit"),
)
REPLACEMENT = Catalog(
    replacement.REVISION,
    replacement.CONTRACT,
    replacement.FULL_SHA256,
    replacement.COMPACT_SHA256,
    digest("withdrawn R5 without ballot work and verified R4 decision"),
)
CHOICE = Catalog(
    choice.REVISION,
    choice.CONTRACT,
    choice.FULL_SHA256,
    choice.COMPACT_SHA256,
    digest("both withdrawn R5 panels and the one settled invalid operation"),
)
EXECUTION = Catalog(
    execution.REVISION,
    execution.CONTRACT,
    execution.FULL_SHA256,
    execution.COMPACT_SHA256,
    digest("withdrawn R6 with separate R1 and R6 reservations"),
)

PANEL_RECOVERY = Catalog(
    recovery.REVISION,
    recovery.CONTRACT,
    recovery.FULL_SHA256,
    recovery.COMPACT_SHA256,
    digest("withdrawn unaccepted panel with one expired initial lease"),
)

PANEL_INLINE = Catalog(
    inline.REVISION,
    inline.CONTRACT,
    inline.FULL_SHA256,
    inline.COMPACT_SHA256,
    digest("withdrawn launch with a third unresolved exposure"),
)

PANEL_BLOCKS = Catalog(
    blocks.REVISION,
    blocks.CONTRACT,
    blocks.FULL_SHA256,
    blocks.COMPACT_SHA256,
    digest("closed inline run with independent retained exposure"),
)

PANEL_RENEWAL = Catalog(
    renewed.REVISION,
    renewed.CONTRACT,
    renewed.FULL_SHA256,
    renewed.COMPACT_SHA256,
    digest("closed blocks run and restricted renewal"),
)

_PANEL_TARGETS = {
    "SC162": (SEGMENTS, PANEL, "gmi_panel_seal", "gmi_panel_decision"),
    "SC163": (PANEL, COMBINED, "gmi_combined_seal", "gmi_combined_decision"),
    "SC164": (COMBINED, ORDERED, "gmi_ordered_seal", "gmi_ordered_decision"),
    "SC165": (ORDERED, CITATIONS, "gmi_citation_seal", "gmi_citation_decision"),
    "SC166": (
        CITATIONS,
        REPLACEMENT,
        "gmi_replacement_seal",
        "gmi_replacement_decision",
    ),
    "SC167": (REPLACEMENT, CHOICE, "gmi_choice_seal", "gmi_choice_decision"),
    "SC168": (CHOICE, EXECUTION, "gmi_execution_seal", "gmi_execution_decision"),
    "SC169": (
        EXECUTION,
        PANEL_RECOVERY,
        "gmi_panel_recovery_seal",
        "gmi_panel_recovery_decision",
    ),
    "SC170": (
        PANEL_RECOVERY,
        PANEL_INLINE,
        "gmi_panel_inline_seal",
        "gmi_panel_inline_decision",
    ),
    "SC171": (
        PANEL_INLINE,
        PANEL_BLOCKS,
        "gmi_panel_blocks_seal",
        "gmi_panel_blocks_decision",
    ),
    "SC172": (
        PANEL_BLOCKS,
        PANEL_RENEWAL,
        "gmi_panel_renewal_seal",
        "gmi_panel_renewal_decision",
    ),
}
type _PanelPlan = (
    PanelUpgrade
    | CombinedUpgrade
    | OrderedUpgrade
    | CitationUpgrade
    | ReplacementUpgrade
    | ChoiceUpgrade
    | ExecutionUpgrade
    | PanelRecoveryUpgrade
    | PanelInlineUpgrade
    | PanelBlocksUpgrade
    | PanelRenewalUpgrade
)


def _panel_plan(
    base: HostedUpgrade, revision: str, seal: str, decision: str
) -> _PanelPlan:
    if revision in ("SC166", "SC167", "SC168", "SC169", "SC170", "SC171", "SC172"):
        preview = Preview(
            uuid4(),
            uuid4(),
            digest("preview seal"),
            digest("preview release")[:40],
            uuid4(),
            digest("history"),
            digest("projection"),
            digest("ledger"),
            datetime.now(UTC) + timedelta(hours=1),
        )
        if revision == "SC172":
            originals = tuple(
                evaluation_panel_assessment.Original(
                    uuid4(),
                    date(2025, 1, 1 if n < 2 else 2),
                    uuid4(),
                    digest(["seal", n]) if n < 4 else seal,
                    digest(["isolation", n]) if n < 4 else decision,
                )
                for n in range(5)
            )
            return PanelRenewalUpgrade(
                **vars(base),
                predecessor_seal=seal,
                closure_decision=decision,
                assessment_decision=digest("independent assessment"),
                originals=originals,
                preview=RenewalPreview(
                    **asdict(preview),
                    fingerprint=digest("public key"),
                    reader=digest("single retrieval"),
                ),
            )
        if revision == "SC171":
            return PanelBlocksUpgrade(
                **vars(base),
                predecessor_seal=seal,
                closure_decision=decision,
                preview=preview,
            )
        if revision == "SC170":
            return PanelInlineUpgrade(
                **vars(base),
                predecessor_seal=seal,
                closure_decision=decision,
                preview=preview,
            )
        if revision == "SC169":
            return PanelRecoveryUpgrade(
                **vars(base),
                predecessor_seal=seal,
                closure_decision=decision,
                preview=preview,
            )
        if revision == "SC168":
            return ExecutionUpgrade(
                **vars(base),
                predecessor_seal=seal,
                isolation_decision=decision,
                preview=preview,
            )
        kind = ChoiceUpgrade if revision == "SC167" else ReplacementUpgrade
        return kind(
            **vars(base),
            predecessor_seal=seal,
            settlement_decision=decision,
            preview=preview,
        )
    if revision == "SC165":
        return CitationUpgrade(
            **vars(base), predecessor_seal=seal, settlement_decision=decision
        )
    if revision == "SC164":
        return OrderedUpgrade(
            **vars(base), predecessor_seal=seal, settlement_decision=decision
        )
    if revision == "SC163":
        return CombinedUpgrade(
            **vars(base), predecessor_seal=seal, settlement_decision=decision
        )
    assert revision == "SC162"
    return PanelUpgrade(
        **vars(base), predecessor_seal=seal, isolation_decision=decision
    )


def test_renewal_requires_distinct_custody_digests(tmp_path: Path) -> None:
    writer = Transition()
    base = hosted(PANEL_BLOCKS, PANEL_RENEWAL, adapter_pin(writer))
    seal, decision = digest("closed blocks seal"), digest("approved closure")
    plan = _panel_plan(base, "SC172", seal, decision)
    assert isinstance(plan, PanelRenewalUpgrade)
    proof = plan.preview
    proof.validate(seal, decision)
    for index, invalid in enumerate(
        (
            replace(proof, fingerprint="0" * 64),
            replace(proof, reader="0" * 64),
            replace(proof, fingerprint="F" * 64),
            replace(proof, reader=proof.reader[:-1]),
            replace(proof, fingerprint=proof.reader),
            replace(proof, reader=proof.history),
            replace(proof, reader=seal),
            replace(proof, fingerprint=decision),
        )
    ):
        with pytest.raises(ValueError):
            invalid.validate(seal, decision)
        changed = replace(plan, preview=invalid)
        auth = writer.bind(tmp_path / f"invalid-{index}.jsonl", changed)
        with pytest.raises(Denied):
            changed.validate(auth)
        assert not auth.panel_renewal_bound and not writer.writes


@pytest.mark.parametrize("revision", tuple(_PANEL_TARGETS))
def test_panel_upgrade_requires_independent_pins_and_active_writer(
    tmp_path: Path, revision: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seal, decision = digest("prior seal"), digest("approved predecessor state")
    before, after, seal_key, decision_key = _PANEL_TARGETS[revision]

    class Writer(Transition):
        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            cfg = Config()
            conn = Mock(spec=Connection, closed=False, invalidated=False)
            cfg.attributes["connection"] = conn
            conn.in_transaction.return_value = True
            conn.in_nested_transaction.return_value = False
            if action == "assess":
                assert isinstance(plan, PanelRenewalUpgrade)
                assert auth.in_flight(TARGET, Role.MIGRATION, until) == (ticket, action)
                assert previous.audit == self.row.audit and not previous.online
                with pytest.raises(Denied):
                    plan.assess(conn, auth, TARGET, uuid4(), until)
                with pytest.raises(Denied):
                    plan.assess(
                        conn, auth, TARGET, ticket, until - timedelta(seconds=1)
                    )
                assert not auth.assessment_applied(ticket)
                plan.assess(conn, auth, TARGET, ticket, until)
                assert auth.assessment_applied(ticket)
                with pytest.raises(Denied):
                    plan.assess(conn, auth, TARGET, ticket, until)
                assessed.assert_called_once_with(
                    conn, plan.preview.owner, plan.assessment_decision, plan.originals
                )
                conn.commit.assert_not_called()
                self.row = replace(self.row, audit=digest("assessed"))
                self.writes.append(action)
                return None
            if action == "upgrade":
                if isinstance(plan, PanelRenewalUpgrade):
                    with pytest.raises(Denied):
                        plan.assess(conn, auth, TARGET, ticket, until)
                binders = {
                    "SC162": auth.bind_panel,
                    "SC163": auth.bind_combined,
                    "SC164": auth.bind_ordered,
                    "SC165": auth.bind_citation,
                    "SC166": auth.bind_replacement,
                    "SC167": auth.bind_choice,
                    "SC168": auth.bind_execution,
                    "SC169": auth.bind_panel_recovery,
                    "SC170": auth.bind_panel_inline,
                    "SC171": auth.bind_panel_blocks,
                    "SC172": auth.bind_panel_renewal,
                }
                for name, wrong in binders.items():
                    if name != revision:
                        with pytest.raises(Denied):
                            wrong(TARGET, ticket, until)
                conn.in_transaction.return_value = False
                with pytest.raises(Denied):
                    bind_review(cfg, auth, TARGET, ticket, until)
                conn.in_transaction.return_value = True
                conn.invalidated = True
                with pytest.raises(Denied):
                    bind_review(cfg, auth, TARGET, ticket, until)
                conn.invalidated = False
                with pytest.raises(Denied):
                    bind_review(cfg, auth, TARGET, uuid4(), until)
                for _, _, seal_attr, decision_attr in _PANEL_TARGETS.values():
                    for key in (seal_attr, decision_attr):
                        cfg.attributes[key] = decision
                        with pytest.raises(Denied):
                            bind_review(cfg, auth, TARGET, ticket, until)
                        del cfg.attributes[key]
                for key in (
                    "gmi_replacement_preview",
                    "gmi_choice_preview",
                    "gmi_execution_preview",
                    "gmi_panel_recovery_preview",
                    "gmi_panel_inline_preview",
                    "gmi_panel_blocks_preview",
                    "gmi_panel_renewal_preview",
                ):
                    cfg.attributes[key] = None
                    with pytest.raises(Denied):
                        bind_review(cfg, auth, TARGET, ticket, until)
                    del cfg.attributes[key]
                bind_review(cfg, auth, TARGET, ticket, until)
                assert cfg.attributes.pop(seal_key) == seal
                assert cfg.attributes.pop(decision_key) == decision
                if isinstance(plan, ReplacementUpgrade):
                    assert cfg.attributes.pop("gmi_replacement_preview") is plan.preview
                if isinstance(plan, ChoiceUpgrade):
                    assert cfg.attributes.pop("gmi_choice_preview") is plan.preview
                if isinstance(plan, ExecutionUpgrade):
                    assert cfg.attributes.pop("gmi_execution_preview") is plan.preview
                if isinstance(plan, PanelRecoveryUpgrade):
                    preview = cfg.attributes.pop("gmi_panel_recovery_preview")
                    assert preview is plan.preview
                if isinstance(plan, PanelInlineUpgrade):
                    preview = cfg.attributes.pop("gmi_panel_inline_preview")
                    assert preview is plan.preview
                if isinstance(plan, PanelBlocksUpgrade):
                    preview = cfg.attributes.pop("gmi_panel_blocks_preview")
                    assert preview is plan.preview
                if isinstance(plan, PanelRenewalUpgrade):
                    preview = cfg.attributes.pop("gmi_panel_renewal_preview")
                    assert preview is plan.preview
                assert cfg.attributes == {"connection": conn}
            with pytest.raises(Denied):
                bind_review(cfg, auth, TARGET, ticket, until)
            return await super().change(action, ticket, previous, until)

    writer = Writer()
    base = hosted(before, after, adapter_pin(writer))
    plan = _panel_plan(base, revision, seal, decision)
    assessed = Mock()
    monkeypatch.setattr(evaluation_panel_assessment, "assess", assessed)
    if isinstance(plan, PanelRenewalUpgrade):
        bind_review = plan.bind_panel_renewal
        assert plan.reserve == BUDGET.reserve + 200
    elif isinstance(plan, PanelBlocksUpgrade):
        bind_review = plan.bind_panel_blocks
    elif isinstance(plan, PanelInlineUpgrade):
        bind_review = plan.bind_panel_inline
    elif isinstance(plan, PanelRecoveryUpgrade):
        bind_review = plan.bind_panel_recovery
    elif isinstance(plan, ExecutionUpgrade):
        bind_review = plan.bind_execution
    elif isinstance(plan, ChoiceUpgrade):
        bind_review = plan.bind_choice
    elif isinstance(plan, ReplacementUpgrade):
        bind_review = plan.bind_replacement
    elif isinstance(plan, CitationUpgrade):
        bind_review = plan.bind_citation
    elif isinstance(plan, OrderedUpgrade):
        bind_review = plan.bind_ordered
    elif isinstance(plan, CombinedUpgrade):
        bind_review = plan.bind_combined
    else:
        bind_review = plan.bind_isolation
    wrong_before = replace(before, compact=digest("wrong prior catalog"))
    wrong_after = replace(after, full=digest("wrong candidate catalog"))
    wrong_types = [
        _panel_plan(base, name, seal, decision)
        for name in _PANEL_TARGETS
        if name != revision
    ]
    for n, rejected in enumerate(
        (
            base,
            *wrong_types,
            _panel_plan(base, revision, seal, seal),
            _panel_plan(base, revision, seal, "0" * 64),
            _panel_plan(
                hosted(wrong_before, after, base.plan), revision, seal, decision
            ),
            _panel_plan(
                hosted(before, wrong_after, base.plan), revision, seal, decision
            ),
        )
    ):
        other = writer.bind(tmp_path / f"reject-{n}.jsonl", rejected)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, rejected, writer, scope_pin=other.scope.key)
    path = tmp_path / "isolation.jsonl"
    auth = writer.bind(path, plan)
    assert auth.scope.successor == after.revision
    if isinstance(plan, PanelRenewalUpgrade):
        proof = plan.preview
        for new_proof in (
            replace(proof, fingerprint=digest("different key")),
            replace(proof, reader=digest("different reader")),
            replace(proof, fingerprint=proof.reader, reader=proof.fingerprint),
        ):
            new_proof.validate(seal, decision)
            revised = replace(plan, preview=new_proof)
            assert revised.receipt() != plan.receipt()
            with pytest.raises(Denied):
                revised.validate(auth)
    if isinstance(
        plan,
        ReplacementUpgrade
        | ChoiceUpgrade
        | ExecutionUpgrade
        | PanelRecoveryUpgrade
        | PanelInlineUpgrade
        | PanelBlocksUpgrade
        | PanelRenewalUpgrade,
    ):
        original = plan.preview
        assert original.seal not in repr(plan) + repr(original)
        for changed in (
            replace(original, owner=uuid4()),
            replace(original, task=uuid4()),
            replace(original, study=uuid4()),
            replace(original, release=digest("new release")[:40]),
            replace(original, seal=digest("new seal")),
            replace(original, history=digest("new history")),
            replace(original, projection=digest("new projection")),
            replace(original, ledger=digest("new ledger")),
            replace(original, cutoff=original.cutoff + timedelta(microseconds=1)),
        ):
            modified: _PanelPlan
            if isinstance(plan, PanelRenewalUpgrade):
                assert isinstance(changed, RenewalPreview)
                modified = replace(plan, preview=changed)
            else:
                modified = replace(plan, preview=changed)
            assert type(modified) is type(plan)
            assert modified.receipt() != plan.receipt()
            with pytest.raises(Denied):
                modified.validate(auth)
        with pytest.raises(Denied):
            if isinstance(
                plan,
                PanelRecoveryUpgrade
                | PanelInlineUpgrade
                | PanelBlocksUpgrade
                | PanelRenewalUpgrade,
            ):
                replace(
                    plan, predecessor_seal=decision, closure_decision=seal
                ).validate(auth)
            elif isinstance(plan, ExecutionUpgrade):
                replace(
                    plan, predecessor_seal=decision, isolation_decision=seal
                ).validate(auth)
            else:
                replace(
                    plan, predecessor_seal=decision, settlement_decision=seal
                ).validate(auth)
    else:
        assert plan.receipt() == digest(asdict(plan))
        with pytest.raises(Denied):
            _panel_plan(base, revision, decision, seal).validate(auth)
    migration = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    asyncio.run(migration.run())
    assert auth.panel_bound is (revision == "SC162")
    assert auth.combined_bound is (revision == "SC163")
    assert auth.ordered_bound is (revision == "SC164")
    assert auth.citation_bound is (revision == "SC165")
    assert auth.replacement_bound is (revision == "SC166")
    assert auth.choice_bound is (revision == "SC167")
    assert auth.execution_bound is (revision == "SC168")
    assert auth.panel_recovery_bound is (revision == "SC169")
    assert auth.panel_inline_bound is (revision == "SC170")
    assert auth.panel_blocks_bound is (revision == "SC171")
    assert auth.panel_renewal_bound is (revision == "SC172")
    if isinstance(plan, PanelRenewalUpgrade):
        visible = repr(plan) + repr(plan.preview) + path.read_text(encoding="utf-8")
        assert plan.preview.fingerprint not in visible
        assert plan.preview.reader not in visible
    assert auth.revoked
    assert not auth.dispatch_bound and not auth.renewal_bound
    steps = list(UPGRADE_ROLES)[:-1]
    writes = ["pause", "suspend", "upgrade", "resume", "restore"]
    if isinstance(plan, PanelRenewalUpgrade):
        assert plan.assessment_decision not in visible
        for item in plan.originals:
            assert item.operation.hex not in visible
            assert item.seal not in visible
        steps[steps.index("resume") : steps.index("resume")] = ["assess", "assessed"]
        writes.insert(3, "assess")
        seen = [e for e in auth.events if e.action in ("assess", "assessed")]
        assert [(e.action, e.role, e.outcome) for e in seen] == [
            ("assess", Role.MIGRATION, None),
            ("assess", Role.MIGRATION, Outcome.ACK),
            ("assessed", Role.OWNER, None),
            ("assessed", Role.OWNER, Outcome.OK),
        ]
        assert seen[0].ticket != seen[2].ticket
    else:
        assessed.assert_not_called()
    assert writer.writes == writes
    assert [
        e.action for e in auth.events if e.outcome is None and e.action != "audit_read"
    ] == steps
    for pin in (seal, decision):
        assert pin not in repr(plan) and pin not in path.read_text(encoding="utf-8")


def test_assessment_binds_ordered_originals_and_own_decision(tmp_path: Path) -> None:
    writer = Transition()
    plan = _panel_plan(
        hosted(PANEL_BLOCKS, PANEL_RENEWAL, adapter_pin(writer)),
        "SC172",
        digest("blocks seal"),
        digest("closure"),
    )
    assert isinstance(plan, PanelRenewalUpgrade)
    auth = writer.bind(tmp_path / "originals.jsonl", plan)
    plan.validate(auth)
    first, second, *rest = plan.originals
    for row in (
        replace(first, operation=uuid4()),
        replace(first, contact=uuid4()),
        replace(first, day=rest[0].day),
        replace(first, seal=digest("another seal")),
        replace(first, isolation=digest("another isolation")),
    ):
        changed = replace(plan, originals=(row, second, *rest))
        assert changed.receipt() != plan.receipt()
        with pytest.raises(Denied):
            changed.validate(auth)
    swapped = replace(plan, originals=(second, first, *rest))
    assert swapped.receipt() != plan.receipt()
    with pytest.raises(Denied):
        swapped.validate(auth)
    for i, invalid in enumerate(
        (
            replace(plan, assessment_decision=""),
            replace(plan, assessment_decision=plan.closure_decision),
            replace(plan, assessment_decision=first.isolation),
            replace(plan, assessment_decision=plan.preview.fingerprint),
            replace(plan, originals=(first, first, *rest)),
            replace(plan, originals=(first, rest[0], second, *rest[1:])),
            replace(plan, originals=(first, second, *reversed(rest))),
            replace(plan, originals=plan.originals[:-1]),
            replace(plan, preview=replace(plan.preview, owner=first.operation)),
        )
    ):
        bound = writer.bind(tmp_path / f"invalid-{i}.jsonl", invalid)
        with pytest.raises(Denied):
            invalid.validate(bound)
        assert not bound.events and not writer.writes


@pytest.mark.parametrize(
    "fault",
    [
        "budget",
        "conservation",
        "no_handoff",
        "nested",
        "sql",
        "ack",
        "stale_audit",
        "changed_fees",
        "reused_connection",
    ],
)
def test_assessment_failure_blocks_resume_and_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    applied = Mock(side_effect=ValueError if fault == "sql" else None)
    monkeypatch.setattr(evaluation_panel_assessment, "assess", applied)

    class Writer(Transition):
        replay_blocked = False

        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            c = Mock(spec=Connection, closed=False, invalidated=False)
            c.in_transaction.return_value = True
            c.in_nested_transaction.return_value = fault == "nested"
            if action == "upgrade":
                cfg = Config()
                cfg.attributes["connection"] = c
                plan.bind_panel_renewal(cfg, auth, TARGET, ticket, until)
            if action != "assess":
                return await super().change(action, ticket, previous, until)
            self.writes.append(action)
            if fault == "no_handoff":
                return None
            try:
                plan.assess(c, auth, TARGET, ticket, until)
            except ValueError:
                with pytest.raises(Denied):
                    plan.assess(c, auth, TARGET, ticket, until)
                self.replay_blocked = True
                raise
            if fault != "stale_audit":
                self.row = replace(self.row, audit=digest("assessment audit"))
            if fault == "ack":
                raise ConnectionResetError
            return None

        async def observe(self, role: Role, until: datetime) -> Observation:
            _, step = self.auth.in_flight(TARGET, role, until)
            last = self.row.connection
            row = await super().observe(role, until)
            if fault == "conservation" and step == fault:
                return replace(row, protected=digest("premature change"))
            if step == "assessed":
                if fault == "changed_fees":
                    return replace(row, fees=digest("different fees"))
                if fault == "reused_connection":
                    return replace(row, connection=last)
            return row

    writer = Writer()
    renewal = _panel_plan(
        hosted(PANEL_BLOCKS, PANEL_RENEWAL, adapter_pin(writer)),
        "SC172",
        digest("blocks seal"),
        digest("closure"),
    )
    assert isinstance(renewal, PanelRenewalUpgrade)
    plan = renewal
    auth = writer.bind(tmp_path / "proof.jsonl", plan)
    if fault == "budget":
        # Enough for the legacy coordinator, insufficient for the new tickets.
        ends = datetime.now(UTC) + timedelta(seconds=plan.reserve - 1)
        auth = writer.auth = Authority(
            replace(auth.scope, valid_until=ends), tmp_path / "short.jsonl"
        )
    coordinator = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        asyncio.run(coordinator.run())
    assert auth.revoked
    actions = [e.action for e in auth.events if e.outcome is None]
    assert "resume" not in actions and "restore" not in actions
    if fault == "budget":
        assert not writer.writes and not list(tmp_path.glob("*.upgrade"))
        applied.assert_not_called()
    elif fault == "conservation":
        assert actions[-1] == fault and "assess" not in actions
        applied.assert_not_called()
    else:
        assert writer.writes == ["pause", "suspend", "upgrade", "assess"]
        assert applied.call_count == int(fault not in ("no_handoff", "nested"))
        if fault in ("no_handoff", "nested", "sql", "ack"):
            assert coordinator.uncertain == "assess"
            assert actions[-2:] == ["assess", "reconcile"]
            assert writer.replay_blocked is (fault == "sql")
        else:
            assert coordinator.uncertain is None and actions[-1] == "assessed"


@pytest.mark.parametrize("revision", tuple(_PANEL_TARGETS))
def test_missing_panel_isolation_never_resumes(tmp_path: Path, revision: str) -> None:
    writer = Transition()
    before, after, _, _ = _PANEL_TARGETS[revision]
    base = hosted(before, after, adapter_pin(writer))
    plan = _panel_plan(
        base, revision, digest("prior seal"), digest("approved decision")
    )
    auth = writer.bind(tmp_path / "missing.jsonl", plan)
    migration = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        asyncio.run(migration.run())
    assert migration.uncertain == "upgrade" and auth.revoked
    assert not auth.panel_bound and not auth.combined_bound and not auth.ordered_bound
    assert not auth.citation_bound and not auth.replacement_bound
    assert not auth.choice_bound and not auth.execution_bound
    assert not auth.panel_recovery_bound
    assert not auth.panel_inline_bound
    assert not auth.panel_blocks_bound
    assert writer.writes == ["pause", "suspend", "upgrade"]


def test_migration_binds_an_approved_closeout_only_at_upgrade(tmp_path: Path) -> None:
    seal = digest("independently checked predecessor")
    key = "gmi_dispatch_closeout_seal"

    def config() -> Config:
        cfg = Config()
        cfg.attributes["connection"] = Mock(
            spec=Connection, closed=False, invalidated=False
        )
        return cfg

    class Writer(Transition):
        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            cfg = config()
            if action == "upgrade":
                with pytest.raises(Denied):
                    plan.bind_closeout(cfg, auth, TARGET, uuid4(), until)
                with pytest.raises(Denied):
                    plan.bind_closeout(Config(), auth, TARGET, ticket, until)
                with pytest.raises(Denied):
                    changed = replace(plan, closeout_seal=digest("different old plan"))
                    changed.bind_closeout(cfg, auth, TARGET, ticket, until)
                cfg.attributes[key] = seal
                with pytest.raises(Denied):
                    plan.bind_closeout(cfg, auth, TARGET, ticket, until)
                del cfg.attributes[key]
                plan.bind_closeout(cfg, auth, TARGET, ticket, until)
                assert cfg.attributes.pop(key) == seal
                with pytest.raises(Denied):
                    plan.bind_closeout(config(), auth, TARGET, ticket, until)
            else:
                with pytest.raises(Denied):
                    plan.bind_closeout(cfg, auth, TARGET, ticket, until)
            assert key not in cfg.attributes
            return await super().change(action, ticket, previous, until)

    writer = Writer()
    base = hosted(CITATION, DISPATCH, adapter_pin(writer))
    plan = DispatchUpgrade(**vars(base), closeout_seal=seal)
    assert seal not in repr(plan) and digest(asdict(plan)) != digest(asdict(base))
    auth = writer.bind(tmp_path / "closeout.jsonl", plan)
    migration = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    assert asyncio.run(migration.run()).connections == 10
    assert auth.dispatch_bound and auth.revoked
    assert seal not in (tmp_path / "closeout.jsonl").read_text(encoding="utf-8")


def test_closeout_must_match_the_reviewed_transition_and_writer(tmp_path: Path) -> None:
    writer = Transition()
    pin = adapter_pin(writer)
    seal = digest("fixed registration")
    for index, (before, after, supplied) in enumerate(
        [(COMPARISON, CITATION, seal), (CITATION, DISPATCH, "f" * 64)]
    ):
        bad = DispatchUpgrade(
            **vars(hosted(before, after, pin)), closeout_seal=supplied
        )
        auth = writer.bind(tmp_path / f"reject-{index}.jsonl", bad)
        with pytest.raises(Denied):
            Coordinator(TARGET, auth, bad, writer, scope_pin=auth.scope.key)
    plan = DispatchUpgrade(**vars(hosted(CITATION, DISPATCH, pin)), closeout_seal=seal)
    auth = writer.bind(tmp_path / "missing.jsonl", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert run.uncertain == "upgrade" and auth.events[-1].action == "reconcile"
    assert writer.writes == ["pause", "suspend", "upgrade"]
    assert auth.revoked and not auth.dispatch_bound


def test_client_delivery_requires_exact_catalog_pair(tmp_path: Path) -> None:
    fixture = Transition()
    for n, (before, after) in enumerate(
        (
            (KEY_ORDER, DELIVERY),
            (DELIVERY, SCOPED),
            (replace(SCOPED, contract=KEY_ORDER.contract), DELIVERY),
            (replace(SCOPED, full=KEY_ORDER.full), DELIVERY),
            (replace(SCOPED, compact=KEY_ORDER.compact), DELIVERY),
            (SCOPED, replace(DELIVERY, contract=KEY_ORDER.contract)),
            (SCOPED, replace(DELIVERY, full=KEY_ORDER.full)),
            (SCOPED, replace(DELIVERY, compact=KEY_ORDER.compact)),
            (SCOPED, SEALED),
            (SEALED, DELIVERY),
            (replace(DELIVERY, contract=SCOPED.contract), SEALED),
            (replace(DELIVERY, full=SCOPED.full), SEALED),
            (replace(DELIVERY, compact=SCOPED.compact), SEALED),
            (DELIVERY, replace(SEALED, contract=SCOPED.contract)),
            (DELIVERY, replace(SEALED, full=SCOPED.full)),
            (DELIVERY, replace(SEALED, compact=SCOPED.compact)),
            (DELIVERY, RETRY),
            (RETRY, SEALED),
            (replace(SEALED, contract=DELIVERY.contract), RETRY),
            (replace(SEALED, full=DELIVERY.full), RETRY),
            (replace(SEALED, compact=DELIVERY.compact), RETRY),
            (SEALED, replace(RETRY, contract=DELIVERY.contract)),
            (SEALED, replace(RETRY, full=DELIVERY.full)),
            (SEALED, replace(RETRY, compact=DELIVERY.compact)),
            (SEALED, LEASE),
            (LEASE, RETRY),
            (replace(RETRY, contract=SEALED.contract), LEASE),
            (replace(RETRY, full=SEALED.full), LEASE),
            (replace(RETRY, compact=SEALED.compact), LEASE),
            (RETRY, replace(LEASE, contract=SEALED.contract)),
            (RETRY, replace(LEASE, full=SEALED.full)),
            (RETRY, replace(LEASE, compact=SEALED.compact)),
            (RETRY, OBSERVER),
            (OBSERVER, LEASE),
            (replace(LEASE, contract=RETRY.contract), OBSERVER),
            (replace(LEASE, full=RETRY.full), OBSERVER),
            (replace(LEASE, compact=RETRY.compact), OBSERVER),
            (LEASE, replace(OBSERVER, contract=RETRY.contract)),
            (LEASE, replace(OBSERVER, full=RETRY.full)),
            (LEASE, replace(OBSERVER, compact=RETRY.compact)),
            (LEASE, COMPARISON),
            (COMPARISON, OBSERVER),
            (replace(OBSERVER, contract=LEASE.contract), COMPARISON),
            (replace(OBSERVER, full=LEASE.full), COMPARISON),
            (replace(OBSERVER, compact=LEASE.compact), COMPARISON),
            (OBSERVER, replace(COMPARISON, contract=LEASE.contract)),
            (OBSERVER, replace(COMPARISON, full=LEASE.full)),
            (OBSERVER, replace(COMPARISON, compact=LEASE.compact)),
            (OBSERVER, CITATION),
            (CITATION, COMPARISON),
            (replace(COMPARISON, contract=OBSERVER.contract), CITATION),
            (replace(COMPARISON, full=OBSERVER.full), CITATION),
            (replace(COMPARISON, compact=OBSERVER.compact), CITATION),
            (COMPARISON, replace(CITATION, contract=OBSERVER.contract)),
            (COMPARISON, replace(CITATION, full=OBSERVER.full)),
            (COMPARISON, replace(CITATION, compact=OBSERVER.compact)),
            (COMPARISON, DISPATCH),
            (DISPATCH, CITATION),
            (replace(CITATION, contract=COMPARISON.contract), DISPATCH),
            (replace(CITATION, full=COMPARISON.full), DISPATCH),
            (replace(CITATION, compact=COMPARISON.compact), DISPATCH),
            (CITATION, replace(DISPATCH, contract=COMPARISON.contract)),
            (CITATION, replace(DISPATCH, full=COMPARISON.full)),
            (CITATION, replace(DISPATCH, compact=COMPARISON.compact)),
            (CITATION, REGISTERED),
            (REGISTERED, DISPATCH),
            (replace(DISPATCH, contract=CITATION.contract), REGISTERED),
            (replace(DISPATCH, full=CITATION.full), REGISTERED),
            (replace(DISPATCH, compact=CITATION.compact), REGISTERED),
            (DISPATCH, replace(REGISTERED, contract=CITATION.contract)),
            (DISPATCH, replace(REGISTERED, full=CITATION.full)),
            (DISPATCH, replace(REGISTERED, compact=CITATION.compact)),
            (DISPATCH, EXTENSION),
            (EXTENSION, REGISTERED),
            (replace(REGISTERED, contract=DISPATCH.contract), EXTENSION),
            (replace(REGISTERED, full=DISPATCH.full), EXTENSION),
            (replace(REGISTERED, compact=DISPATCH.compact), EXTENSION),
            (REGISTERED, replace(EXTENSION, contract=DISPATCH.contract)),
            (REGISTERED, replace(EXTENSION, full=DISPATCH.full)),
            (REGISTERED, replace(EXTENSION, compact=DISPATCH.compact)),
            (REGISTERED, OPERATOR_RECOVERY),
            (OPERATOR_RECOVERY, EXTENSION),
            (replace(EXTENSION, contract=REGISTERED.contract), OPERATOR_RECOVERY),
            (replace(EXTENSION, full=REGISTERED.full), OPERATOR_RECOVERY),
            (replace(EXTENSION, compact=REGISTERED.compact), OPERATOR_RECOVERY),
            (EXTENSION, replace(OPERATOR_RECOVERY, contract=REGISTERED.contract)),
            (EXTENSION, replace(OPERATOR_RECOVERY, full=REGISTERED.full)),
            (EXTENSION, replace(OPERATOR_RECOVERY, compact=REGISTERED.compact)),
            (EXTENSION, SEAL_RECOVERY),
            (SEAL_RECOVERY, OPERATOR_RECOVERY),
            (replace(OPERATOR_RECOVERY, contract=EXTENSION.contract), SEAL_RECOVERY),
            (replace(OPERATOR_RECOVERY, full=EXTENSION.full), SEAL_RECOVERY),
            (replace(OPERATOR_RECOVERY, compact=EXTENSION.compact), SEAL_RECOVERY),
            (OPERATOR_RECOVERY, replace(SEAL_RECOVERY, contract=EXTENSION.contract)),
            (OPERATOR_RECOVERY, replace(SEAL_RECOVERY, full=EXTENSION.full)),
            (OPERATOR_RECOVERY, replace(SEAL_RECOVERY, compact=EXTENSION.compact)),
            (OPERATOR_RECOVERY, THIRD_RECOVERY),
            (THIRD_RECOVERY, SEAL_RECOVERY),
            (replace(SEAL_RECOVERY, contract=THIRD_RECOVERY.contract), THIRD_RECOVERY),
            (replace(SEAL_RECOVERY, full=THIRD_RECOVERY.full), THIRD_RECOVERY),
            (replace(SEAL_RECOVERY, compact=THIRD_RECOVERY.compact), THIRD_RECOVERY),
            (SEAL_RECOVERY, replace(THIRD_RECOVERY, contract=SEAL_RECOVERY.contract)),
            (SEAL_RECOVERY, replace(THIRD_RECOVERY, full=SEAL_RECOVERY.full)),
            (SEAL_RECOVERY, replace(THIRD_RECOVERY, compact=SEAL_RECOVERY.compact)),
            (SEAL_RECOVERY, SEGMENTS),
            (SEGMENTS, THIRD_RECOVERY),
            (replace(THIRD_RECOVERY, contract=SEGMENTS.contract), SEGMENTS),
            (replace(THIRD_RECOVERY, full=SEGMENTS.full), SEGMENTS),
            (replace(THIRD_RECOVERY, compact=SEGMENTS.compact), SEGMENTS),
            (THIRD_RECOVERY, replace(SEGMENTS, contract=THIRD_RECOVERY.contract)),
            (THIRD_RECOVERY, replace(SEGMENTS, full=THIRD_RECOVERY.full)),
            (THIRD_RECOVERY, replace(SEGMENTS, compact=THIRD_RECOVERY.compact)),
        )
    ):
        # Even matching lifecycle receipts cannot authorize a different pair.
        plan = hosted(before, after, adapter_pin(fixture))
        auth = fixture.bind(tmp_path / f"mismatch-{n}.jsonl", plan)
        with pytest.raises(Denied):
            Coordinator(TARGET, auth, plan, fixture, scope_pin=auth.scope.key)
        assert not auth.events
    assert not fixture.writes and not list(tmp_path.glob("*.upgrade"))


def test_new_catalog_requires_separate_trusted_entry(tmp_path: Path) -> None:
    fixture = Transition()
    plan = hosted(AFTER, NEXT, adapter_pin(fixture))
    auth = fixture.bind(tmp_path / "direct.jsonl", plan)
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, NEXT.revision)
    for action, role in UPGRADE_ROLES.items():
        with pytest.raises(Denied):
            auth.issue(TARGET, role, Purpose.MIGRATE, auth.scope.valid_until, action)
    with pytest.raises(Denied):
        Coordinator(TARGET, auth, plan, fixture)
    with pytest.raises(Denied):
        Coordinator(TARGET, auth, plan, fixture, scope_pin=digest("wrong"))
    with pytest.raises(Denied):
        Coordinator(
            replace(TARGET, branch="br-other"),
            auth,
            plan,
            fixture,
            scope_pin=auth.scope.key,
        )
    candidate = replace(plan, before=OBSERVATION, after=PRODUCT)
    interval = replace(plan, before=PRODUCT, after=STANDING)
    review = replace(plan, before=STANDING, after=DISPOSITION)
    successor = replace(plan, before=INVENTORY_TRANSFER, after=REVIEW_TRANSFER)
    ordered = replace(plan, before=REVIEW_TRANSFER, after=KEY_ORDER)
    revised = replace(plan, before=KEY_ORDER, after=SCOPED)
    for n, other in enumerate(
        (
            PLAN,
            replace(plan, plan=digest("modified adapter")),
            replace(plan, after=RECOVERY),
            replace(plan, before=NEXT, after=replace(RECOVERY, full=NEXT.full)),
            replace(plan, before=RECOVERY, after=NEXT),
            replace(plan, after=replace(NEXT, compact=AFTER.compact)),
            replace(plan, after=replace(NEXT, compact=BEFORE.compact)),
            replace(plan, before=replace(AFTER, full=NEXT.full)),
            replace(plan, before=PROVIDER, after=PRODUCT),
            replace(plan, before=PRODUCT, after=OBSERVATION),
            replace(candidate, before=replace(OBSERVATION, full=PROVIDER.full)),
            replace(candidate, before=replace(OBSERVATION, compact=PROVIDER.compact)),
            replace(candidate, after=replace(PRODUCT, full=PROVIDER.full)),
            replace(candidate, after=replace(PRODUCT, compact=PROVIDER.compact)),
            replace(interval, before=OBSERVATION),
            replace(interval, before=STANDING, after=PRODUCT),
            replace(interval, before=replace(PRODUCT, full=STANDING.full)),
            replace(interval, before=replace(PRODUCT, compact=STANDING.compact)),
            replace(interval, after=replace(STANDING, full=PRODUCT.full)),
            replace(interval, after=replace(STANDING, compact=PRODUCT.compact)),
            replace(review, before=PRODUCT),
            replace(review, before=DISPOSITION, after=STANDING),
            replace(review, before=replace(STANDING, contract=PRODUCT.contract)),
            replace(review, before=replace(STANDING, full=PRODUCT.full)),
            replace(review, before=replace(STANDING, compact=PRODUCT.compact)),
            replace(review, after=replace(DISPOSITION, contract=PRODUCT.contract)),
            replace(review, after=replace(DISPOSITION, full=STANDING.full)),
            replace(review, after=replace(DISPOSITION, compact=STANDING.compact)),
            replace(successor, before=REVISIT),
            replace(successor, before=REVIEW_TRANSFER, after=INVENTORY_TRANSFER),
            replace(successor, before=replace(INVENTORY_TRANSFER, full=REVISIT.full)),
            replace(successor, after=replace(REVIEW_TRANSFER, compact=REVISIT.compact)),
            replace(ordered, before=INVENTORY_TRANSFER),
            replace(ordered, before=KEY_ORDER, after=REVIEW_TRANSFER),
            replace(ordered, before=replace(REVIEW_TRANSFER, full=REVISIT.full)),
            replace(ordered, after=replace(KEY_ORDER, compact=REVISIT.compact)),
            replace(revised, before=REVIEW_TRANSFER),
            replace(revised, before=SCOPED, after=KEY_ORDER),
            replace(revised, before=replace(KEY_ORDER, full=REVIEW_TRANSFER.full)),
            replace(revised, after=replace(SCOPED, compact=REVIEW_TRANSFER.compact)),
            replace(plan, recovery=plan.deployment),
        )
    ):
        rejected = fixture.bind(tmp_path / f"bad-{n}.jsonl", other)
        with pytest.raises(Denied):
            Coordinator(TARGET, rejected, other, fixture, scope_pin=rejected.scope.key)
        assert not rejected.events
    assert not fixture.writes and not list(tmp_path.glob("*.upgrade"))


@pytest.mark.parametrize("fault", ["", "peer", "upgrade", "restore"])
@pytest.mark.parametrize(
    "before,after",
    [
        (AFTER, NEXT),
        (NEXT, RECOVERY),
        (RECOVERY, LOOKUP),
        (LOOKUP, PROVIDER),
        (PROVIDER, OBSERVATION),
        (OBSERVATION, PRODUCT),
        (PRODUCT, STANDING),
        (STANDING, DISPOSITION),
        (DISPOSITION, INTAKE),
        (INTAKE, CONTINUATION),
        (CONTINUATION, CITED),
        (CITED, REVIEWED),
        (REVIEWED, TRANSFER),
        (TRANSFER, ACQUISITION),
        (ACQUISITION, DRAFT),
        (DRAFT, RECHECK),
        (RECHECK, RESUME),
        (RESUME, REVISIT),
        (REVISIT, INVENTORY_TRANSFER),
        (INVENTORY_TRANSFER, REVIEW_TRANSFER),
        (REVIEW_TRANSFER, KEY_ORDER),
        (KEY_ORDER, SCOPED),
        (SCOPED, DELIVERY),
        (DELIVERY, SEALED),
        (SEALED, RETRY),
        (RETRY, LEASE),
        (LEASE, OBSERVER),
        (OBSERVER, COMPARISON),
        (COMPARISON, CITATION),
        (CITATION, DISPATCH),
        (DISPATCH, REGISTERED),
        (REGISTERED, EXTENSION),
        (EXTENSION, OPERATOR_RECOVERY),
        (OPERATOR_RECOVERY, SEAL_RECOVERY),
        (SEAL_RECOVERY, THIRD_RECOVERY),
        (THIRD_RECOVERY, SEGMENTS),
    ],
)
def test_exact_order_before_single_claim(
    tmp_path: Path, fault: str, before: Catalog, after: Catalog
) -> None:
    fixture = Transition(fault)
    plan = hosted(before, after, adapter_pin(fixture))
    auth = fixture.bind(tmp_path / "first.jsonl", plan)
    run = Coordinator(TARGET, auth, plan, fixture, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        Coordinator(TARGET, auth, plan, fixture, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        auth.issue(
            TARGET, Role.OPERATOR, Purpose.MIGRATE, auth.scope.valid_until, "pause"
        )
    with pytest.raises(Denied):
        auth.claim_upgrade(TARGET, after.revision)
    if not fault:
        receipt = asyncio.run(run.run())
        assert receipt.connections == 10
        assert fixture.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert fixture.support == ["precheck", "controls", "postcheck", "switches"]
        assert (
            fixture.row.controls == ACTIVE
            and fixture.row.online
            and fixture.row.catalog == after
        )
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        if fault == "peer":
            assert fixture.writes == ["pause", "suspend"]
        else:
            assert fixture.writes[-1] == fault and fixture.writes.count(fault) == 1
            assert run.uncertain == fault and auth.events[-1].action == "reconcile"
            assert fixture.reads[-1] is Role.OWNER
    assert auth.revoked
    with pytest.raises(Denied):
        auth.issue(
            TARGET, Role.MIGRATION, Purpose.MIGRATE, auth.scope.valid_until, "upgrade"
        )
    assert len(list(tmp_path.glob("*.upgrade"))) == 1
    later = Transition()
    other = later.bind(tmp_path / "next.jsonl", plan)
    with pytest.raises(Denied):
        asyncio.run(
            Coordinator(TARGET, other, plan, later, scope_pin=other.scope.key).run()
        )
    assert not later.writes


def test_separate_recovery_requires_confirmed_previous_state(tmp_path: Path) -> None:
    # Seed an interrupted attempt and retain its permanent original claim.
    failed = Transition("upgrade")
    plan = hosted(LOOKUP, PROVIDER, adapter_pin(failed))
    journal = tmp_path / "initial.jsonl"
    first = failed.bind(journal, plan)
    with pytest.raises(Denied):
        asyncio.run(
            Coordinator(TARGET, first, plan, failed, scope_pin=first.scope.key).run()
        )
    original = next(tmp_path.glob("*.upgrade"))
    rows = [json.loads(line) for line in journal.read_bytes().splitlines()]
    prior = first.scope.key
    restore = digest("independent recovery")
    when = datetime.now(UTC) - timedelta(hours=2)
    for i, row in enumerate(rows):
        # The local issue event can precede the database clock reading.
        elapsed = i - len(rows) + 2
        row["utc"] = (when + timedelta(seconds=elapsed)).isoformat()
    rows[-1]["result"] = "denied"

    def seal(name: str, raw: bytes) -> str:
        (tmp_path / name).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def receipt(key: str, name: str, **changes: object) -> str:
        active = name == "final"
        record = dict.fromkeys(
            "acl roles lookup studies stopped data history grants proof checks".split(),
            digest("synthetic"),
        )
        return seal(
            f"{key}-{name}.json",
            json.dumps(
                {
                    **record,
                    "end": (
                        when
                        + timedelta(
                            minutes={"quiescent": 0, "reconcile": 1, "final": 2}[name]
                        )
                    ).isoformat(),
                    "catalog": asdict(LOOKUP),
                    "peers": [{"peers": 0, "changes": 0}] * 2,
                    "control": {
                        "queue": {
                            "claiming": active,
                            "accepting": active,
                            "revision": 2 if active else 1,
                        },
                        "cost": {"enabled": active},
                    },
                    **changes,
                }
            ).encode(),
        )

    proof = Reconciliation(
        prior,
        seal(
            f"{prior}.audit.jsonl",
            b"".join(json.dumps(row).encode() + b"\n" for row in rows),
        ),
        receipt(prior, "quiescent"),
        receipt(prior, "reconcile"),
        restore,
        receipt(restore, "final"),
        digest("new decision"),
        plan.recovery,
    )

    def attempt(pin: Reconciliation, actual: Reconciliation) -> None:
        fixture = Transition()
        candidate = replace(plan, recovery=digest(asdict(pin)))
        auth = fixture.bind(tmp_path / f"{uuid4()}.jsonl", candidate)
        try:
            run = Coordinator(
                TARGET,
                auth,
                candidate,
                fixture,
                scope_pin=auth.scope.key,
                reconciliation=actual,
            )
            asyncio.run(run.run())
        except Denied:
            assert not fixture.writes
            raise
        assert fixture.writes.count("upgrade") == 1

    for change in ("previous", "final", "journal", "decision"):
        changed = replace(proof, **{change: digest("wrong")})
        with pytest.raises(Denied):
            attempt(proof if change == "decision" else changed, changed)
    for value in (asdict(PROVIDER), {}, {"revision": LOOKUP.revision}):
        bad = replace(proof, readback=receipt(prior, "reconcile", catalog=value))
        with pytest.raises(Denied):
            attempt(bad, bad)
    past = (when - timedelta(seconds=1)).isoformat()
    stale = replace(proof, readback=receipt(prior, "reconcile", end=past))
    with pytest.raises(Denied):
        attempt(stale, stale)
    assert receipt(prior, "reconcile") == proof.readback
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    attempt(proof, proof)
    with pytest.raises(Denied):
        attempt(proof, proof)
    assert original.read_bytes() == prior.encode()
    assert len(list(tmp_path.glob("*.reconciled-upgrade"))) == 1


def test_backoff_is_bounded_by_live_authority_and_original_expiry() -> None:
    selected = replace(
        scope(),
        goal="GameMarketLens/Goal-3",
        environment="neon-production",
        revision=INTAKE.revision,
        contract=INTAKE.contract,
    )
    now = selected.valid_from + timedelta(seconds=30)
    checks = 0
    denied = False

    def verify() -> None:
        nonlocal checks
        checks += 1
        if denied and checks % 2 == 0:
            raise Denied

    async def wait(seconds: float) -> None:
        nonlocal now
        now += timedelta(seconds=seconds)

    def perform(n: int, fault: str = "") -> tuple[datetime, datetime]:
        def next_scope(at: datetime, end: datetime) -> Scope:
            return replace(
                selected,
                valid_from=at,
                valid_until=end + timedelta(seconds=int(fault == "time")),
                safety_receipt=selected.safety_receipt
                if fault == "stale"
                else digest("fresh"),
                target_hash=digest("foreign")
                if fault == "target"
                else selected.target_hash,
            )

        renewed = asyncio.run(
            renew(selected, n, verify, next_scope, clock=lambda: now, delay=wait)
        )
        return renewed.valid_from, renewed.valid_until

    first = now
    assert perform(1) == (first + timedelta(seconds=5), selected.valid_until)
    assert perform(2) == (first + timedelta(seconds=15), selected.valid_until)
    assert checks == 4
    assert perform(3) == (first + timedelta(seconds=30), selected.valid_until)
    assert perform(100) == (first + timedelta(seconds=90), selected.valid_until)
    assert checks == 8
    denied = True
    with pytest.raises(Denied):
        perform(4)
    assert checks == 10
    denied = False
    for count in (0, -1, True):
        with pytest.raises(Denied):
            perform(count)
    for fault in ("time", "target", "stale"):
        with pytest.raises(Denied):
            perform(1, fault)
    now = selected.valid_until - timedelta(seconds=5)
    with pytest.raises(Denied):
        perform(1)


@pytest.mark.parametrize(
    ("before_upgrade", "repeated", "connection_drop", "cited_pair"),
    [
        (False, False, False, False),
        (True, False, False, False),
        (True, True, False, False),
        (True, True, True, False),
        (True, False, False, True),
    ],
)
def test_interrupted_suspension_is_not_an_upgrade_retry(
    tmp_path: Path,
    before_upgrade: bool,
    repeated: bool,
    connection_drop: bool,
    cited_pair: bool,
) -> None:
    failed = Transition("blocked_clients" if before_upgrade else "suspend")
    old, new = (INTAKE, CONTINUATION) if before_upgrade else (DISPOSITION, INTAKE)
    if cited_pair:
        old, new = CONTINUATION, CITED
    plan = hosted(old, new, adapter_pin(failed))
    observed = "returned" if before_upgrade else "reconcile"
    journal = tmp_path / "attempt.jsonl"
    first = failed.bind(journal, plan)
    with pytest.raises(Denied):
        asyncio.run(
            Coordinator(TARGET, first, plan, failed, scope_pin=first.scope.key).run()
        )
    assert failed.writes == ["pause", "suspend"]
    original = next(tmp_path.glob("*.upgrade"))
    prior = first.scope.key
    restored = digest("new restore plan")
    when = datetime.now(UTC) - timedelta(hours=1)
    rows = [json.loads(line) for line in journal.read_bytes().splitlines()]
    if cited_pair:
        check = dict(rows[-1], ticket=uuid4().hex, operation="audit_read")
        rows[-1:-1] = [dict(check, result="issued"), check]
    for i, row in enumerate(rows):
        row["utc"] = (when + timedelta(seconds=i)).isoformat()
    # The real readback records the image and stops with a denied platform step.
    if before_upgrade:
        assert rows[-1]["operation"] == "quiescent" and rows[-1]["result"] == "denied"
    else:
        rows[-1]["result"] = "denied"

    def seal(name: str, raw: bytes) -> str:
        (tmp_path / name).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def log(entries: list[dict[str, str]]) -> str:
        return seal(
            f"{prior}.audit.jsonl",
            b"".join(json.dumps(r).encode() + b"\n" for r in entries),
        )

    def image(name: str, **changes: object) -> str:
        live = name != "reconcile"
        done = name == "final"
        revision = 8 if done else 7
        held = dict(accepting=False, claiming=False, revision=7)
        queue = dict(accepting=done, claiming=done, revision=revision)
        events = [dict(id=digest("pause"), queue=held)]
        if done:
            events.append(dict(id=digest("restore"), queue=queue))
        record: dict[str, object] = dict.fromkeys(
            (
                "acl roles grants data history checks proof studies lookup "
                "provider stopped event_history scanner_policy cycle"
            ).split(),
            digest("synthetic"),
        )
        elapsed = {"drain": 1, observed: 2, "final": 3}[name]
        clock = (when + timedelta(seconds=elapsed * 14)).isoformat()
        tables = {
            k: [1, digest([k, revision])]
            for k in (
                "closed_web_fee_control",
                "product_queue_control",
                "research_cost_control",
            )
        }
        tables["product_job_events"] = [revision, digest(events)]
        tables["reports"] = [2, digest("preserved")]
        key = restored if done or name == "returned" else prior
        if cited_pair or (before_upgrade and name == "drain"):
            record["supplement"] = dict(
                profiles=2 if cited_pair else 0,
                original=digest("origin"),
                proof=digest("review"),
                prior=digest("before"),
                normal_and_recovery_after=[[50, 500], [3, 12]] if cited_pair else None,
            )
        data = dict(
            **record,
            catalog=asdict(old),
            end=clock,
            control=dict(queue=queue, cost=dict(enabled=done, held=1)),
            peers=[dict(peers=int(live), changes=0)] * 2,
            events=events,
            ledger=dict(queue=[revision, done, done], site=[5, done]),
            meter=revision,
            tables=tables,
            schedule=clock if done else when.isoformat(),
            fee_enabled=True,
        )
        return seal(f"{key}-{name}.json", json.dumps({**data, **changes}).encode())

    proof = SuspensionRecovery(
        prior,
        log(rows),
        image("drain"),
        image(observed),
        restored,
        image("final"),
        digest("reviewed decision"),
        plan.recovery,
    )

    def attempt(pin: SuspensionRecovery | ReleaseRecovery | ConnectRecovery) -> None:
        adapter = Transition()
        proposal = replace(plan, recovery=digest(asdict(pin)))
        auth = adapter.bind(tmp_path / f"{uuid4()}.jsonl", proposal)
        run = Coordinator(
            TARGET,
            auth,
            proposal,
            adapter,
            scope_pin=auth.scope.key,
            reconciliation=pin,
        )
        try:
            asyncio.run(run.run())
        except Denied:
            assert not adapter.writes
            raise
        assert adapter.writes == ["pause", "suspend", "upgrade", "resume", "restore"]

    for bad in (
        [dict(rows[0], operation="upgrade"), *rows],
        [*rows[:-1], dict(rows[-1], result="verified")],
        [dict(rows[0], ticket=uuid4().hex), *rows[1:]],
        rows[2:],
    ):
        with pytest.raises(Denied):
            attempt(replace(proof, journal=log(bad)))
    assert log(rows) == proof.journal
    for delta in (
        dict(catalog=asdict(new)),
        dict(peers=[dict(peers=int(not before_upgrade), changes=0)] * 2),
        dict(provider=digest("drift")),
        dict(end=when.isoformat()),
    ):
        with pytest.raises(Denied):
            attempt(replace(proof, readback=image(observed, **delta)))
    assert image(observed) == proof.readback
    if cited_pair:
        with pytest.raises(Denied):
            attempt(replace(proof, journal=log([*rows[:-3], rows[-1]])))
        assert log(rows) == proof.journal
        with pytest.raises(Denied):
            attempt(replace(proof, readback=image(observed, supplement=None)))
        assert image(observed) == proof.readback
        with pytest.raises(Denied):
            attempt(replace(proof, final=image("final", supplement=None)))
        assert image("final") == proof.final
    if before_upgrade:
        for wrong in ({"profiles": 2}, {}, None):
            with pytest.raises(Denied):
                attempt(replace(proof, drain=image("drain", supplement=wrong)))
        assert image("drain") == proof.drain
        for step in ("upgrade", "reconcile"):
            with pytest.raises(Denied):
                forged = [*rows[:-1], dict(rows[-1], operation=step)]
                attempt(replace(proof, journal=log(forged)))
        assert log(rows) == proof.journal
    for final_change in (
        dict(ledger=dict(queue=[8, True, True], site=[6, True])),
        dict(studies=digest("drift")),
        dict(acl=digest("wrong")),
        dict(events=list[object]()),
        dict(tables=dict[str, object]()),
        dict(fee_enabled=False),
        dict(peers=[dict(peers=0, changes=0)] * 2),
    ):
        with pytest.raises(Denied):
            attempt(replace(proof, final=image("final", **final_change)))
    assert image("final") == proof.final
    assert not list(tmp_path.glob("*.reconciled-upgrade"))
    if repeated:
        # Recreate a second interruption with a nested read. Only the exact
        # fixed second claim and a contiguous pair of restored images qualify.
        middle = digest("second pre-upgrade hold")
        returned = digest("second restoration")
        slot = original.with_suffix(".reconciled-upgrade")
        earlier = json.loads((tmp_path / f"{restored}-final.json").read_bytes())
        prior, restored = middle, returned
        when += timedelta(minutes=5)
        nested = uuid4().hex
        second = [
            *rows[:-1],
            dict(rows[-1], ticket=nested, operation="audit_read", result="issued"),
            dict(rows[-1], ticket=nested, operation="audit_read"),
            rows[-1],
        ]
        used = rows[0]["ticket"]
        fresh = {r["ticket"]: uuid4().hex for r in second}
        for i, entry in enumerate(second):
            entry.update(
                scope=middle,
                ticket=fresh[entry["ticket"]],
                utc=(when + timedelta(seconds=i)).isoformat(),
            )
        second_key = log(second)

        def next_image(label: str, offset: int = 2, change: bool = False) -> str:
            image(label)
            base = middle if label == "drain" else returned
            path = tmp_path / f"{base}-{label}.json"
            current = json.loads(path.read_bytes())
            current["event_history"] = earlier["tables"]["product_job_events"]
            current["control"]["queue"]["revision"] += offset
            current["ledger"]["queue"][0] += offset
            current["tables"]["product_job_events"][0] += offset
            for name in ("product_job_events", "product_queue_control"):
                current["tables"][name][1] = digest([middle, name, current["control"]])
            current["tables"]["closed_web_fee_control"][1] = digest(
                ["rescheduled", current["schedule"]]
            )
            for event in current["events"]:
                event["queue"]["revision"] += offset
                event["id"] = digest([middle, event["id"]])
            if change:
                current["studies"] = digest("drift between plans")
            return seal(path.name, json.dumps(current).encode())

        def pair(offset: int = 2, change: bool = False) -> ReleaseRecovery:
            images = [
                next_image(s, offset, change) for s in ("drain", observed, "final")
            ]
            follow = SuspensionRecovery(
                middle,
                second_key,
                images[0],
                images[1],
                returned,
                images[2],
                digest("decision for second hold"),
                digest("renewed safeguards"),
            )
            return ReleaseRecovery(proof, follow)

        slot.write_bytes(digest("other attempt").encode())
        with pytest.raises(Denied):
            attempt(pair())
        slot.write_bytes(middle.encode())
        for offset, change in ((4, False), (2, True)):
            with pytest.raises(Denied):
                attempt(pair(offset, change))
        valid = pair()
        for invalid in (
            [dict(second[0], ticket=used), dict(second[1], ticket=used), *second[2:]],
            second[:-1],
            [*second[:-2], dict(second[-2], operation="upgrade"), second[-1]],
            [*second[:-2], dict(second[-2], result="verified"), second[-1]],
        ):
            with pytest.raises(Denied):
                attempt(
                    replace(
                        valid, observed=replace(valid.observed, journal=log(invalid))
                    )
                )
        assert log(second) == second_key
        assert not original.with_suffix(".release-upgrade").exists()
        if not connection_drop:
            attempt(valid)
            with pytest.raises(Denied):
                attempt(valid)
            assert original.with_suffix(".release-upgrade").is_file()
            assert slot.read_bytes() == middle.encode()
            assert original.read_bytes() == proof.previous.encode()
            return
        dropped = Transition("prewrite")
        renewed = replace(plan, recovery=digest(asdict(valid)))
        interrupted = tmp_path / "drop.jsonl"
        refused = dropped.bind(interrupted, renewed)
        with pytest.raises(Denied):
            asyncio.run(
                Coordinator(
                    TARGET,
                    refused,
                    renewed,
                    dropped,
                    scope_pin=refused.scope.key,
                    reconciliation=valid,
                ).run()
            )
        assert not dropped.writes and refused.revoked
        with pytest.raises(Denied):
            attempt(valid)
        missed = refused.scope.key
        assert original.with_suffix(".release-upgrade").read_text() == missed
        assert slot.read_bytes() == middle.encode()
        assert original.read_bytes() == proof.previous.encode()
        journal_rows = [
            json.loads(line) for line in interrupted.read_bytes().splitlines()
        ]
        assert len(journal_rows) == 14
        when += timedelta(minutes=5)
        for i, row in enumerate(journal_rows):
            row["utc"] = (when + timedelta(seconds=i)).isoformat()
        prior = missed
        body = json.loads((tmp_path / f"{returned}-final.json").read_bytes())
        body.update(
            event_history=body["tables"]["product_job_events"],
            events=[],
            supplement=json.loads((tmp_path / f"{middle}-drain.json").read_bytes())[
                "supplement"
            ],
            peers=[dict(peers=10, changes=0, new_connections=0, in_tx=0, not_idle=0)]
            * 2,
        )

        def stopped(extra: str = "", **delta: object) -> ConnectRecovery:
            controls = seal(
                f"{missed}-controls.json",
                json.dumps(
                    dict(body, end=(when + timedelta(seconds=7)).isoformat())
                ).encode(),
            )
            observed_image = dict(body, end=(when + timedelta(seconds=12)).isoformat())
            observed_image.update(delta)
            observation = seal(
                f"{missed}-reconcile.json", json.dumps(observed_image).encode()
            )
            comparison = seal(
                f"{missed}-comparison.json",
                json.dumps(
                    dict(
                        observed=digest(observed_image), step="pause", result="unknown"
                    )
                ).encode(),
            )
            dial = (
                "outcome Operator wait=30s connection_lost SQLSTATE=- "
                "sql_started=False stage=connect cause=connection_lost "
                "preflight=2ms dns=4ms connect=5012ms"
            )
            transcript = f"""receipt {missed}-plan recorded
inspect baseline time
fresh closed Owner verified
receipt {missed}-baseline base
state baseline observed
verified baseline unchanged
inspect precheck time
fresh closed Migration verified
fresh closed Owner verified
receipt {missed}-precheck matched
state precheck observed
verified precheck unchanged
inspect controls time
fresh closed Operator verified
fresh closed Owner verified
receipt {missed}-controls {controls}
state controls observed
runtime witnesses controls verified
verified controls unchanged
{dial}
inspect reconcile time
fresh closed Owner wait=30s verified SQLSTATE=-
receipt {missed}-reconcile {observation}
state reconcile unchanged
receipt {missed}-comparison {comparison}
independent observation only unknown no further actions
end pause 0 closed
held Denied database_migration.py 458
exit=1 stderr-chars=0
"""
            if extra in (
                "tls",
                "authentication",
                "connection_lost_with_context",
                "permission",
                "tls_timeout",
                "compute_wake",
            ):
                transcript = transcript.replace("connection_lost", extra)
            elif extra == "sql":
                transcript = transcript.replace("sql_started=False", "sql_started=True")
            elif extra:
                transcript += extra
            transport = seal(f"{missed}-transport.log", transcript.encode())
            miss = Miss(
                missed, log(journal_rows), transport, controls, observation, comparison
            )
            return ConnectRecovery(valid, (miss,), digest("separate stop decision"))

        for bad_connection in (
            "sql",
            "write once pause",
            "HOSTING suspend",
            "tls",
            "authentication",
            "connection_lost_with_context",
            "permission",
        ):
            with pytest.raises(Denied):
                attempt(stopped(bad_connection))
        for drift in (
            dict(events=[1]),
            dict(fee_enabled=False),
            dict(studies=digest("drift")),
            dict(peers=[dict(body["peers"][0], in_tx=1)] * 2),
            dict(control=dict(queue=dict(revision=22))),
        ):
            with pytest.raises(Denied):
                attempt(stopped(**drift))
        accepted = stopped()
        for wrong_row in (
            dict(ticket=used),
            dict(operation="upgrade"),
            dict(result="verified"),
        ):
            forged = [*journal_rows[:-1], dict(journal_rows[-1], **wrong_row)]
            with pytest.raises(Denied):
                attempt(
                    replace(
                        accepted,
                        attempts=(replace(accepted.attempts[0], journal=log(forged)),),
                    )
                )
        assert stopped() == accepted
        assert not accepted.after(original).exists()
        original_miss = missed
        # Cross the former two-successor boundary with separate closed
        # attempts. Restarts cannot claim any consumed slot again.
        for transient in ("tls_timeout", "compute_wake", "", ""):
            stopped_again = Transition("prewrite")
            followup = replace(plan, recovery=digest(asdict(accepted)))
            follow_log = tmp_path / f"{uuid4()}.jsonl"
            following = stopped_again.bind(follow_log, followup)
            with pytest.raises(Denied):
                asyncio.run(
                    Coordinator(
                        TARGET,
                        following,
                        followup,
                        stopped_again,
                        scope_pin=following.scope.key,
                        reconciliation=accepted,
                    ).run()
                )
            assert not stopped_again.writes and following.revoked
            assert accepted.after(original).read_text() == following.scope.key
            with pytest.raises(Denied):
                attempt(accepted)
            missed = following.scope.key
            prior = missed
            journal_rows = [
                json.loads(entry) for entry in follow_log.read_bytes().splitlines()
            ]
            assert len(journal_rows) == 14
            when += timedelta(minutes=2)
            for i, recorded in enumerate(journal_rows):
                recorded["utc"] = (when + timedelta(seconds=i)).isoformat()
            appended = stopped(transient)
            accepted = replace(accepted, attempts=accepted.attempts + appended.attempts)
            with pytest.raises(Denied):
                attempt(appended)
        with pytest.raises(Denied):
            attempt(replace(accepted, attempts=accepted.attempts * 2))
        assert not accepted.after(original).exists()
        attempt(accepted)
        with pytest.raises(Denied):
            attempt(replace(accepted, decision=digest("cannot reset consumption")))
        assert accepted.after(original).is_file()
        assert original.with_suffix(".release-upgrade").read_text() == original_miss
        assert slot.read_bytes() == middle.encode()
        assert original.read_bytes() == proof.previous.encode()
        return
    attempt(proof)
    with pytest.raises(Denied):
        attempt(proof)
    assert original.read_bytes() == prior.encode()
    assert next(tmp_path.glob("*.reconciled-upgrade")).is_file()


def test_complete_flow(tmp_path: Path) -> None:
    auth = Authority(scope(), tmp_path / "run.jsonl")
    fixture = Fixture()
    controller = Coordinator(TARGET, auth, PLAN, fixture)
    receipt = asyncio.run(controller.run())
    assert fixture.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert (
        fixture.row.online
        and fixture.row.worker_ready
        and fixture.row.controls == ACTIVE
    )
    assert receipt.fees == FEES and receipt.connections == len(fixture.reads) == 10
    requests = auth.events[::2]
    assert [e.action for e in requests] == list(UPGRADE_ROLES)[:-1]
    assert len({e.ticket for e in requests}) == 15
    assert all(e.outcome in (Outcome.OK, Outcome.ACK) for e in auth.events[1::2])
    with pytest.raises(Denied):
        asyncio.run(controller.run())


@pytest.mark.parametrize("step", ["pause", "suspend", "upgrade", "resume", "restore"])
def test_unknown_requires_fresh_observation_and_stays_fenced(
    tmp_path: Path, step: str
) -> None:
    fixture = Fixture(step)
    auth = Authority(scope(), tmp_path / "first.jsonl")
    run = Coordinator(TARGET, auth, PLAN, fixture)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert fixture.writes[-1] == step and fixture.writes.count(step) == 1
    assert run.uncertain == step and fixture.reads[-1] is Role.OWNER
    assert (
        auth.events[-1].action == "reconcile"
        and auth.events[-3].outcome is Outcome.UNKNOWN
    )
    assert run.last_read is not None and run.last_read.catalog == fixture.row.catalog
    # Even a new task with a fresh permit and an apparently old preimage
    # cannot reopen a claimed target/revision in the custody directory.
    next_auth = Authority(scope(), tmp_path / "later.jsonl")
    other = Fixture()
    with pytest.raises(Denied):
        asyncio.run(Coordinator(TARGET, next_auth, PLAN, other).run())
    assert not other.writes


@pytest.mark.parametrize(
    "fault",
    [
        "loss",
        "peer",
        "reused",
        "expired",
        "risk",
        "pending",
        "unauthorized",
        "role",
        "wrong_goal",
        "contract",
        "fee",
    ],
)
def test_stop_before_unsafe_action(tmp_path: Path, fault: str) -> None:
    fixture = Fixture(fault)
    selection = scope()
    if fault == "expired":
        selection = replace(
            selection, valid_until=datetime.now(UTC) + timedelta(seconds=200)
        )
    if fault == "unauthorized":
        selection = replace(selection, target_hash=digest("wrong-target"))
    if fault == "role":
        selection = replace(selection, roles=(Role.OWNER,))
    if fault == "wrong_goal":
        selection = replace(selection, goal="other")
    if fault == "risk":
        fixture.row = replace(fixture.row, risk=1)
    if fault == "pending":
        fixture.row = replace(fixture.row, pending=1)
    if fault == "contract":
        fixture.row = replace(fixture.row, catalog=AFTER)
    if fault == "fee":
        fixture.row = replace(fixture.row, fees=digest("drift"))
    with pytest.raises(Denied):
        auth = Authority(selection, tmp_path / "one.jsonl")
        asyncio.run(Coordinator(TARGET, auth, PLAN, fixture).run())
    expected = {"loss": ["pause", "suspend", "upgrade"], "peer": ["pause", "suspend"]}
    assert fixture.writes == expected.get(fault, [])

"""Single reviewed SC134 data change. No credentials, transport or commit.

A controlled migration supplies the verified connection, authorization digest
and independently read Operator interval. The two extra normal profile draws
are usable only after a separate enrolment. Never attach to an open cycle.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.storage.postgresql import intake_catalog
from game_market_intel.storage.postgresql.standing_history import Interval
from game_market_intel.storage.postgresql.standing_observation import UNITS
from tools.database_diagnostics import Denied
from tools.database_plan import checksum, digest


@dataclass(frozen=True, repr=False)
class Amendment:
    registration: UUID
    owner: UUID
    application: str
    original: str
    decision: str
    study: str
    gap: str
    authority: str
    security: str
    compatibility: str
    previous: Interval

    @property
    def pin(self) -> str:
        return digest(
            (
                "standing-profile-delta-v1",
                str(self.registration),
                str(self.owner),
                self.application,
                self.original,
                self.decision,
                self.study,
                self.gap,
                self.authority,
                self.security,
                self.compatibility,
                self.previous.commitment,
                UNITS,
                2,
                2,
            )
        )

    def check(self, reviewed: str, now: datetime) -> None:
        require_utc(now)
        refs = (
            self.application,
            self.original,
            self.decision,
            self.study,
            self.gap,
            self.authority,
            self.security,
            self.compatibility,
            reviewed,
        )
        prior = self.previous
        if (
            type(self.owner) is not UUID
            or not self.owner.int
            or type(self.registration) is not UUID
            or self.registration.version != 4
            or self.owner == self.registration
            or not all(map(checksum, refs))
            or len(set(refs)) != len(refs)
            or type(prior) is not Interval
            or Interval.model_validate_json(prior.model_dump_json()) != prior
            or not prior.stopped
            or prior.withdrawn
            or prior.cycle != 1
            or prior.ends <= now
            or sorted(row.lane for row in prior.history)
            != ["name", "name", "profile", "profile"]
            or any(not row.closed for row in prior.history)
            or prior.reserved != (22, 5_836_800)
            or reviewed != self.pin
        ):
            raise Denied

    def remainder(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """Normal and separately reserved recovery ceilings, including companions."""
        requests = size = 0
        for lane, _, normal, _, http, amount in UNITS:
            count = normal + (2 if lane == "profile" else 0)
            requests += count * http
            size += count * amount
        used, allocated = self.previous.reserved
        recovery = (
            sum(r * h for _, _, _, r, h, _ in UNITS),
            sum(r * b for _, _, _, r, _, b in UNITS),
        )
        return (requests - used, size - allocated), recovery

    def confirm(self, installed: Interval, approval: str, now: datetime) -> None:
        """Compare the first independent read after atomic enrolment, before work."""
        self.check(self.pin, now)
        if (
            Interval.model_validate_json(installed.model_dump_json()) != installed
            or installed.cycle != 2
            or installed.stopped
            or installed.withdrawn
            or installed.deadline <= now
            or installed.ends != self.previous.ends
            or installed.approval != approval
            or installed.supplement != self.pin
            or installed.history != self.previous.history
        ):
            raise Denied


_FIRST = text("""
SELECT i.execution_permit
FROM gmi.provider_intervals i
JOIN gmi.provider_scopes s USING(execution_permit)
JOIN gmi.provider_scope_stops z USING(execution_permit)
WHERE i.execution_permit=:original AND i.cycle=1 AND i.decision=:decision
  AND s.request=:registration AND s.owner_id=:owner AND s.application=:app
  AND i.study=:study AND i.gap=:gap AND i.ends=:ends AND s.deadline=:deadline
  AND i.actor=s.actor AND i.ends>clock_timestamp()
  AND NOT EXISTS(SELECT FROM gmi.provider_intervals
                 WHERE decision=i.decision AND cycle>1)
  AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                 WHERE decision=i.decision)
  AND NOT EXISTS(SELECT FROM gmi.provider_intake_rules
                 WHERE original=i.execution_permit OR proof=:proof)
""")
_CHARGES = text("""
SELECT o.ordinal,o.observation,o.lane,o.http,o.bytes_reserved
FROM gmi.provider_observations o
JOIN gmi.provider_draws d USING(execution_permit,ordinal,observation)
JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
WHERE o.execution_permit=:original AND o.recovery IS NULL
  AND EXISTS(SELECT FROM gmi.provider_turn_facts f
             WHERE f.request=d.request AND f.stage='closed')
ORDER BY o.ordinal
""")

_COLUMNS = "(original, proof, first_cycle, profiles)"
_TABLE = "gmi.provider_intake_rules"
_OWNER = "gmi_auth_function_owner"
_RULE = text("""
SELECT original,proof,first_cycle,profiles FROM gmi.provider_intake_rules
WHERE original=:original OR proof=:proof
""")


def _params(a: Amendment) -> dict[str, object]:
    return dict(
        original=a.original,
        registration=a.registration,
        decision=a.decision,
        owner=a.owner,
        app=a.application,
        study=a.study,
        gap=a.gap,
        ends=a.previous.ends,
        deadline=a.previous.deadline,
        proof=a.pin,
    )


def _validate(c: Connection, a: Amendment, reviewed: str) -> None:
    now, locked = c.exec_driver_sql(
        "SELECT clock_timestamp(), current_user=session_user "
        "AND current_setting('transaction_isolation')='read committed' "
        "AND pg_try_advisory_xact_lock(18413,15)"
    ).one()
    if not locked:
        raise Denied
    a.check(reviewed, now)
    intake_catalog.verify_upgrade(c)
    c.exec_driver_sql(f"SET LOCAL ROLE {_OWNER}")
    params = _params(a)
    if c.scalar(_FIRST, params) != a.original:
        raise Denied
    if c.scalar(
        text(
            "SELECT count(*) FROM gmi.provider_draws WHERE execution_permit=:original"
        ),
        params,
    ) != len(a.previous.history):
        raise Denied
    if list(c.execute(_CHARGES, params).tuples()) != [
        (r.ordinal, r.observation, r.lane, r.http, r.bytes) for r in a.previous.history
    ]:
        raise Denied


def install(c: Connection, amendment: Amendment, *, reviewed: str) -> None:
    """Only inside the reviewed Migration transaction, before outer verification.

    The schema owner lends column INSERT to the internal policy principal
    solely within this transaction. Neither a login nor an application service
    receives privileges. No commit point can expose the temporary grant.
    """
    if not c.in_transaction() or type(amendment) is not Amendment:
        raise Denied
    with c.begin_nested():
        _validate(c, amendment, reviewed)
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(f"GRANT INSERT {_COLUMNS} ON {_TABLE} TO {_OWNER}")
        c.exec_driver_sql(f"SET LOCAL ROLE {_OWNER}")
        params = _params(amendment)
        result = c.execute(
            text(
                f"INSERT INTO {_TABLE} {_COLUMNS} "
                "SELECT :original,:proof,2,2 WHERE clock_timestamp()<:ends"
            ),
            params,
        )
        if result.rowcount != 1 or c.execute(_RULE, params).one() != (
            amendment.original,
            reviewed,
            2,
            2,
        ):
            raise Denied
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(f"REVOKE INSERT {_COLUMNS} ON {_TABLE} FROM {_OWNER}")
        c.exec_driver_sql("RESET ROLE")
        intake_catalog.verify_upgrade(c)

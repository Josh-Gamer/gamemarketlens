"""Single SC163 successor to two withdrawn protocols. No change to old rows."""

from hashlib import sha256

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.core import encoded, wire
from game_market_intel.research_reports.quality_pair.experiment_batch import output_caps
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    COMBINED,
    CombinedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.storage.postgresql import (
    evaluation_panel_gates as gates,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_history as history,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_markers as markers,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_read as reader,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Foreign keys to study and ticket, both uniqueness constraints, RLS and
# the singleton primary key remain in place. No new enrollment privilege.
STORAGE = f"""
ALTER TABLE gmi.evaluation_panel_r2
    DROP CONSTRAINT evaluation_panel_r2_singleton_check,
    ADD CONSTRAINT evaluation_panel_protocol CHECK(
        (singleton=1 AND protocol_hash='{PROTOCOL}') OR
        (singleton=2 AND protocol_hash='{COMBINED}'));
"""


def link() -> str:
    # BEGIN ATOMIC has physical dependencies. Replace only its insert.
    _, sep, body = markers.STORAGE.partition(
        "CREATE FUNCTION gmi.evaluation_panel_link"
    )
    if not sep:
        raise ValueError("Missing private enrollment.")
    body = replace_once(
        body, "owner_id,study,ticket,", "singleton,owner_id,study,ticket,"
    )
    body = replace_once(body, "VALUES (u,s,t,", "VALUES (2,u,s,t,")
    return "CREATE OR REPLACE FUNCTION gmi.evaluation_panel_link" + replace_once(
        body, PROTOCOL, COMBINED
    )


def references() -> str:
    prior = markers._EXPECTED
    expected = replace_once(prior, "g.singleton=1", "g.singleton=2")
    expected = replace_once(expected, PROTOCOL, COMBINED)
    if expected.count("sealed-panel-r2:") != 3:
        raise ValueError("Unexpected marker domains.")
    expected = expected.replace("sealed-panel-r2:", "sealed-panel-r3:")
    gateway = markers.gateway()
    if gateway.count(prior) != 3 or gateway.count("CREATE FUNCTION ") != 2:
        raise ValueError("Unexpected marker readers.")
    return gateway.replace(prior, expected).replace(
        "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION "
    )


def custody() -> str:
    # The original raw research ledger remains the independently supplied pin.
    # Bind the prior closed charge and new purpose to that very same parent.
    sql = replace_once(
        history.definitions(), "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION"
    )
    return replace_once(
        sql,
        f"g.protocol_hash='{PROTOCOL}'",
        f"""g.singleton=2 AND g.protocol_hash='{COMBINED}'
      AND EXISTS (
        SELECT FROM gmi.evaluation_panel_r2 former
        JOIN gmi.evaluation_plans previous ON previous.study=former.study
        JOIN gmi.evaluation_rosters next_plan ON next_plan.study=g.study
        WHERE former.singleton=1 AND former.owner_id=g.owner_id
          AND former.old_study=g.old_study AND former.old_task=g.old_task
          AND former.ledger_pin=g.ledger_pin AND former.research_paid=g.research_paid
          AND previous.withdrawn<=next_plan.opens
          AND former.approval<>g.approval AND former.seal<>g.seal
          AND former.history_pin<>g.history_pin
          AND former.projection_pin<>g.projection_pin
          AND gmi.evaluation_panel_excluded(who,g.old_study,g.old_task) IS NOT NULL)""",
    )


def read() -> str:
    sql = replace_once(
        reader.gateway(), "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION"
    )
    return replace_once(
        sql,
        "'withdrawn',p.withdrawn,'heads',heads)",
        """'withdrawn',p.withdrawn,'heads',heads,
        'excluded',gmi.evaluation_panel_excluded(p_owner,prior_study,prior_task))""",
    )


def prior(sql: str) -> str:
    sql = replace_once(
        sql,
        f"='{PROTOCOL}')",
        f"IN ('{PROTOCOL}','{COMBINED}'))",
    )
    return replace_once(
        sql,
        f"g.protocol_hash='{PROTOCOL}'",
        f"g.singleton=2 AND g.protocol_hash='{COMBINED}'",
    )


def _wire(prompt: str, *, combined: bool) -> str:
    schema = CombinedResponse if combined else LinkedResponse
    value = wire(prompt, "", schema, output_caps()[-1]).wire
    value.update(background=False, store=False)
    if combined and canonical_sha256(["private-combined-v3", value, UNIT]) != COMBINED:
        raise ValueError("Unreviewed combined ballot.")
    del value["instructions"], value["input"]
    return encoded(value).replace("'", "''")


def reserve(sql: str) -> str:
    # Preserve all other SC162 wire, metadata, nonce and dispatch checks.
    original = gates._envelope()
    old = _prompt("experiment_review") + "\n" + _prompt("experiment_relations")
    new = _prompt("experiment_combined")
    envelope = replace_once(
        original, _wire(old, combined=False), _wire(new, combined=True)
    )
    envelope = replace_once(
        envelope, sha256(old.encode()).hexdigest(), sha256(new.encode()).hexdigest()
    )
    envelope = replace_once(
        envelope,
        "='LinkedResponse'",
        " IN ('LinkedResponse','CombinedResponse')",
    )
    return replace_once(sql, original, envelope.replace("R2 ", "R3 "))

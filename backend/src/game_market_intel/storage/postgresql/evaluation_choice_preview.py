"""SC167. One fresh preview slot, fenced from the retired R5 preview."""

from game_market_intel.storage.postgresql import evaluation_panel_preview as sc166
from game_market_intel.storage.postgresql.evaluation_panel_choice import with_exclusion
from game_market_intel.storage.postgresql.evaluation_panel_history import LEDGER
from game_market_intel.storage.postgresql.evaluation_panel_preview import READ as READ
from game_market_intel.storage.postgresql.evaluation_panel_replacement import CLOSED
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Retain the old default, immutable row, policies and grants. Only an
# explicit insert into slot 2 can satisfy the new reader and private link.
STORAGE = """
ALTER TABLE gmi.evaluation_panel_preview
    DROP CONSTRAINT evaluation_panel_preview_singleton_check,
    ADD CONSTRAINT evaluation_panel_preview_singleton_check
        CHECK(singleton IN (1,2));
"""

INSERT = replace_once(sc166.INSERT, "owner_id,study,", "singleton,owner_id,study,")
INSERT = replace_once(INSERT, "VALUES (:owner,", "VALUES (2,:owner,")

_SCOPE = replace_once(sc166._SCOPE, "g.singleton=4", "g.singleton=5")
_SCOPE = replace_once(_SCOPE, "WHERE singleton=5", "WHERE singleton=6")
_SCOPE = replace_once(
    _SCOPE,
    "WHERE pin.owner_id=:owner",
    """JOIN gmi.evaluation_plans retired ON retired.study=g.study
        AND retired.owner_id=g.owner_id AND retired.withdrawn<=pin.born
    WHERE pin.singleton=2 AND pin.owner_id=:owner
      AND EXISTS (SELECT FROM gmi.evaluation_panel_preview old
          WHERE old.singleton=1 AND old.owner_id=pin.owner_id
            AND old.ledger_pin=pin.ledger_pin
            AND old.study NOT IN (pin.study,pin.ticket)
            AND old.ticket NOT IN (pin.study,pin.ticket) AND old.seal<>pin.seal
            AND old.history_pin<>pin.history_pin
            AND old.projection_pin<>pin.projection_pin
            AND old.decision<>pin.decision)""",
)
ADMITTED = replace_once(sc166.ADMITTED, sc166._SCOPE, _SCOPE)


def gateway() -> str:
    # Keep the independent transaction, study_terms, shared exclusion lock,
    # read-only research projection and closing eligibility check from SC166.
    sql = replace_once(
        sc166.gateway(), "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION "
    )
    old = replace_once(CLOSED, ":seal", "pin.old_seal")
    old = replace_once(old, ":decision", "pin.decision")
    sql = replace_once(
        sql,
        old,
        f"""gmi.evaluation_citation_excluded(
          g.owner_id,g.old_study,g.old_task)->>'decision'=pin.decision
      AND g.ledger_pin=(SELECT ({LEDGER})
          FROM (SELECT g.owner_id AS who,g.old_study AS prior_study,
                       g.old_task AS prior_task,
                       g.research_paid AS expected_paid) pins)""",
    )
    pins = sc166._SCOPE.replace(":", "p_")
    if sql.count(pins) != 3:
        raise ValueError("Unexpected preview fences.")
    sql = sql.replace(pins, _SCOPE.replace(":", "p_"))
    sql = replace_once(
        sql,
        "WHERE g.singleton=4 AND g.owner_id=p_owner AND pin.seal=p_seal;",
        """WHERE g.singleton=5 AND pin.singleton=2
      AND g.owner_id=p_owner AND pin.seal=p_seal;""",
    )
    return with_exclusion(sql)

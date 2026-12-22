"""Require an independent, in-time client return before closing a product slot.

Build all three writes from the original authenticated receipt predicate.
The staged commitment is not a delivery and therefore cannot unblock another
draw. No changes to control, reservation, observation or withdrawal authority.
"""

from game_market_intel.storage.postgresql import standing_intake as intake
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

PRESENT = intake.FINISH.replace("receive", "present")[:-1] + ",text,text,text,text)"
CONFIRM = "provider_confirm_delivery(uuid,uuid,text,text,text,text,text,text)"
_SOURCE = "CREATE FUNCTION gmi.provider_receive_task("
_LANE = "        AND o.lane=t.lane"
_WRITE = f"""    INSERT INTO gmi.provider_deliveries({intake._COLUMNS})
    SELECT t.execution_permit,t.ordinal,d.observation,p_receipt,t.parent"""


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_presentations (
    execution_permit text NOT NULL,
    ordinal integer NOT NULL,
    observation text NOT NULL UNIQUE,
    receipt text NOT NULL UNIQUE CHECK(receipt ~ '{PIN}' AND receipt<>'{ZERO}'),
    parent uuid NOT NULL UNIQUE,
    original text CHECK(original ~ '{PIN}' AND original<>'{ZERO}'),
    review text CHECK(review ~ '{PIN}' AND review<>'{ZERO}'),
    challenge text PRIMARY KEY CHECK(challenge ~ '{PIN}' AND challenge<>'{ZERO}'),
    expected text NOT NULL UNIQUE CHECK(expected ~ '{PIN}' AND expected<>'{ZERO}'),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(review IS NULL OR original IS NOT NULL),
    CHECK(expected NOT IN (observation,receipt,challenge)),
    UNIQUE(execution_permit,ordinal),
    FOREIGN KEY(execution_permit,ordinal,parent)
        REFERENCES gmi.provider_tasks(execution_permit,ordinal,parent),
    FOREIGN KEY(execution_permit,ordinal,observation)
        REFERENCES gmi.provider_observations(execution_permit,ordinal,observation)
);
{_protect("provider_presentations")}
CREATE TABLE gmi.provider_confirmations (
    challenge text PRIMARY KEY REFERENCES gmi.provider_presentations,
    received text NOT NULL UNIQUE CHECK(received ~ '{PIN}' AND received<>'{ZERO}'),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("provider_confirmations")}
"""


def previous() -> str:
    prefix, body = intake.service().split(_SOURCE)
    if "$submit$;" not in prefix or body.count(_WRITE) != 1:
        raise ValueError("Unrecognized authenticated receipt.")
    return _SOURCE + body


def receive(*, restore: bool = False) -> str:
    sql = replace_once(
        previous(), _SOURCE, _SOURCE.replace("CREATE", "CREATE OR REPLACE")
    )
    if restore:
        return sql
    return replace_once(sql, _LANE, _LANE + " AND t.lane NOT IN ('name','profile')")


def _bounded(sql: str) -> str:
    sql = replace_once(sql, "RETURNS boolean", "RETURNS timestamptz")
    sql = replace_once(
        sql,
        "DECLARE a gmi.provider_scopes%ROWTYPE;",
        "DECLARE a gmi.provider_scopes%ROWTYPE; cutoff timestamptz;",
    )
    return replace_once(
        sql,
        "    RETURN true;",
        """    SELECT least(t.deadline,o.expires,d.valid_until,a.deadline,i.ends)
      INTO STRICT cutoff FROM gmi.provider_tasks t
      JOIN gmi.provider_draws d USING(execution_permit,ordinal,parent)
      JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
      JOIN gmi.provider_intervals i USING(execution_permit)
      WHERE t.parent=p_parent AND d.observation=p_observation;
    IF cutoff IS NULL OR clock_timestamp()>=cutoff THEN
        RAISE EXCEPTION 'Delivery deadline passed';
    END IF;
    RETURN cutoff;""",
    )


def present() -> str:
    sql = _bounded(previous())
    sql = replace_once(sql, _SOURCE, _SOURCE.replace("receive", "present"))
    sql = sql.replace(intake.FINISH, PRESENT)
    sql = replace_once(
        sql,
        "p_observation text,p_receipt text)",
        """p_observation text,p_receipt text,
    p_original text,p_review text,p_challenge text,p_expected text)""",
    )
    sql = replace_once(
        sql,
        _WRITE,
        f"""    INSERT INTO gmi.provider_presentations({intake._COLUMNS},
            original,review,challenge,expected)
    SELECT t.execution_permit,t.ordinal,d.observation,p_receipt,t.parent,
           p_original,p_review,p_challenge,p_expected""",
    )
    return replace_once(
        sql,
        _LANE,
        _LANE
        + """
        AND left(p_challenge,1)=CASE WHEN p_review IS NULL THEN '0' ELSE '1' END
        AND ((t.lane='profile' AND p_original IS NOT NULL)
          OR (t.lane='name' AND p_original IS NULL AND p_review IS NULL))
        AND NOT EXISTS(SELECT FROM gmi.provider_deliveries b
                       WHERE b.parent=t.parent)""",
    )


def confirm() -> str:
    sql = replace_once(
        previous(), _SOURCE, "CREATE FUNCTION gmi.provider_confirm_delivery("
    )
    sql = sql.replace(intake.FINISH, CONFIRM)
    sql = replace_once(
        sql,
        "p_parent uuid,p_intent text,p_observation text,p_receipt text)",
        "p_challenge text,p_client text,p_review text)",
    )
    sql = replace_once(
        sql,
        "DECLARE a gmi.provider_scopes%ROWTYPE;\nBEGIN",
        """DECLARE a gmi.provider_scopes%ROWTYPE;
    p_parent uuid; p_intent text; p_observation text; p_receipt text;
BEGIN
    SELECT t.parent,t.intent,b.observation,b.receipt
      INTO STRICT p_parent,p_intent,p_observation,p_receipt
      FROM gmi.provider_presentations b
      JOIN gmi.provider_tasks t USING(execution_permit,ordinal,parent)
      WHERE b.execution_permit=p_scope AND b.challenge=p_challenge
        AND b.expected=p_client AND t.lane IN ('name','profile')
        AND (b.review IS NULL OR b.review=p_review)
        AND b.inserted_xid<>pg_current_xact_id() AND b.recorded<=clock_timestamp();""",
    )
    sql = replace_once(
        sql,
        "    RETURN true;",
        """    INSERT INTO gmi.provider_confirmations(challenge,received)
    VALUES(p_challenge,p_client);
    RETURN true;""",
    )
    return _bounded(sql)

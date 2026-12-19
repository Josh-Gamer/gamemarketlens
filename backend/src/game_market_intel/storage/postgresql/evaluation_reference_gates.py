"""Bind continued studies before claim, source access and model confirmation.

Only a fully reviewed, versioned packet can request this path. A legacy
packet cannot acquire a paid reference. Recording an existing liability
does not call these new-activity gates.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

DELIVERY = "evaluation_delivery(uuid,uuid,uuid,text,text,uuid,text,text,text,text,text)"


def _registration(sql: str, packet: str) -> str:
    return replace_once(
        sql,
        f"{packet}->>'version'='paired-registration-v1'",
        f"""(({packet}->>'version'='paired-registration-v1'
              AND NOT ({packet} ? 'continuation'))
           OR ({packet}->>'version'='paired-continuation-v1'
              AND jsonb_typeof({packet}->'continuation')='object'
              AND jsonb_array_length({packet}#>'{{continuation,operations}}')=2
              AND ({packet}#>>'{{continuation,until}}')::timestamptz
                  =(batch->>'closes')::timestamptz
              AND ({packet}#>>'{{continuation,ticket}}')::uuid
                  <>({packet}#>>'{{continuation,origin}}')::uuid))""",
    )


def stage(sql: str) -> str:
    return _registration(sql, "v")


def register(sql: str) -> str:
    return _registration(sql, "wire")


def claim(sql: str) -> str:
    return replace_once(
        sql,
        "token:=gen_random_uuid();",
        """PERFORM gmi.evaluation_prefix_count(who,task);
    token:=gen_random_uuid();""",
    )


def fence(sql: str) -> str:
    # evaluation_check_contact, including final dispatch confirmation,
    # and the source worker share this lock and fencing check.
    return replace_once(
        sql,
        "THEN RAISE EXCEPTION 'Stale custody or worker'; END IF;",
        """THEN RAISE EXCEPTION 'Stale custody or worker'; END IF;
    PERFORM gmi.evaluation_prefix_count(who,task);""",
    )


def deliver(sql: str) -> str:
    return replace_once(
        sql,
        "IF purpose='claim' THEN",
        """PERFORM gmi.evaluation_prefix_count(who,panel_id);
    IF purpose='claim' THEN""",
    )

"""Narrow queue-fence additions to the admitted current SQL definitions.

Historical migration inputs are unchanged. The successor must freeze the exact
transformed catalog before production; this local installer does not activate it.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

# Fixed function signatures and SQL, never request-controlled identifiers.
HOOKS = (
    (
        "daily_product_operation(uuid,uuid,text,text,uuid,boolean)",
        "    PERFORM gmi.require_product_job_execution(p_owner,p_attempt,true);\n",
    ),
    (
        "record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint)",
        "    PERFORM gmi.require_product_job_execution(p_owner,p_attempt,false);\n",
    ),
    (
        "model_queue_command(uuid,text,uuid,text)",
        "    PERFORM gmi.require_product_job_operation(\n"
        "        p_owner,p_kind,p_operation,p_action IN ('enter','claim'));\n",
    ),
    (
        "research_cost_command(uuid,uuid,text,text,jsonb,bigint)",
        "    IF p_action<>'inspect' THEN\n"
        "        PERFORM gmi.require_product_job_operation(\n"
        "            p_owner,'research',p_operation,\n"
        "            p_action IN ('reserve','dispatch'));\n"
        "    END IF;\n",
    ),
    (
        "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)",
        "    IF p_action<>'inspect' THEN\n"
        "        PERFORM gmi.require_product_job_operation(\n"
        "            p_owner,'strategy',p_run,\n"
        "            p_action IN ('reserve','dispatch','complete'));\n"
        "    END IF;\n",
    ),
    (
        "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)",
        "    IF p_action<>'inspect' THEN\n"
        "        PERFORM gmi.require_product_job_operation(\n"
        "            p_owner,'translation',p_attempt,\n"
        "            p_action IN ('reserve','dispatch','complete'));\n"
        "    END IF;\n",
    ),
    (
        "report_translation_version_command(uuid,text,uuid,text,uuid,jsonb,jsonb,"
        "bigint,bytea,text,text)",
        "    IF p_action<>'inspect' THEN\n"
        "        PERFORM gmi.require_product_job_operation(\n"
        "            p_owner,'translation',p_attempt,\n"
        "            p_action IN ('reserve','dispatch','complete'));\n"
        "    END IF;\n",
    ),
    (
        "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)",
        "    IF p_observation IS NULL THEN\n"
        "        PERFORM gmi.require_product_job_operation(\n"
        "            p_owner,p_kind,p_operation,true);\n"
        "    END IF;\n",
    ),
    (
        "joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)",
        "    IF p_action NOT IN ('observe','finish','close') AND NOT COALESCE(\n"
        "        p_action='permit' AND p_stream='igdb' AND p_key='revoke',false) THEN\n"
        "        PERFORM gmi.require_product_job_source(p_owner,p_run,'joint');\n"
        "    END IF;\n",
    ),
    (
        "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)",
        "    IF p_purpose='report' AND p_action IN ('enter','claim') THEN\n"
        "        PERFORM gmi.require_product_job_source(\n"
        "            p_owner,p_operation,'report');\n"
        "    END IF;\n",
    ),
    (
        "source_dispatch_guard(uuid,uuid,text,text,text,boolean)",
        "    IF p_family='report' AND NOT p_cleanup THEN\n"
        "        PERFORM gmi.require_product_job_source(\n"
        "            p_owner,p_operation,'report');\n"
        "    END IF;\n",
    ),
)


def install(connection: Connection) -> None:
    """Caller holds migration authority and owns the transaction/role lifetime."""
    for signature, hook in HOOKS:
        predecessor = body(connection, signature)
        if "gmi.require_product_job_" in predecessor:
            raise ValueError("Product execution hook already installed.")
        updated = replace_once(predecessor, "\nBEGIN\n", "\nBEGIN\n" + hook)
        connection.execute(text(updated))

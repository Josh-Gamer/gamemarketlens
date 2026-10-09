"""SC21 reorders existing model mutations without changing their permissions.

Read-only inspect branches retain their original owner-only locking. These exact
predecessor rewrites preserve all authentication, binding, risk and cost checks;
the complete successor catalog freezes both body and ACL evidence.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

SIGNATURES = (
    ("research_cost_command(uuid,uuid,text,text,jsonb,bigint)", False),
    ("research_trial_window(uuid,uuid,text)", False),
    ("record_model_execution(uuid,text,uuid,text,jsonb,jsonb)", False),
    ("release_model_execution(uuid,text,uuid)", False),
    ("abandon_model_request(uuid,text,uuid,text,jsonb)", False),
    ("model_queue_command(uuid,text,uuid,text)", False),
    ("research_cost_availability(uuid)", False),
    (
        "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)",
        True,
    ),
    (
        "report_translation_version_command("
        "uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea,text,text)",
        True,
    ),
    (
        "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)",
        True,
    ),
)


OWNER_SIGNATURES = (
    "research_trial_discovery_command(uuid,uuid,uuid,text,uuid,text,integer,boolean)",
    "research_trial_manifest(uuid,uuid,text,jsonb)",
    "joint_source_command(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)",
)
OWNER_PREFIX = (
    "    PERFORM gmi.password_policy_lock();\n"
    "    IF p_owner IS NOT NULL AND p_owner IS NOT DISTINCT FROM\n"
    "        NULLIF(current_setting('app.current_user_id',true),'')::uuid THEN\n"
    "        PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;\n"
    "    END IF;\n"
)


def ordered_commands(connection: Connection) -> None:
    """Freeze model and source entry ordering without changing authorization."""
    for signature, has_inspect in SIGNATURES:
        body = connection.scalar(
            text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
            {"signature": "gmi." + signature},
        )
        if not isinstance(body, str):
            raise ValueError("Model lock-order predecessor unavailable.")
        prefix = (
            "    IF p_action<>'inspect' THEN\n"
            "        PERFORM gmi.lock_daily_product_execution(p_owner);\n"
            "    END IF;\n"
            if has_inspect
            else "    PERFORM gmi.lock_daily_product_execution(p_owner);\n"
        )
        reordered = replace_once(body, "\nBEGIN\n", "\nBEGIN\n" + prefix)
        connection.execute(text(reordered))

    # Publication already holds its owner before validating the shared trial.
    # Source admission uses that same order without joining the model fee lock.
    for signature in OWNER_SIGNATURES:
        body = connection.scalar(
            text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
            {"signature": "gmi." + signature},
        )
        if not isinstance(body, str):
            raise ValueError("Source lock-order predecessor unavailable.")
        connection.execute(
            text(replace_once(body, "\nBEGIN\n", "\nBEGIN\n" + OWNER_PREFIX))
        )

    # A membership write can acquire an owner FK lock. Take that owner before
    # the trial too; retain the operator-only function and all grant/revoke gates.
    body = connection.scalar(
        text(
            "SELECT pg_get_functiondef("
            "'gmi.configure_private_research(text,uuid,uuid)'::regprocedure)"
        )
    )
    if not isinstance(body, str):
        raise ValueError("Membership lock-order predecessor unavailable.")
    body = replace_once(
        body,
        "\nBEGIN\n",
        "\nBEGIN\n    PERFORM gmi.password_policy_lock();\n",
    )
    trial_lock = (
        "    SELECT * INTO trial FROM gmi.research_trials "
        "WHERE trial_id=p_trial FOR UPDATE;"
    )
    connection.execute(
        text(
            replace_once(
                body,
                trial_lock,
                "    PERFORM user_id FROM gmi.users "
                "WHERE user_id=p_owner FOR UPDATE;\n" + trial_lock,
            )
        )
    )

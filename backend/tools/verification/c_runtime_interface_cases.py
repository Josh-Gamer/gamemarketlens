"""Actual restricted-role C entry checks, not successor catalog/worker proof."""

from contextlib import contextmanager
from difflib import unified_diff
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.news_runtime_interfaces import (
    INTERFACES,
    install,
)
from tools.verification.product_jobs_pg import function_inventory

TABLES = (
    "news_collection_runs",
    "news_collection_events",
    "news_collection_projections",
    "saved_news_outcomes",
    "news_model_operations",
)
READ = text("SELECT gmi.read_product_job_checkpoint(:owner,:request)")


@contextmanager
def runtime(c):
    assert c.scalar(text("SELECT current_user")) == "gmi_auth_function_owner"
    c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    try:
        assert c.scalar(text("SELECT current_user")) == "gmi_authenticated_runtime"
        yield
    finally:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")


def verify(c):
    before = function_inventory(c)
    # A drift at the last interface must stop before granting the first one.
    with c.begin_nested() as fault:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{INTERFACES[-1]} TO gmi_operator_runtime"
        )
        changed = function_inventory(c)
        try:
            install(c)
        except ValueError as error:
            assert str(error) == "News runtime interface predecessor differs."
        else:
            raise AssertionError("A drifted runtime interface was accepted")
        assert function_inventory(c) == changed
        fault.rollback()
    assert function_inventory(c) == before
    install(c)
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    after = function_inventory(c)
    assert after.keys() == before.keys()
    for signature, old in before.items():
        new = after[signature]
        if signature not in INTERFACES:
            assert new == old
            continue
        assert new[1] == old[1] == "gmi_auth_function_owner"
        assert new[3] is True and new[4] == old[4]
        assert new[0].replace(" SECURITY DEFINER\n", "") == old[0].replace(
            " SECURITY DEFINER\n", ""
        ), (
            signature,
            "".join(unified_diff(old[0].splitlines(True), new[0].splitlines(True))),
        )
        assert set(new[2][1:-1].split(",")) == {
            "gmi_auth_function_owner=X/gmi_auth_function_owner",
            "gmi_authenticated_runtime=X/gmi_auth_function_owner",
        }
        for role in (
            "gmi_authenticated_runtime",
            "gmi_operator_runtime",
            "gmi_preauth_runtime",
            "gmi_auth_runtime",
            "gmi_password_revalidation_runtime",
        ):
            assert c.scalar(
                text("SELECT has_function_privilege(:role,:signature,'EXECUTE')"),
                dict(role=role, signature="gmi." + signature),
            ) is (role == "gmi_authenticated_runtime")
    for table in TABLES:
        for role in ("gmi_authenticated_runtime", "gmi_operator_runtime"):
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                assert (
                    c.scalar(
                        text("SELECT has_table_privilege(:role,:table,:privilege)"),
                        dict(role=role, table="gmi." + table, privilege=privilege),
                    )
                    is False
                )
    # Execute the actual SQL as runtime: permission is present but absent
    # account/session/job custody still refuses every new entry point.
    for signature in INTERFACES:
        name, arguments = signature[:-1].split("(")
        types = arguments.split(",")
        assert all(
            item in {"uuid", "integer", "text", "bytea", "bigint", "boolean"}
            for item in types
        )
        statement = text(
            "SELECT gmi."
            + name
            + "("
            + ",".join("NULL::" + item for item in types)
            + ")"
        )
        with runtime(c):
            try:
                with c.begin_nested():
                    c.execute(statement).all()
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001", (signature, error.orig.sqlstate)
            else:
                raise AssertionError("Unbound runtime entry was accepted: " + name)
    assert function_inventory(c) == after
    return [
        "fourteen C runtime functions only; ten become definers with unchanged bodies",
        "last-interface ACL drift stops before grants; all other functions unchanged",
        "five C tables remain inaccessible to runtime/operator; other roles ungranted",
        "fourteen runtime SQL entries reject absent account/session/job custody",
    ]


def checkpoint(c, p, content):
    with runtime(c):
        assert bytes(c.scalar(READ, p)) == content
        try:
            with c.begin_nested():
                c.scalar(READ, p | dict(owner=uuid4()))
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Another owner's checkpoint was disclosed")
    return "restricted runtime reads its bound C checkpoint and rejects another owner"

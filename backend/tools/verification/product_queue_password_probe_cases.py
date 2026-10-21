"""Real task-PostgreSQL checks for the shared fresh-observation branch."""

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.password_revalidation_probe import (
    SIGNATURE,
    probe_source,
)
from tools.verification.native_identity_pg import snapshot_data

CALL = "SELECT gmi.check_password_revalidation(:o,:r,:c,:s,:d)"
CLAIM = "SELECT gmi.claim_password_revalidation(:o,:r,:c,:s,:d)"


def verify(resources, prepared):
    admin, _runtime, _url, _roles, _receiver, checker, _owners = resources
    proofs = prepared[0]
    with admin.connect() as c:
        client = c.scalar(
            text("SELECT client_id FROM gmi.password_revalidation_policy")
        )
        source = c.scalar(
            text(
                "SELECT prosrc FROM pg_proc WHERE oid="
                "'gmi.claim_password_revalidation(uuid,uuid,text,uuid,bytea)'::regprocedure"
            )
        )
        actual, owner, security, config = c.execute(
            text(
                "SELECT prosrc,pg_get_userbyid(proowner),prosecdef,proconfig "
                "FROM pg_proc WHERE oid=CAST(:signature AS regprocedure)"
            ),
            dict(signature="gmi." + SIGNATURE),
        ).one()
        assert actual == probe_source(source)
        assert owner == "gmi_password_function_owner" and security is True
        assert config == ["search_path=pg_catalog, gmi, pg_temp"]
        allowed = c.execute(
            text(
                "SELECT pg_get_userbyid(a.grantee),a.privilege_type,a.is_grantable "
                "FROM pg_proc p CROSS JOIN LATERAL aclexplode(p.proacl) a "
                "WHERE p.oid=CAST(:signature AS regprocedure) ORDER BY 1"
            ),
            dict(signature="gmi." + SIGNATURE),
        ).all()
        assert allowed == [
            ("gmi_password_function_owner", "EXECUTE", False),
            ("gmi_password_revalidation_runtime", "EXECUTE", False),
        ]

    def values(proof):
        return dict(
            o=proof.owner,
            r=uuid4(),
            c=client,
            s=proof.session,
            d=proof.credential_digest,
        )

    before = snapshot_data(admin)
    first, second = values(proofs[0]), values(proofs[1])
    with checker.connect() as c:
        for change, outcome in (
            ({}, "fresh"),
            ({"c": "wrong-client"}, "unavailable"),
            ({"d": b"z" * 32}, "invalid_session"),
            ({"s": uuid4()}, "invalid_session"),
            ({"o": proofs[1].owner}, "invalid_session"),
            ({"r": None}, "unavailable"),
        ):
            assert c.scalar(text(CALL), first | change) == {"outcome": outcome}
            c.rollback()

    # Keep an actual shared mutex open, proving a different account can check
    # concurrently while the unchanged write/claim path still waits for it.
    with checker.connect() as a, checker.connect() as b:
        assert a.scalar(text(CALL), first) == {"outcome": "fresh"}
        b.execute(text("SET LOCAL lock_timeout='250ms'"))
        b.execute(text("SET LOCAL statement_timeout='1s'"))
        assert b.scalar(text(CALL), second) == {"outcome": "fresh"}
        b.rollback()
        b.execute(text("SET LOCAL lock_timeout='250ms'"))
        try:
            b.scalar(text(CLAIM), second)
        except DBAPIError as error:
            assert getattr(error.orig, "sqlstate", None) == "55P03"
        else:
            raise AssertionError("Exclusive claim ignored the shared mutex.")
        finally:
            b.rollback()
            a.rollback()
    assert snapshot_data(admin) == before
    return [
        "shared probe retains every frozen predecessor fresh-path guard",
        "only existing password runtime can execute probe; no direct table grant",
        "client/request/session/digest/owner rejection without data changes",
        "different-account probes overlap; original exclusive claim remains excluded",
    ]

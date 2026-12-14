"""Closed application lookup inventory. No direct runtime table permissions."""

from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

# Reference an existing unresolved permit. A new ticket never replaces it.
# The incident is unique even after withdrawal, cleanup or expiry.
PIN = "^[a-f0-9]{64}$"
ZERO = "0" * 64


def storage() -> str:
    return f"""
CREATE TABLE gmi.lookup_orders (
    request uuid PRIMARY KEY,
    origin uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_source_calls(permit),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    application text NOT NULL UNIQUE CHECK(application ~ '{PIN}'),
    assignment text NOT NULL UNIQUE CHECK(assignment ~ '{PIN}'),
    clearance text NOT NULL UNIQUE CHECK(clearance ~ '{PIN}'),
    history text NOT NULL CHECK(history ~ '{PIN}'),
    operation text NOT NULL UNIQUE CHECK(operation ~ '{PIN}'),
    mandate text NOT NULL CHECK(mandate ~ '{PIN}'),
    executor text NOT NULL CHECK(executor ~ '{PIN}'),
    custodian text NOT NULL CHECK(custodian ~ '{PIN}' AND custodian<>executor),
    deployment text NOT NULL CHECK(deployment ~ '^[0-9a-f]{{40}}$'),
    subject integer NOT NULL CHECK(subject>0),
    actor text NOT NULL CHECK(actor ~ '{PIN}'),
    authorized timestamptz NOT NULL CHECK(isfinite(authorized)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline)
        AND authorized<deadline AND deadline<=authorized+interval '10 minutes'),
    cleanup_seconds integer NOT NULL CHECK(cleanup_seconds BETWEEN 4 AND 299),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("lookup_orders")}
CREATE TABLE gmi.lookup_facts (
    request uuid NOT NULL REFERENCES gmi.lookup_orders(request),
    ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 24),
    stage text NOT NULL CHECK(stage IN (
        'reserved','issuing','granted','validating','validated','querying',
        'observed','cleanup','revoking','closed','rejected','cancelled','unknown',
        'withdrawn','receiving','sealed','recovering','unavailable',
        'claim','revoked','uncertain','destroyed')),
    proof text NOT NULL CHECK(proof ~ '{PIN}' AND proof<>'{ZERO}'),
    permit uuid UNIQUE REFERENCES gmi.research_trial_discovery(permit_id),
    worker text CHECK(worker ~ '{PIN}'),
    CHECK((stage IN ('issuing','validating','querying','revoking'))
           =(permit IS NOT NULL)),
    CHECK((stage IN ('receiving','sealed','recovering','unavailable',
        'claim','revoked','uncertain','destroyed'))=(worker IS NOT NULL)),
    bound text NOT NULL CHECK(bound ~ '{PIN}' AND bound<>'{ZERO}'),
    stamp timestamptz NOT NULL CHECK(isfinite(stamp)),
    expires timestamptz CHECK(isfinite(expires)),
    recorded timestamptz NOT NULL CHECK(isfinite(recorded) AND stamp<=recorded),
    recorded_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    PRIMARY KEY(request,ordinal),
    UNIQUE(request,stage),
    UNIQUE(request,proof),
    UNIQUE(request,recorded_xid),
    CHECK((stage IN ('receiving','granted','validated'))=(expires IS NOT NULL))
);
{_protect("lookup_facts")}
CREATE TABLE gmi.lookup_cells (
    request uuid PRIMARY KEY REFERENCES gmi.lookup_orders(request),
    envelope bytea CHECK(octet_length(envelope) BETWEEN 29 AND 4124)
);
{_protect("lookup_cells", "envelope")}
"""

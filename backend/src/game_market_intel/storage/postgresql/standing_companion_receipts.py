"""Candidate metadata for independent identity and image receipt verification.

Only a presentation can insert a proof. The original body, image and
session secrets never enter this relation. No catalog installs it here.
"""

from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO


def storage() -> str:
    return f"""
CREATE TABLE gmi.provider_companion_receipts (
    challenge text PRIMARY KEY REFERENCES gmi.provider_presentations ON DELETE RESTRICT,
    manifest_id uuid NOT NULL
        REFERENCES gmi.joint_identity_manifests ON DELETE RESTRICT,
    scope_sha256 text NOT NULL CHECK(scope_sha256 ~ '{PIN}' AND scope_sha256<>'{ZERO}'),
    fetched timestamptz CHECK(isfinite(fetched)),
    kind text CHECK(kind IN ('artwork','cover','screenshot')),
    received integer CHECK(received BETWEEN 1 AND 3145728),
    wire_digest text CHECK(wire_digest ~ '{PIN}' AND wire_digest<>'{ZERO}'),
    safe_bytes integer CHECK(safe_bytes BETWEEN 1 AND 3145728),
    safe_digest text CHECK(safe_digest ~ '{PIN}' AND safe_digest<>'{ZERO}'),
    published_bytes integer CHECK(published_bytes BETWEEN 1 AND 3145728),
    published_digest text
        CHECK(published_digest ~ '{PIN}' AND published_digest<>'{ZERO}'),
    product_receipt text CHECK(product_receipt ~ '{PIN}' AND product_receipt<>'{ZERO}'),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(num_nonnulls(fetched,kind,received,wire_digest,safe_bytes,safe_digest,
          published_bytes,published_digest,product_receipt)=
          CASE left(challenge,1) WHEN '2' THEN 0 WHEN '3' THEN 9 ELSE -1 END)
);
{_protect("provider_companion_receipts")}
"""


SAVE = """
    INSERT INTO gmi.provider_companion_receipts(
        challenge,manifest_id,scope_sha256,fetched,kind,received,wire_digest,
        safe_bytes,safe_digest,published_bytes,published_digest,product_receipt)
    VALUES(p_challenge,p_manifest,p_digest,p_fetched,p_kind,p_received,p_wire,
        p_safe_bytes,p_safe,p_published_bytes,p_published,p_product);
"""


# Lock the original manifest, then check the current image claim without
# consuming another one. Both calls execute inside the authenticated write.
GUARD = """
    IF left(p_challenge,1) IN ('2','3') THEN
        SELECT least(cutoff,m.expires_at,CASE WHEN t.lane='prepared'
                        THEN m.verified_at+interval '15 minutes' ELSE m.expires_at END)
          INTO STRICT cutoff
          FROM gmi.provider_presentations b
          JOIN gmi.provider_tasks t USING(execution_permit,ordinal,parent)
          JOIN gmi.provider_draws d USING(execution_permit,ordinal,parent,observation)
          JOIN gmi.provider_turn_facts f ON f.request=d.request AND f.stage='closed'
          JOIN gmi.provider_companion_receipts k USING(challenge)
          JOIN gmi.joint_identity_manifests m USING(manifest_id)
          JOIN gmi.research_trial_manifests r USING(manifest_id)
          WHERE b.challenge=p_challenge AND b.parent=p_parent
            AND b.execution_permit=p_scope AND b.observation=p_observation
            AND b.inserted_xid=k.inserted_xid AND m.owner_user_id=p_owner
            AND r.trial_id=p_trial AND NOT m.revoked AND m.scope_sha256=k.scope_sha256
            AND m.verified_at<=b.recorded AND m.verified_at<=clock_timestamp()
            AND m.scope#>>'{research_object,canonical_source}'='IGDB'
            AND m.scope#>>'{research_object,canonical_source_id}'=d.game::text
            AND m.scope#>>'{research_object,revision}'=r.revision::text
            AND ((t.lane='identity' AND d.purpose='identity'
                   AND m.verified_at>=f.recorded AND k.fetched IS NULL)
              OR (t.lane='prepared' AND d.purpose='image'
                   AND d.visual_channel='prepared' AND d.visual_permit=k.manifest_id
                   AND d.visual_proof=k.scope_sha256 AND k.fetched>=f.recorded
                   AND k.fetched<=b.recorded))
          FOR UPDATE OF m;
        IF left(p_challenge,1)='3' AND (
            SELECT gmi.prepared_identity_visual(p_trial,k.manifest_id,k.scope_sha256,
                       d.game,p_parent,false)
              FROM gmi.provider_companion_receipts k
              JOIN gmi.provider_draws d ON d.parent=p_parent
              WHERE k.challenge=p_challenge) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Image permission expired'; END IF;
    END IF;
"""

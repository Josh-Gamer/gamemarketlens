"""SC131. Existing image permissions before and after one durable claim.

The SQL arguments are internal expressions fixed at migration time. The
handoff must never create a visual admission, write a claim or renew a lease.
Only the original image service consumes after reservation and keeper readiness.
"""


def guard(
    owner: str,
    trial: str,
    game: str,
    parent: str,
    permit: str,
    channel: str,
    proof: str,
    consumed: str,
) -> str:
    """False requires an unused slot. True requires its exact session proof.

    NULL permits either state during inspection. Dispatch requires True.
    Cleanup and response settlement do not depend on this business guard.
    """
    return f"""
    EXISTS (
      SELECT FROM (VALUES (
          ({owner})::uuid,({trial})::uuid,({game})::integer,({parent})::uuid,
          ({permit})::uuid,({channel})::text,({proof})::text,({consumed})::boolean
      )) AS vis(uid,trial_ref,game_id,claim_id,permit_id,kind,digest,used)
      WHERE vis.uid=nullif(current_setting('app.current_user_id',true),'')::uuid
        AND vis.claim_id<>vis.permit_id AND vis.game_id>0
        AND '00000000-0000-0000-0000-000000000000'::uuid
            NOT IN (vis.claim_id,vis.permit_id)
        AND vis.digest ~ '^[0-9a-f]{{64}}$' AND vis.digest<>repeat('0',64)
        AND gmi.password_business_guard(vis.uid) IS TRUE
        AND gmi.private_research_member(vis.uid,vis.trial_ref) IS TRUE
        AND CASE
          WHEN vis.kind='prepared' THEN EXISTS (
            SELECT FROM gmi.joint_identity_manifests art
              JOIN gmi.research_trial_manifests link_art USING(manifest_id)
              LEFT JOIN gmi.prepared_identity_visual_claims prior_art
                USING(manifest_id)
            WHERE art.manifest_id=vis.permit_id AND art.owner_user_id=vis.uid
              AND link_art.trial_id=vis.trial_ref AND NOT art.revoked
              AND art.scope_sha256=vis.digest
              AND art.verified_at<=clock_timestamp()
              AND clock_timestamp()<least(art.expires_at,
                  art.verified_at+interval '15 minutes')
              AND NOT EXISTS(SELECT FROM jsonb_array_elements(
                  art.scope->'binding_exclusions') blocked
                  WHERE blocked->>'stream'='igdb')
              AND (SELECT count(*)=1 AND bool_and(
                  src->>'provider_id'=vis.game_id::text AND (
                    (art.scope#>>'{{research_object,canonical_source}}'='IGDB'
                      AND art.scope#>>'{{research_object,canonical_source_id}}'
                          =vis.game_id::text AND src->>'method'='canonical_igdb')
                    OR (art.scope#>>'{{research_object,canonical_source}}'
                          IN ('Wikidata','Steam')
                      AND src->>'method'='official_cross_id')))
                FROM jsonb_array_elements(art.scope->'bindings') src
                WHERE src->>'stream'='igdb')
              AND CASE WHEN prior_art.manifest_id IS NULL
                  THEN vis.used IS NOT TRUE
                  ELSE vis.used IS NOT FALSE AND gmi.prepared_identity_visual(
                      vis.trial_ref,vis.permit_id,vis.digest,vis.game_id,
                      vis.claim_id,false) IS TRUE END)
          WHEN vis.kind IN ('web','pdf') THEN EXISTS (
            SELECT FROM gmi.saved_report_visual_admissions saved_art
            CROSS JOIN LATERAL (SELECT CASE WHEN vis.kind='web'
              THEN saved_art.web_outcome ELSE saved_art.pdf_outcome END AS outcome,
              CASE WHEN vis.kind='web' THEN saved_art.web_cache IS NULL
                   ELSE saved_art.pdf_cache IS NULL END AS vacant) receipt_art
            WHERE saved_art.admission_id=vis.permit_id AND receipt_art.vacant
              AND saved_art.owner_user_id=vis.uid AND NOT saved_art.closed
              AND saved_art.starts_at<=clock_timestamp()
              AND clock_timestamp()<saved_art.ends_at
              AND saved_art.configuration->>'canonical_sha256'=vis.digest
              AND saved_art.configuration->>'game_id'=vis.game_id::text
              AND saved_art.configuration->>(vis.kind||'_preparations')='1'
              AND CASE WHEN saved_art.claims ? vis.kind
                  THEN vis.used IS NOT FALSE
                    AND receipt_art.outcome->>'state'='preparing'
                    AND receipt_art.outcome->>'claim'=vis.claim_id::text
                    AND clock_timestamp()<
                        (receipt_art.outcome->>'deadline')::timestamptz
                    AND gmi.saved_report_visual_command(
                        saved_art.configuration,vis.kind,vis.claim_id,false) IS TRUE
                  ELSE vis.used IS NOT TRUE AND receipt_art.outcome IS NULL
                    AND gmi.require_saved_artwork_original(
                        saved_art.report_id,vis.digest,true) IS TRUE END)
          ELSE false END
    )
"""

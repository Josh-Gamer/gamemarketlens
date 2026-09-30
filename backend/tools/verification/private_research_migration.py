"""Synthetic occupied-SC2 migration regression; no live inputs or provider IO."""

from uuid import uuid4

from sqlalchemy import text


def seed(resources):
    admin, _, _, _, _, _, owners = resources
    with admin.begin() as c:
        for owner in owners:
            trial = uuid4()
            c.execute(
                text(
                    "INSERT INTO gmi.research_trials "
                    "(trial_id,owner_user_id,closed,prior_global_limit,"
                    "prior_owner_limit,use_versions) "
                    "VALUES(:trial,:owner,true,123,456,'[{}]'::jsonb)"
                ),
                {"trial": trial, "owner": owner},
            )
            for closed in (False, True):
                c.execute(
                    text(
                        "INSERT INTO gmi.research_trial_discovery_runs "
                        "(operation_id,trial_id,session_id,credential_digest,closed) "
                        "VALUES(:operation,:trial,:session,:digest,:closed)"
                    ),
                    {
                        "operation": uuid4(),
                        "trial": trial,
                        "session": uuid4(),
                        "digest": b"s" * 32,
                        "closed": closed,
                    },
                )
        prior = list(
            c.execute(
                text(
                    "SELECT d.*,t.owner_user_id AS expected_owner "
                    "FROM gmi.research_trial_discovery_runs d "
                    "JOIN gmi.research_trials t USING(trial_id) "
                    "ORDER BY operation_id"
                )
            ).mappings()
        )
    assert len(prior) == 4
    return [dict(row) for row in prior]


def verify(resources, prior):
    admin = resources[0]
    with admin.connect() as c:
        after = list(
            c.execute(
                text(
                    "SELECT * FROM gmi.research_trial_discovery_runs "
                    "ORDER BY operation_id"
                )
            ).mappings()
        )
        assert c.scalar(text("SELECT count(*) FROM gmi.private_research_members")) == 0
    expected = [
        {
            **{k: v for k, v in row.items() if k != "expected_owner"},
            "owner_user_id": row["expected_owner"],
        }
        for row in prior
    ]
    assert [dict(row) for row in after] == expected
    print(
        "Occupied SC2 migration: four prior runs retain exact fields, "
        "two owners backfilled, zero automatic memberships: PASS",
        flush=True,
    )

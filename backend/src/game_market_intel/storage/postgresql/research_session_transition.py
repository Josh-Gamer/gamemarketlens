"""One explicit operator transition; never called by startup or a BFF route."""

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)
from game_market_intel.authentication.research_session_policy import V1, V2
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
)


@dataclass(frozen=True, slots=True)
class PasswordRevalidationAdoption:
    client_id: str
    connection_name: str
    owners: tuple[UUID, ...]
    daily_users: int
    daily_tokens: int

    def __post_init__(self) -> None:
        if (
            re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.client_id) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.connection_name) is None
            or type(self.owners) is not tuple
            or not 1 <= len(self.owners) <= 10
            or any(type(owner) is not UUID for owner in self.owners)
            or len(set(self.owners)) != len(self.owners)
            or type(self.daily_users) is not int
            or not 1 <= self.daily_users <= 3000
            or type(self.daily_tokens) is not int
            or not 1 <= self.daily_tokens <= 24
        ):
            raise ValueError("Invalid independent password adoption.")


def transition_research_session_policy(
    session: Session,
    request_id: UUID,
    configuration: PasswordChangeConfiguration,
    *,
    revalidation: PasswordRevalidationAdoption | None = None,
) -> None:
    """Caller owns commit; exact catalog admission and transition share a barrier."""
    if (
        type(request_id) is not UUID
        or type(configuration) is not PasswordChangeConfiguration
    ):
        raise ValueError("Invalid session policy transition.")
    connection = session.connection()
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    from game_market_intel.storage.postgresql.security_contract import security_profile

    revision = security_profile(
        connection,
        connection.execute(text("SELECT gmi.research_cost_revision()")).scalar_one(),
    )
    if revision not in {
        "r5su0021",
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "gml-security-v1",
        "gml-security-v2-trial",
        "gml-security-v3-private",
        "gml-security-v4-native",
        "gml-security-v5-wikidata",
        "gml-security-v6-native-visual",
        "gml-security-v7-discovery-recovery",
        "gml-security-v8-discovery-alias",
        "gml-security-v9-report-translation",
        "gml-security-v10-joint-recovery",
        "gml-security-v11-language-versions",
        "gml-security-v12-visual-read",
        "gml-security-v13-strategic-research",
        "gml-security-v14-model-recovery",
        "gml-security-v16-model-risk",
        "gml-security-v17-model-queue",
        "gml-security-v18-finite-risk",
        "gml-security-v19-cost-input",
        "gml-security-v20-auto-recovery",
        "gml-security-v21-daily-product",
        "gml-security-v22-queue-budget",
        "gml-security-v23-source-schedule",
        "gml-security-v24-session-intent",
        "gml-security-v15-model-execution",
    } or (
        (
            revision
            in {
                "r5ir0022",
                "r5pc0023",
                "r5pt0024",
                "gml-security-v1",
                "gml-security-v2-trial",
                "gml-security-v3-private",
                "gml-security-v4-native",
                "gml-security-v5-wikidata",
                "gml-security-v6-native-visual",
                "gml-security-v7-discovery-recovery",
                "gml-security-v8-discovery-alias",
                "gml-security-v9-report-translation",
                "gml-security-v10-joint-recovery",
                "gml-security-v11-language-versions",
                "gml-security-v12-visual-read",
                "gml-security-v13-strategic-research",
                "gml-security-v14-model-recovery",
                "gml-security-v16-model-risk",
                "gml-security-v17-model-queue",
                "gml-security-v18-finite-risk",
                "gml-security-v19-cost-input",
                "gml-security-v15-model-execution",
            }
        )
        != (type(revalidation) is PasswordRevalidationAdoption)
    ):
        raise ValueError("Coordinated password policy adoption required.")
    admit_password_catalog(connection, revision=revision)
    sql = (
        "SELECT gmi.transition_research_session_policy("
        ":request,:expected,:target,:issuer,:tenant,:connection,:origin)"
    )
    independent: dict[str, object] = {}
    if revalidation is not None:
        sql = (
            "SELECT gmi.adopt_password_revalidation("
            ":request,:expected,:target,:issuer,:tenant,:connection,:origin,"
            ":client,:name,:owners,:users,:tokens)"
        )
        independent = dict(
            client=revalidation.client_id,
            name=revalidation.connection_name,
            owners=list(revalidation.owners),
            users=revalidation.daily_users,
            tokens=revalidation.daily_tokens,
        )
    result = connection.execute(
        text(sql),
        {
            "request": request_id,
            "expected": V1,
            "target": V2,
            "issuer": configuration.issuer,
            "tenant": configuration.tenant,
            "connection": configuration.connection_id,
            "origin": configuration.target_origin,
            **independent,
        },
    ).scalar_one()
    if result != {"outcome": "transitioned", "request_id": str(request_id)}:
        raise ValueError("Session policy transition was not confirmed.")

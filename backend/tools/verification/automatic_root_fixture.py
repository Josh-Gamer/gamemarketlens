"""Fresh synthetic root publications for isolated automatic component checks.

Root stages and zero fees here are fixture inputs, not live model, full product
admission or HTTP-flow acceptance. Real restricted operation/original links and
immutable publication metadata are exercised without modifying old reports.
"""

from __future__ import annotations

import hashlib
from uuid import UUID, uuid4

from sqlalchemy import insert, text

from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_pg import transaction

ROOT = text("SELECT gmi.automatic_product_original(:o,:a,:r,:h)")


def complete_root(admin, runtime, proof, parent, raw, *, wrong_run=False):
    run = uuid4()
    with transaction(runtime, proof) as s:
        assert s.scalar(
            text("SELECT gmi.daily_product_operation(:o,:a,:h,'research',:r,true)"),
            dict(o=proof.owner, a=parent.attempt_id, h=parent.request_sha256, r=run),
        )
    publication_run = uuid4() if wrong_run else run
    original = JointReportExport.model_validate_json(raw)
    original = original.model_copy(
        update={
            "report": original.report.model_copy(
                update={"report_id": "report-" + digest(str(publication_run))[:12]}
            )
        }
    )
    candidate = normalize_joint_publication(
        AutomaticReportHistorySaveRequest(
            operation=original.descriptor.operation,
            rendered_markdown=original.markdown,
            json_export=original,
            run_metadata=joint_run_metadata(original),
            operation_metadata=JointOperationMetadata(
                run_id=publication_run,
                manifest_id=UUID(original.outcomes[0].binding_reference),
                scope_sha256=original.descriptor.scope.sha256,
            ),
            regeneration_descriptor=original.descriptor,
        )
    )
    with admin.begin() as c:
        now = c.scalar(text("SELECT clock_timestamp()"))
        c.execute(
            insert(AutomaticReportRow.__table__).values(
                **pg._report_projection(candidate, proof.owner, now)
            )
        )
        for kind, media, content in (
            ("json", "application/json", candidate.report_json_bytes),
            (
                "markdown",
                "text/markdown; charset=utf-8",
                candidate.report_markdown_bytes,
            ),
        ):
            c.execute(
                insert(AutomaticReportArtifactRow.__table__).values(
                    owner_user_id=proof.owner,
                    report_id=candidate.report_id,
                    artifact_kind=kind,
                    media_type=media,
                    content=content,
                    byte_count=len(content),
                    sha256=hashlib.sha256(content).hexdigest(),
                    created_at=now,
                )
            )
    original_sha256 = hashlib.sha256(candidate.report_json_bytes).hexdigest()
    values = dict(
        o=proof.owner,
        a=parent.attempt_id,
        r=candidate.report_id,
        h=original_sha256,
    )
    with admin.connect() as c:
        assert c.scalar(ROOT, values) is False
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        # Real journal transitions, with explicitly synthetic settled root fees.
        for stage in ("extraction", "synthesis"):
            parent = parent.dispatch(stage, now).settle(stage, 0, now)
        parent = parent.bind_original(candidate.report_id, original_sha256, now)
        s.execute(
            text(
                "UPDATE gmi.daily_product_attempts SET state=CAST(:s AS jsonb),"
                "revision=revision+1 WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            dict(s=parent.model_dump_json(), o=proof.owner, a=parent.attempt_id),
        )
    with admin.connect() as c:
        assert c.scalar(ROOT, values) is (not wrong_run)
        assert c.scalar(ROOT, values | dict(a=uuid4())) is False
        assert c.scalar(ROOT, values | dict(h="b" * 64)) is False
        prior_id = JointReportExport.model_validate_json(raw).report.report_id
        assert c.scalar(ROOT, values | dict(r=prior_id)) is False
    return candidate.report_json_bytes

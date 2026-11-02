"""Web search reuses B handoff custody; no SQL, browser or live call claim."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote

if TYPE_CHECKING:
    from test_automatic_official_web_search import Case, prepare
    from test_automatic_research_planning import context
    from test_commercial_product_phases import checkpoint
    from test_official_web_commercial_routing import web_comparisons
else:
    from tests.unit.test_automatic_official_web_search import Case, prepare
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_official_web_commercial_routing import web_comparisons


def captured_b() -> Case:
    value = web_comparisons()
    source = value.source
    execution = source.execution
    cp = checkpoint(execution, prefix=4)
    assert source.attempt.original is not None
    last = cp.completed[-1]
    last = last.model_copy(
        update={
            "reference": last.reference.model_copy(
                update={"report_id": source.attempt.original.report_id}
            )
        }
    )
    cp = cp.model_copy(update={"completed": (*value.checkpoint.completed, last)})
    assert cp.current is not None and cp.current.phase == "news"
    assert value.authorization is not None
    worker = ProductJobExecution(context(), UUID(int=901), 7, value.authorization)
    return source, ProductJobQuote.automatic(execution), cp, worker


def test_real_typed_b_handoff_is_reused_without_inventing_official_hosts() -> None:
    value = captured_b()
    source = value[0]
    assert source.bundle is not None and source.collection is not None
    before = source.bundle.model_dump_json(), source.collection.model_dump_json()
    result = prepare(value)
    assert result.binding is None and result.omission == "metadata_unavailable"
    assert before == (
        source.bundle.model_dump_json(),
        source.collection.model_dump_json(),
    )


@pytest.mark.parametrize("fault", ["bundle", "handoff", "unclosed"])
def test_missing_or_changed_b_custody_does_not_become_an_official_host_omission(
    fault: str,
) -> None:
    value = captured_b()
    source, _, cp, _ = value
    collection = source.collection
    assert collection is not None and cp.current is not None
    if fault == "bundle":
        source = replace(source, bundle=None)
    elif fault == "unclosed":
        source = replace(
            source,
            collection=collection.model_copy(
                update={"closed_at": cp.current.started_at + timedelta(seconds=2)}
            ),
        )
    else:
        row = cp.completed[2]
        row = row.model_copy(
            update={
                "reference": row.reference.model_copy(
                    update={"content_sha256": "f" * 64}
                )
            }
        )
        cp = cp.model_copy(
            update={"completed": (*cp.completed[:2], row, cp.completed[3])}
        )
    with pytest.raises(ValueError):
        prepare(value, captured=source, checkpoint=cp)

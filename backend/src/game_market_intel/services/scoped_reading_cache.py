"""Per-worker custody of the four closed language comparisons."""

from collections.abc import Callable
from datetime import UTC, datetime
from threading import Lock, Timer

from game_market_intel.publication.study_reading import StudyReading
from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)

from .single_pdf_delivery import SinglePdfDelivery

type Pair = tuple[bytes, StudyReading, StudyReading, datetime]


class ComparisonCache:
    """At most four pairs and eight short-lived download buffers on this worker."""

    def __init__(self) -> None:
        from game_market_intel.research_reports.quality_pair import (
            after_final_manifest,
            attribution_finals,
            blind_manifest,
            coverage_manifest,
            edition_scope_manifest,
            first_edition_manifest,
            hike_reading_repair,
            prepublication_manifest,
            remaining_editions,
            remaining_passages,
            save_feedback_final,
            valley_passage_repair,
        )

        self.locks = {
            n: Lock()
            for n in (
                save_feedback_final.FINAL.node.ordinal,
                *attribution_finals.FINALS,
                *scope.BY_ORDINAL,
                *remaining_passages.FINALS,
                *after_final_manifest.FINALS,
                *edition_scope_manifest.FINALS,
                *prepublication_manifest.FINALS,
                *hike_reading_repair.READINGS,
                *blind_manifest.FINALS,
                *coverage_manifest.FINALS,
                *first_edition_manifest.FINALS,
                *remaining_editions.FINALS,
                *valley_passage_repair.READINGS,
            )
        }
        self.pairs: dict[int, Pair] = {}
        self.pdfs = {
            (n, arm): SinglePdfDelivery()
            for n in self.locks
            for arm in (
                ("candidate",)
                if n in valley_passage_repair.READINGS
                or n == save_feedback_final.FINAL.node.ordinal
                or n in after_final_manifest.FINALS
                or n in edition_scope_manifest.FINALS
                or n in prepublication_manifest.FINALS
                or n in hike_reading_repair.READINGS
                or n in remaining_editions.FINALS
                or n in remaining_passages.FINALS
                or n in attribution_finals.FINALS
                else ("baseline", "candidate")
            )
        }

    def pair(self, ordinal: int, load: Callable[[], Pair]) -> Pair:
        lock = self.locks[ordinal]
        with lock:
            saved = self.pairs.get(ordinal)
            if saved is not None and datetime.now(UTC) < saved[3]:
                return saved
            result = load()
            remaining = (result[3] - datetime.now(UTC)).total_seconds()
            if remaining <= 0:
                raise ValueError("Comparison has expired.")
            self.pairs[ordinal] = result

            def forget(expires: datetime) -> None:
                with lock:
                    current = self.pairs.get(ordinal)
                    if current is not None and current[3] == expires:
                        del self.pairs[ordinal]

            timer = Timer(remaining, forget, args=(result[3],))
            timer.daemon = True
            timer.start()
            return result

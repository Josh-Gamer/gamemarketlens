"""Two new games. Pin both complete language sets before the first review."""

from dataclasses import dataclass, replace

from ..model_recovery import canonical_sha256
from .blind_manifest import Original
from .cohort_manifest import Sample


@dataclass(frozen=True, kw_only=True)
class CoverageOriginal(Original):
    findings: int
    omitted: tuple[str, ...]

    def sample(self, count: int) -> Sample:
        if count not in (self.claims, self.claims + self.findings):
            raise ValueError("Saved comparison material differs.")
        return replace(
            super().sample(count),
            repair_language_finals=True,
            final_reading_version=3,
        )


PUZZLE = CoverageOriginal(
    report="report-d0beb2198c0d",
    title="Baba Is You",
    app=736260,
    original="aba8ad88f61e017d7ac0998346255e85ac8b094e930e703b4a9386a674b3d142",
    first="da7db1ffe48b4cad9481aaf633ac1e53c20a672994303f2a4377274a0e8c5c1c",
    translations=(
        "944ef45a932daa73c7e0c252f08d258586066925111ffbc5e0ccb112108191bf",
        "43ba09f5f5c1e7ab4a4ff846e53b79ea1bc2d129d960017c091489dcffca62f1",
        "b1a219f2256d820effb39041ff1c06ea4aa8dd5b2aeb4252601371aec13782d9",
    ),
    claims=30,
    start=262,
    analysis="6fa563ac5f8c81c4086a2870725e268007025fc24b03d37159aa8c0942f9eda0",
    analysis_seal="53234a64b45d104b74c3d4de26bfec8e7945216a4fffdeeca7e82d4de5e7a4fa",
    findings=7,
    omitted=("f-adofai-comparison", "f-commercial-signal", "f-drova-comparison"),
)

CITY = CoverageOriginal(
    report="report-ed90aecc3bbf",
    title="Frostpunk 2",
    app=1601580,
    original="3cabf6062cc0f5eb6f9699b315b18f0d9b92bea7a5be464478fbbd13c8d7beeb",
    first="ebd369b266baf57c6a50b98524cbe747678ba355d1be2f0a80be2248f8171560",
    translations=(
        "d606b66e341e85a459151c158d8ff0392f3b2b7ba0d27102a9c8932fa5a87195",
        "5b2babf8f1a418cb012825a73bcb5b4ba0b362c8b2f69e8500d4b2f5c59781f4",
        "3a20201937426293e83e9d2d2e93b1efef96fafc64052a4338c744d7108d7fa9",
    ),
    claims=34,
    start=274,
    analysis="08725c587e955554aeb603fca93b9f3f669d0d2cb967120935e75df04daabf24",
    analysis_seal="ebd8d22977c2bd490c745cc55331701dac79812dc471eb49e4dc6f157d63ddcf",
    findings=5,
    omitted=(),
)

SAMPLES = (PUZZLE, CITY)
NODES = tuple(n for sample in SAMPLES for n in sample.nodes)
BY_ORDINAL = {n.ordinal: sample for sample in SAMPLES for n in sample.nodes}
FINALS = {s.start + i: s for s in SAMPLES for i in (3, 4, 5)}
PREVIEWS = {261: PUZZLE, 286: CITY}
MAXIMUM_NANO_USD = 5_885_280_000


def following(ordinal: int) -> tuple[int, ...]:
    start = BY_ORDINAL[ordinal].start
    offset = ordinal - start
    if offset == 0:
        return (start + 1, start + 3)
    if offset < 5:
        return (ordinal + 1,)
    # A revision can be unusable before re-review. In that case keep the
    # omission reason and only proceed to another affected language.
    review = (ordinal + 1,) if offset in (6, 8, 10) else ()
    return review + tuple(start + i for i in (6, 8, 10) if start + i > ordinal)


def may_finish(ordinal: int) -> bool:
    return ordinal >= BY_ORDINAL[ordinal].start + 5


ROOT = canonical_sha256(
    [
        "coverage-first-delivery-v3",
        [
            [
                s.report_hash,
                s.original,
                s.first,
                list(s.translations),
                s.analysis,
                s.analysis_seal,
                s.claims,
                s.findings,
                list(s.omitted),
            ]
            for s in SAMPLES
        ],
        [
            [
                n.ordinal,
                str(n.operation),
                n.language,
                n.role,
                n.output_cap,
                n.reserve,
                list(following(n.ordinal)),
                may_finish(n.ordinal),
            ]
            for n in NODES
        ],
    ]
)

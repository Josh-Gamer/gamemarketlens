"""Two unseen titles. Immutable source, edition and first-request identities."""

from dataclasses import dataclass
from hashlib import sha256

from ..model_recovery import canonical_sha256
from .cohort_manifest import Sample
from .graph import Node


@dataclass(frozen=True)
class Original:
    report: str
    title: str
    app: int
    original: str
    first: str
    translations: tuple[str, str, str]
    claims: int
    start: int
    analysis: str | None = None
    analysis_seal: str | None = None

    @property
    def report_hash(self) -> str:
        return sha256(self.report.encode()).hexdigest()

    @property
    def nodes(self) -> tuple[Node, ...]:
        return self.sample(self.claims).nodes

    def sample(self, count: int) -> Sample:
        # Only Cities contributes a fresh draft. Its size is bound on replay.
        if not self.claims <= count <= self.claims + 16:
            raise ValueError("Unexpected number of strategic findings.")
        return Sample(
            self.title,
            self.report_hash,
            self.original,
            self.start,
            self.start - 1,
            (),
            self.analysis_seal or self.first,
            count,
            repair_language_finals=False,
        )


HIKE = Original(
    "report-257baab15975",
    "A Short Hike",
    1055540,
    "ad882696e2ffc94ea5430dcbd45464cdeda44dc11c656a310562668fd7609d3d",
    "f25d66028ab8d1a209a1ee47f33b5fd4d263b9b4fc676caae8c1f56aa7a04f93",
    (
        "27a8430eba341e5ac0b3cde0d823b3f771a0dcbc0f010d3ea3a9cbfbb457698c",
        "e38cc0b795f81d4e4ad61c15eb073fa3c3b7ce74798a424a6c72556059c63284",
        "c3423a1ae6bc9eaa290067994d51cce84cbf653f91984083ba75b2894ad0e92d",
    ),
    37,
    195,
    "5d632b2b2305336d3f2870b1a63b29f7d36ccdb3a046a7d174c14fc751ed4705",
    "e17b9e8d9d9074923a917f49cfc5df29b9007051e5c70552ac6ad4e1156c5202",
)
CITIES = Original(
    "report-dc0326dd4fd6",
    "Cities: Skylines II",
    949230,
    "1f2c221fa9e87b3d9d655f106758eac2a452be684368307487d6101fc5e7ee5d",
    "8b271b55b62ade764fe352ac021bad63452a64440df878d2c0293897aec7c4c9",
    (
        "9e4774fa675c5cfb8ab50adf25ca0c2f9fe804c4edc43af3bee054d0fe82bfdc",
        "9d27611ecd2cbe750b4d23b57680935e16ed99c1583e686c20fe730c520f68e7",
        "037c7c8c0b92568b5ce99ef726a30421269212b29dc69d0c67e2e872f883536a",
    ),
    36,
    203,
)
SAMPLES = (HIKE, CITIES)
DRAFT = Node(201, "shared", "strategy_draft", None, None, None)
BASELINE = Node(202, "baseline", "strategy_review", None, None, None)
NODES = (*HIKE.nodes, DRAFT, BASELINE, *CITIES.nodes)
BY_ORDINAL = {n.ordinal: HIKE if n.ordinal <= 200 else CITIES for n in NODES}
FINALS = {n.ordinal: BY_ORDINAL[n.ordinal] for n in NODES if n.role == "final_review"}
PREVIEWS = {209: HIKE, 210: CITIES}
MAXIMUM_NANO_USD = 3_377_528_000
ROOT = canonical_sha256(
    [
        "paired-first-readings-v1",
        [
            [
                s.report_hash,
                s.original,
                s.first,
                list(s.translations),
                s.analysis,
                s.analysis_seal,
            ]
            for s in SAMPLES
        ],
        [
            [
                str(n.operation),
                n.ordinal,
                n.arm,
                n.role,
                n.language,
                n.output_cap,
                n.reserve,
            ]
            for n in NODES
        ],
    ]
)

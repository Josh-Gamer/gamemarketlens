"""Single-owner OpenTTD comparison using an unchanged saved report and
English edition.
"""

from uuid import UUID, uuid5

from .graph import HistoricalNode

ORIGINAL = "078cc973fa7916edea10be5e193a8ee18b33341fed4e3b18d3bc5f2a17f0973f"
ENGLISH = "4b4bd88071940f60aefdefae4adddc8581ba3daaadb6a13fb89e062c210e878c"
REPORT_HASH = "aede790dc5cf3be01c1e4b54b7b6eb5216e26b5f08ce10e177586d47aa5164f9"
DRAFT = "dd9a8178b6505d70d81b8798fa50fc9ded94f9d1645304a90d505f93d3828e69"
CHINESE = (
    "5c42472efedc9b932f782ae748821a39d90c6768c4af932ec168d0611e2b002f",
    "6321013426fb68f267d255747490da9cac186e6edee38b27b389ef3f9766018b",
)
PREDECESSOR = "5ec544e6edee4fbfefb2bda9fa641b3133dbb0b7f244e05bf614ce697108cbdc"
MAXIMUM_NANO_USD = 2_420_200_000
_NAMESPACE = UUID("903cf94f-c830-4da5-b183-4acec96aa60c")


class OpenTTDNode(HistoricalNode):
    @property
    def operation(self) -> UUID:
        return uuid5(
            _NAMESPACE, f"{ORIGINAL}/{self.ordinal}/{self.role}/{self.language}"
        )


NODES = (
    OpenTTDNode(24, "shared", "strategy_draft", None, None, None),
    OpenTTDNode(25, "baseline", "strategy_review", None, None, None),
    OpenTTDNode(26, "shared", "language", "zh-CN", None, None),
    OpenTTDNode(27, "shared", "language", "zh-TW", None, None),
    OpenTTDNode(28, "candidate", "content_review", None, None, None),
    OpenTTDNode(29, "candidate", "content_revision", None, 28, "revise"),
    OpenTTDNode(30, "candidate", "content_review", None, 29, "patched"),
    OpenTTDNode(31, "candidate", "final_review", "en", None, None),
    OpenTTDNode(32, "candidate", "final_review", "zh-CN", None, None),
    OpenTTDNode(33, "candidate", "final_review", "zh-TW", None, None),
)

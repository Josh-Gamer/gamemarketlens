"""One report, one approved owner, at most eight serial study operations."""

from uuid import UUID, uuid5

from .graph import HistoricalNode

REPORT_HASH = "79778ed12d7c3e8aad0c6284c03f175585e7a178726b67e9164e2a1d7f9fc12f"
ORIGINAL = "2b2d922e2a6c83ed48f7a24aaa3e215fd781b119f021c97198b356af4284ebca"
ANALYSIS = "0ea82542f2fa8043392b025e0b29d4ab577173670589015f91048a574857beed"
ENGLISH = "6ea2f5a7acb97a131258e55a5918785c88e99ec7b99a4b3edb1e11e955593993"
FIRST = "69225c62a5a51a459cf0edbfb7ff8fc7d4bea8d39a560a45832f71c8e18136dc"
SECOND = "ed5cc5aae6cbb90f255a9f571dbbe0523ec0ee760bf126b8f71ab45d24c5b6ce"
COMMON_EDITION = "a1a567476e3e302172cd0b03235427bae61157055f4b09a62d49ad2578d5c104"
MAXIMUM_NANO_USD = 1_940_768_000
NAMESPACE = UUID("f9a112b4-04e1-4f8d-afca-7feab41486b8")


class SavedNode(HistoricalNode):
    @property
    def operation(self) -> UUID:
        return uuid5(
            NAMESPACE, f"{ORIGINAL}/{self.ordinal}/{self.role}/{self.language}"
        )


NODES = (
    SavedNode(11, "shared", "language", "zh-CN", None, None),
    SavedNode(12, "shared", "language", "zh-TW", None, None),
    SavedNode(13, "candidate", "content_review", None, None, None),
    SavedNode(14, "candidate", "content_revision", None, 13, "revise"),
    SavedNode(15, "candidate", "content_review", None, 14, "patched"),
    SavedNode(16, "candidate", "final_review", "en", None, None),
    SavedNode(17, "candidate", "final_review", "zh-CN", None, None),
    SavedNode(18, "candidate", "final_review", "zh-TW", None, None),
)

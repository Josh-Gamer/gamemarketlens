"""Independent final reviewers for the same immutable report and closed parent batch."""

from .graph import LANGUAGES
from .saved_manifest import SavedNode

PARENT = "4bc278483980f0c9e16d1a2ea96ed79f9ac1fb5927f3cb1ae62916304d11bf09"
REQUESTS = (
    "4e14cb35f9cb6d7e201f698e06a4ab48b603e8f803d4d3f5e9735c181462d6d1",
    "28d898e8441989bb93fbae1fa659588b1323c3a998dce89ad551f4c16108db20",
    "7e1d3c2dc71272db906e49bb945ce09817634e556c901e52891eb8bf1f420d46",
)
NODES = tuple(
    SavedNode(i, "candidate", "final_review", lang, None, None)
    for i, lang in enumerate(LANGUAGES, 19)
)
MAXIMUM_NANO_USD = 709932000

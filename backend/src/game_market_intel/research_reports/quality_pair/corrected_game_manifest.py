"""Four first-pass reviews for one saved OpenTTD original and its settled baseline."""

from .openttd_manifest import OpenTTDNode

FIRST = "c9ffee479c528ef02a342094790d578312f20e3fe88600589ed6155f972e8afd"
PARENT = "267fe40b443a10d13bc8fc1b4bc424dbace2d13bc9cf776aea660b0b9c099419"
BASELINES = {
    "en": "1b6f0b3ab4c60068cbcdf5a714aa533333dba266405542941adaaf3fb1ff7609",
    "zh-CN": "f25ae902554622361c85ba11c7f2b38af4aa9cfa92a7756e43d914f08f376e9a",
    "zh-TW": "a65d5f073ff6afddbc62af6914b478c4cd696eb29dc38aacf9f8933daa27a24b",
}
MAXIMUM_NANO_USD = 946_576_000
NODES = (
    OpenTTDNode(34, "candidate", "content_review", None, None, None),
    OpenTTDNode(35, "candidate", "final_review", "en", None, None),
    OpenTTDNode(36, "candidate", "final_review", "zh-CN", None, None),
    OpenTTDNode(37, "candidate", "final_review", "zh-TW", None, None),
)

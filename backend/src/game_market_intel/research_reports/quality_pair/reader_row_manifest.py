"""Fixed two-item successor to the settled reader finals."""

from .saved_manifest import SavedNode

PARENT = "74827b3abd009e50fd8374aec5755940895720807e8029a8751a3f087552ebb4"
REQUESTS = (
    "7fae8e74de358e61fb57b90f2c06db9fd0355a97b7ec97fe77425008e2f14e23",
    "654c6549f38b4d98e9f03adb59843275a1442246c26c346f76685d430fc0973c",
)
NODES = tuple(
    SavedNode(i, "candidate", "final_review", lang, None, None)
    for i, lang in enumerate(("zh-CN", "zh-TW"), 22)
)
MAXIMUM_NANO_USD = 473_288_000

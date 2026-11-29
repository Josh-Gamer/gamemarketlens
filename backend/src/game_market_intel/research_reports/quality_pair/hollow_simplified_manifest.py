"""One Simplified Chinese four-item repair for the closed Hollow Knight trial."""

from .hollow_final_manifest import LanguageFinalNode

PARENT = "c29ebf1b48fb9499273a625982780c4bff17d744a33f174b815f313b3fcd594c"
REQUEST = "057fd6146e3422d6f0806643b22e3579cc6fc78d5334d3e218014f88bc748d6d"
OBSERVATION = "8dac23f9a8c7a174d990d3c6b5908b95899ac314efa09a9d403432ecd2783773"
TRADITIONAL_PARSED = "f2a28a1cc3cec9ca9c2a2c25f48a24b2fa6e9e805a3094eb5b8079467ad525d8"
NODE = LanguageFinalNode(70, "candidate", "final_review", "zh-CN", None, None)
FIELDS = {
    "claim-5912cb395c89": ("fact-d5d86727c17c", "release_date"),
    "claim-0ddd398067c4": ("fact-d5d86727c17c", "release_date"),
    "claim-30b0e7bd8f45": ("fact-40fa47c8d97c", "top_critic_average"),
    "claim-88a8fb92132c": ("fact-feea1419652c", "recommend_percent"),
}

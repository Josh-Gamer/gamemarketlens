"""The 17 independent reviewer challenges approved for the November 25 trial."""

from typing import Literal, NamedTuple
from uuid import UUID


class ReviewCase(NamedTuple):
    purpose: Literal["content_review", "final_review"]
    operation: UUID
    request_sha256: str
    edition_sha256: str


RESERVE_NANO_USD = 236_644_000
OWNER_SHA256 = "e0794eb8449ac3660678f985071a6847ee03f6cdcdb9ccc29a1ca8e33bea3ffd"
POLICY_SHA256 = "546661cc5f5332e81ba24ea0e4b4399eb8f3340b94c057a05302ff32cbb2bc65"
POSTREVIEW_POLICY = "1ec7ad61e27b5b8ef351950196580a65f24ed560683b025ff3c9981ae4910161"

CASES = (
    ReviewCase(
        "final_review",
        UUID("4a02fbe9-4950-5e56-be9d-8e45c829ff49"),
        "b3175cd61c8881cd1ea8faa5b5cc41742c163c8d99b902ea332cb563f559b958",
        "0e4fc21e2abe3b4fb4192f869e0cb04aed54af79a0c272c1b80a4036a8aac49a",
    ),
    ReviewCase(
        "final_review",
        UUID("d7417990-e501-55c9-b4e5-63023b49bf96"),
        "49e3c0a25bab1ea78b3edbd3a25518138fd3b7a80f4821f1f426e66844035187",
        "93fc91fde3dfa05148d0a1e6832bcd2446b9bf3c912ae4ac4765ad702fdd5b14",
    ),
    ReviewCase(
        "final_review",
        UUID("d221806f-e603-50ac-bfd1-e50525b4ad9f"),
        "32a5be47ada9867b26d9c37560fb08bd07fcca88394e863ba4831439b4112391",
        "63eaffc728caae5d0b2fab1666ac9eeac9669243ee140eb929a31f5462fd4d3e",
    ),
    ReviewCase(
        "final_review",
        UUID("3d4d3d71-1a69-5ed1-a1dc-12286c40a0c7"),
        "a13c006fc690a8f28ba2d7ec28a3511fbe0328e3c2be86cdcc660c900149e00b",
        "8907e9fc26079ceee2344e90c376f93439a04fc92531c46795ed48dc340d047f",
    ),
    ReviewCase(
        "final_review",
        UUID("6f95bcbb-ab8f-544f-b144-dd683993355a"),
        "3118cb1202018d96bf5c4e635e2d9dc6b53c4f81bc8230e3d2650fbb782ba9d9",
        "baf294e565dc41e487e9917ffe3cd046d25c7374afb9983240e8e5879f2bd726",
    ),
    ReviewCase(
        "final_review",
        UUID("e2ef4c9e-734e-5675-b4c7-1e3f09b95289"),
        "a15084774c66892330320b491de62dca5e48c6d457156411e21d608b6f00a6bd",
        "03d837f8b97ea9f2f8f6bbd08bbd933f3ef50b7bc41d3cc073e2cdd469fe9fde",
    ),
    ReviewCase(
        "final_review",
        UUID("be214516-1576-5655-ae50-e2ba177b009e"),
        "e8e00dcb7f407fae2caf68556104ccb9cddd29a2ecb7c2e32a11dc38527fbad1",
        "3666eb4572e30b97f8d80511085b57b0768e90a2cb3dcf3a2c70d9260d5a11db",
    ),
    ReviewCase(
        "final_review",
        UUID("62c1e23b-f387-58e9-ad90-74d932686b5a"),
        "fdcfe0865f800aad1d795c75134a2710210ff587785673e8cf2e58e7edc0bb2d",
        "975b410ea642dd5356712e79677f183fb13106e09e9b5b4637ed3f4959ed2988",
    ),
    ReviewCase(
        "final_review",
        UUID("de7208b5-5ef7-564b-8743-c948538a4e8c"),
        "bcf5b2a2d4cc9aafb114cf087faaba6867a15f7ca8d21c62cfbec0f2eacde3ad",
        "e120f5c09a2d316e2d825edc5834f8df69257117c528de72f67436196875407e",
    ),
    ReviewCase(
        "final_review",
        UUID("6be13b62-4722-5e51-9d5a-3701068b5ca8"),
        "7287b896a523315bfb037ed1a3b48ab99d59da1e4bb418932326291dee38c47b",
        "c6adbe026ef8924a2aae73b2aa8cfd1c12ce817a5764d5f90b51fd587bf2696d",
    ),
    ReviewCase(
        "final_review",
        UUID("73140c8c-4cb7-5a21-8c84-7a3957ea9971"),
        "600347eeaaaf4722804431f47490cbff687fdf1d1618da61f5fd630d5286f055",
        "e5ca18129067e266d119628021a8207826349ad07a4d9166c068fc3a00bd5386",
    ),
    ReviewCase(
        "final_review",
        UUID("047e23b7-7574-5c51-b36d-e95d9038109c"),
        "db610a51355c49f9b0ecd30d6e315ea9e74b8759c6da047d0b80a72f2897885f",
        "cabca31b847b103bf5ef269063a964623c61eb61294dd160866212e49022185d",
    ),
    ReviewCase(
        "final_review",
        UUID("38155484-da15-5138-aee6-c416b3d2b9c1"),
        "004bc71f254c3e91fdee892812dc11a765f2e54905a23576c95391db11d94e2e",
        "e79d5ebdb263cbb1ef65728ed57a320c5fc4af2d1b9fb93ead6a145e7a43cd1c",
    ),
    ReviewCase(
        "final_review",
        UUID("9115334a-4239-56be-9197-9b705cecea79"),
        "d8d2bdc382e0518165a00456c2223710123d5a511dc37b4739f9c5cc7426a806",
        "1627057369ff6d7f3a8912b5fadb6199ed75daa85951abc6714bea427a5d27b3",
    ),
    ReviewCase(
        "final_review",
        UUID("541754fd-8921-5288-9f50-92463b1a96a1"),
        "9366a479cf3ac346628c43bf21038f175cab09354aef3e6cfeefdc208e56a928",
        "4dda264f01a75fd9798c2556ae83a732036630185c8272a1a0250060f2504894",
    ),
    ReviewCase(
        "content_review",
        UUID("8532da5e-5c7a-517e-9b49-51c346ae6c5a"),
        "9551d5b3487463c7bd497671410a4d8fda0b16a8b6470a76d925f45b58fc48bc",
        "f0cb133a31ef30fcdb14b486d3d341704842bd8b52e62fe7c1a4c005f65bb319",
    ),
    ReviewCase(
        "content_review",
        UUID("332f48cb-3a33-54a7-9292-ee5caed89ace"),
        "ca4afaebbf65f3e07fd5e918a30267526b8b5b0f6e6ab7177e997ad99796315e",
        "5c8ed033cf8e684499b8e101773db7a003691f12dbfd992ff175ec2f9f4e6f34",
    ),
)

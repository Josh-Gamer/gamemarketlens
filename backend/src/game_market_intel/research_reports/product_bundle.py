"""Evidence references for one verified game plus its own add-ons."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SingleGameBundleProof:
    bundle_id: int
    steam_id: int
    base_id: int
    addon_ids: tuple[int, ...]

    def __post_init__(self) -> None:
        ids = (self.bundle_id, self.base_id, *self.addon_ids)
        if (
            not 1 <= len(self.addon_ids) <= 4
            or any(
                type(i) is not int or not 0 < i <= 9_007_199_254_740_991 for i in ids
            )
            or len(set(ids)) != len(ids)
            or type(self.steam_id) is not int
            or not 0 < self.steam_id <= 4_294_967_295
            or tuple(sorted(self.addon_ids)) != self.addon_ids
        ):
            raise ValueError("Invalid single-game bundle proof.")

    @property
    def references(self) -> tuple[str, ...]:
        prefix = f"igdb:{self.bundle_id}"
        return (
            prefix,
            f"{prefix}/steam:{self.steam_id}",
            f"{prefix}/base:{self.base_id}",
            *(f"{prefix}/addon:{i}/parent:{self.base_id}" for i in self.addon_ids),
        )

    @classmethod
    def from_references(
        cls, bundle_id: str, references: tuple[str, ...]
    ) -> SingleGameBundleProof:
        try:
            result = cls(
                int(bundle_id),
                int(references[1].split("/steam:")[1]),
                int(references[2].split("/base:")[1]),
                tuple(
                    int(ref.split("/addon:")[1].split("/parent:")[0])
                    for ref in references[3:]
                ),
            )
        except (ValueError, IndexError):
            raise ValueError("Invalid single-game bundle proof.") from None
        if result.references != references:
            raise ValueError("Invalid single-game bundle evidence references.")
        return result

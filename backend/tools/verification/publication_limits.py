"""Measure strict synthetic canonical and image inputs at the PDF ceilings."""

from __future__ import annotations

import argparse
import io
import json
import random
from pathlib import Path
from typing import Literal

from PIL import Image

from game_market_intel.publication.assets import SIZES, AssetBundle, safe_image
from game_market_intel.publication.model import (
    MAX_CANONICAL_BYTES,
    MAX_PUBLICATION_CHARACTERS,
    Publication,
    from_joint,
)
from game_market_intel.research_reports.joint_report import (
    JointReportExport,
    render_joint_markdown,
)
from tools.verification.publication_fixtures import BASIS, NOW, canonical
from tools.verification.publication_samples import characters, measured


def legal_maximum() -> Publication:
    value = JointReportExport.model_validate_json(
        canonical("rich-artwork"), strict=True
    )
    prose = (
        "Synthetic resource measurement; invented review, not population evidence. "
        * 100
    )[:4000]
    facts = tuple(
        f.model_copy(update={"statement": prose})
        if f.kind in {"player_text", "store_text"}
        else f
        for f in value.report.structured_facts
    )
    fact_map = {f.fact_id: f for f in facts}
    claims = [
        c.model_copy(update={"statement": fact_map[c.fact_ids[0]].statement})
        if len(c.fact_ids) == 1
        else c
        for c in value.report.report_claims
    ]
    example = next(c for c in claims if c.section_id == "strengths")
    while len(claims) < 64:
        claims.append(
            example.model_copy(update={"claim_id": f"claim-{len(claims):012x}"})
        )
    sections = []
    for section in value.report.sections:
        owned = tuple(c for c in claims if c.section_id == section.section_id)
        keys = tuple(dict.fromkeys(k for c in owned for k in c.fact_ids))
        sections.append(
            section.model_copy(
                update={
                    "claim_ids": tuple(c.claim_id for c in owned),
                    "summary": owned[0].statement if owned else None,
                    "fact_ids": keys,
                    "source_ids": tuple(
                        dict.fromkeys(fact_map[k].source_id for k in keys)
                    ),
                }
            )
        )
    value = value.model_copy(
        update={
            "report": value.report.model_copy(
                update={
                    "structured_facts": facts,
                    "report_claims": tuple(claims),
                    "sections": tuple(sections),
                }
            )
        }
    )

    def validate(candidate: JointReportExport) -> JointReportExport:
        markdown = render_joint_markdown(candidate)
        candidate = candidate.model_copy(
            update={
                "report": candidate.report.model_copy(update={"markdown": markdown}),
                "markdown": markdown,
            }
        )
        return JointReportExport.model_validate_json(
            candidate.model_dump_json(), strict=True
        )

    value = validate(value)
    remaining = MAX_PUBLICATION_CHARACTERS - characters(
        from_joint(value.model_dump_json().encode(), exported_at=NOW).model_dump()
    )
    assert remaining >= 0
    outcomes = []
    for outcome in value.outcomes:
        limitations = list(outcome.limitations)
        while remaining > 1 and len(limitations) < 12:
            addition = min(remaining, 501)
            note = ("Synthetic capacity note, not a finding. " * 20)[: addition - 1]
            limitations.append(note)
            remaining -= addition
        if remaining == 1 and len(limitations[-1]) < 500:
            limitations[-1] += "."
            remaining = 0
        outcomes.append(outcome.model_copy(update={"limitations": tuple(limitations)}))
    assert remaining == 0
    value = validate(value.model_copy(update={"outcomes": tuple(outcomes)}))
    raw = value.model_dump_json().encode()
    assert len(raw) <= MAX_CANONICAL_BYTES, len(raw)
    # Legal insignificant JSON whitespace exercises the independent byte ceiling.
    raw += b" " * (MAX_CANONICAL_BYTES - len(raw))
    result = from_joint(raw, exported_at=NOW)
    assert characters(result.model_dump()) == MAX_PUBLICATION_CHARACTERS
    return result


def large_assets(game_id: int) -> AssetBundle:
    images = []
    kinds: tuple[Literal["artwork", "cover", "screenshot"], ...] = (
        "artwork",
        "cover",
        "screenshot",
    )
    for index, kind in enumerate(kinds):
        size = (1400, 1500) if kind == "cover" else (2100, 1000)
        # Seeded original texture exercises the exact 2.1-million-pixel ceiling.
        small = (size[0] // 2, size[1] // 2)
        image = (
            Image.frombytes("L", small, random.Random(index).randbytes(525_000))
            .resize(size, Image.Resampling.BILINEAR)
            .convert("RGB")
        )
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=40)
        images.append(
            safe_image(
                output.getvalue(),
                game_id=game_id,
                kind=kind,
                asset_id=index + 1,
                image_id=f"synthetic-capacity-{index}",
                size=SIZES[kind],
                fetched_at=NOW,
                use_basis=BASIS,
            )
        )
    assert sum(len(i.data) for i in images) <= 8 * 1024 * 1024
    return AssetBundle(tuple(images), "Synthetic capacity images; no live acquisition.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert args.output.is_absolute() and not args.output.exists()
    args.output.mkdir()
    publication = legal_maximum()
    assert publication.igdb_id is not None
    assets = large_assets(publication.igdb_id)
    data, result = measured(publication, assets)
    result.update(
        canonical_bytes=MAX_CANONICAL_BYTES,
        image_pixels=[i.provenance.width * i.provenance.height for i in assets.images],
        image_bytes=[len(i.data) for i in assets.images],
        environment="Windows local, 10ms process-tree RSS; not a Linux production SLA",
    )
    (args.output / "GameMarketLens-synthetic-full-limits.pdf").write_bytes(data)
    (args.output / "measurements.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()

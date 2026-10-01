"""Regional font admission and actual outline/coverage checks; no provider IO."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from fontTools.pens.recordingPen import RecordingPen  # type: ignore[import-untyped]
from fontTools.ttLib import TTFont  # type: ignore[import-untyped]

from game_market_intel.api import web_bundle
from game_market_intel.api.web_bundle import WEB_DESCRIPTOR, WebBundleError
from game_market_intel.api.web_presentation import validate_presentation_file

if TYPE_CHECKING:
    from test_web_brand import replace_member, write_brand_bundle
    from test_web_bundle import CSS, save_descriptor
else:
    from tests.unit.test_web_brand import replace_member, write_brand_bundle
    from tests.unit.test_web_bundle import CSS, save_descriptor

REPOSITORY = Path(__file__).resolve().parents[3]
FONTS = REPOSITORY / "frontend/src/assets/fonts/han-variable"


def _manifest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FONTS / "font-manifest.json").read_text("utf-8"))
    return data


def _regional_bundle(root: Path) -> dict[str, Any]:
    data = write_brand_bundle(root)
    css = next(row for row in data["files"] if row["path"] == CSS)
    refs = list(css["imports"])
    for item in _manifest()["files"]:
        name = f"assets/{Path(item['file']).stem}-abcdefgh.woff"
        content = (FONTS / item["file"]).read_bytes()
        (root / name).write_bytes(content)
        refs.append(name)
        data["files"].append(
            {
                "path": name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "imports": [],
                "dynamic_imports": [],
            }
        )
    css["imports"] = sorted(refs)
    data["files"].sort(key=lambda row: row["path"])
    replace_member(
        root,
        data,
        CSS,
        "\n".join(f'@font-face{{src:url("/{name}")}}' for name in refs).encode(),
    )
    return data


def test_complete_regional_sources_have_real_weight_variation() -> None:
    manifest = _manifest()
    coverage: dict[str, set[int]] = {"CN": set(), "TW": set()}
    total = 0
    for item in manifest["files"]:
        content = (FONTS / item["file"]).read_bytes()
        assert len(content) == item["bytes"] <= 1024 * 1024
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
        font = TTFont(io.BytesIO(content))
        points = set(font.getBestCmap())
        assert points == set(item["codepoints"])
        assert not coverage[item["region"]].intersection(points)
        coverage[item["region"]].update(points)
        assert min(points) > 127
        axis = font["fvar"].axes[0]
        assert (axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue) == (
            "wght",
            400,
            400,
            700,
        )
        assert "gvar" in font
        if item["file"].endswith("-00.woff"):
            glyph = font.getBestCmap()[ord("游" if item["region"] == "CN" else "遊")]
            outlines = []
            for weight in (400, 500, 600, 700):
                pen = RecordingPen()
                font.getGlyphSet(location={"wght": weight})[glyph].draw(pen)
                outlines.append(repr(pen.value))
            assert len(set(outlines)) == 4
        total += len(content)
    assert len(coverage["CN"]) == 30831
    assert len(coverage["TW"]) == 20668
    assert total <= web_bundle.MAX_REGIONAL_FONT_BYTES
    for region, points in coverage.items():
        copy = json.loads(
            (REPOSITORY / f"frontend/src/i18n/zh-{region}.json").read_text("utf-8")
        )
        required = {ord(c) for text in copy.values() for c in text if ord(c) > 127}
        assert required <= points


def test_full_regional_pack_is_hash_bound_and_admitted(tmp_path: Path) -> None:
    _regional_bundle(tmp_path)
    loaded = web_bundle.load_protected_bundle(tmp_path)
    assert sum(len(item.content) for item in loaded.values()) > 8 * 1024 * 1024
    assert len(loaded) == 48
    assert all(
        item.media_type == "font/woff"
        for name, item in loaded.items()
        if name.endswith(".woff")
    )


@pytest.mark.parametrize("failure", ["regional-total", "ordinary-total", "font-file"])
def test_budget_failures_stop_before_asset_content_reads(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    data = _regional_bundle(tmp_path)
    if failure == "regional-total":
        for row in data["files"]:
            if "/gml-han-" in row["path"]:
                row["bytes"] = 1024 * 1024
    elif failure == "ordinary-total":
        for row in data["files"]:
            if not row["path"].endswith(".woff"):
                row["bytes"] = 2 * 1024 * 1024
    else:
        row = next(row for row in data["files"] if "/gml-han-" in row["path"])
        row["bytes"] = 1024 * 1024 + 1
    save_descriptor(tmp_path, data)
    reads: list[str] = []

    def descriptor_only(path: Path, maximum: int) -> bytes:
        reads.append(path.name)
        assert path.name == WEB_DESCRIPTOR
        result = path.read_bytes()
        assert len(result) <= maximum
        return result

    monkeypatch.setattr(web_bundle, "_read_regular", descriptor_only)
    with pytest.raises(WebBundleError):
        web_bundle.load_protected_bundle(tmp_path)
    assert reads == [WEB_DESCRIPTOR]


def test_large_woff_allowance_is_specific_to_regional_font_names() -> None:
    content = (FONTS / "gml-han-tw-vf-00.woff").read_bytes()
    validate_presentation_file("assets/gml-han-tw-vf-00-abcdefgh.woff", content)
    with pytest.raises(ValueError, match="Invalid public font"):
        validate_presentation_file("assets/unrelated-abcdefgh.woff", content)

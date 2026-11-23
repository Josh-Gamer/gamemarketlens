# Controlled publication fonts

GMLText Regular and GMLDisplay Semibold are renamed static derivatives of
[Noto Sans SC](https://github.com/notofonts/noto-cjk/tree/f8d157532fbfaeda587e826d4cd5b21a49186f7c),
version2.004. The original regional source is
`Sans/Variable/TTF/Subset/NotoSansSC-VF.ttf`; the regular font's Hangul
extension uses `Sans/Variable/TTF/NotoSansCJKsc-VF.ttf` at the same commit.
The accompanying OFL.txt grants applicable modification, redistribution and
embedding rights; it is distributed with both derivatives. These are not fonts
extracted from the private design references.

FontTools4.66.0 instanced weights400 and600. Regular retains all 30,890 prior
codepoints and their horizontal metrics, adding Hangul syllables and available
Jamo for 42,420 codepoints. The source's alternate shaping features are excluded:
the current renderer draws its cmap glyphs directly. This is not an assertion
of universal script or complex-shaping support. The semibold display subset
still keeps U+0020–U+024E and U+2000–U+206F;
CJK headings fall back to the full regular font. Internal family/PostScript/full
names were changed to GMLText/GMLDisplay; the manifest pins source and output
SHA-256, sizes and `gml-noto-sc-2.004-pictographs-v4`. The regular entry pins its
full upstream source; the top-level source digest remains the original regional
source for the unchanged display font. Runtime checks both output digests, rejects
missing glyphs and embeds selectable subsets with ToUnicode mappings. There is
no export-time font network request. Local renderer acceptance loads the tracked
package fonts. Actual material CI owns the complete install/build/loading gate.

Rebuild offline with the pinned full upstream file and either approved regular
font baseline, using the existing FontTools4.66.0 dependency:

```text
python -m tools.brand.extend_publication_hangul SOURCE_TTF BASELINE_TTF OUTPUT_TTF
```

This first build produces the pinned Hangul baseline. To reproduce the shipped
regular font, extend that baseline with the weight-400 standalone outlines from
[Noto Emoji](https://github.com/google/fonts/tree/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/notoemoji),
Copyright 2013 Google LLC, licensed under the accompanying SIL OFL 1.1.
The regular font adds 1,179 single pictographs within U+1F300–U+1FAFF. The
monochrome PDF preserves U+FE0E and U+FE0F as selectable, zero-width presentation
selectors alongside their base characters. This
build does not shape emoji sequences. The input hashes are checked before
building, and the manifest identifies the expected output.

```text
python -m tools.brand.extend_publication_pictographs HANGUL_BASELINE NOTO_EMOJI_TTF OUTPUT_TTF
```

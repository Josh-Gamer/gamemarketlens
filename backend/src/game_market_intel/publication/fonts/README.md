# Controlled publication fonts

GMLText Regular and GMLDisplay Semibold are renamed static derivatives of
[Noto Sans SC](https://github.com/notofonts/noto-cjk/tree/f8d157532fbfaeda587e826d4cd5b21a49186f7c),
version2.004, source `Sans/Variable/TTF/Subset/NotoSansSC-VF.ttf`.
The accompanying OFL.txt grants applicable modification, redistribution and
embedding rights; it is distributed with both derivatives. These are not fonts
extracted from the private design references.

FontTools4.66.0 instanced weights400 and600. Regular keeps the Simplified Chinese
repertoire. The semibold display subset keeps U+0020–U+024E and U+2000–U+206F;
CJK headings fall back to the full regular font. Internal family/PostScript/full
names were changed to GMLText/GMLDisplay; the manifest pins source and output
SHA-256, sizes and `gml-noto-sc-2.004-v1`. Runtime checks both digests, rejects
missing glyphs and embeds selectable subsets with ToUnicode mappings. There is
no export-time font network request. Local renderer acceptance loads the tracked
package fonts; actual material CI owns the complete install/build/loading gate.

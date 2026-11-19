"""Keep the pinned ReportLab TrueType subsets selectable outside the BMP."""

from __future__ import annotations

import re
from typing import Any

from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]

# ReportLab 5.0.1 emits supplementary scalars as 5/6 hex digits in bfchar
# destinations. PDF Unicode strings need two UTF-16BE code units instead.
_SUPPLEMENTARY = re.compile(r"(?m)^(<[0-9A-F]{2}> )<([0-9A-F]{5,6})>$")


def _utf16_destination(match: re.Match[str]) -> str:
    scalar = chr(int(match[2], 16))
    return f"{match[1]}<{scalar.encode('utf-16-be').hex().upper()}>"


class PublicationFont(TTFont):  # type: ignore[misc]
    def addObjects(self, doc: Any) -> None:
        state = self.state[doc]
        affected = [
            self.getSubsetInternalName(index, doc)[1:]
            for index, codes in enumerate(state.subsets)
            if any(code > 0xFFFF for code in codes)
        ]
        super().addObjects(doc)
        for name in affected:
            mapping = doc.idToObject[doc.idToObject[name].ToUnicode.name]
            mapping.content = _SUPPLEMENTARY.sub(_utf16_destination, mapping.content)

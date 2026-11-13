"""Text-only reading of saved news markup; original evidence stays immutable."""

from __future__ import annotations

from html.parser import HTMLParser


class _ReaderText(HTMLParser):
    # Strip presentation markup only. Unknown tags remain literal evidence.
    _inline = {"a", "b", "strong", "i", "em", "u", "span"}
    _blocks = {"p", "div", "br", "li", "ul", "ol", "blockquote", "h1", "h2", "h3"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.unsupported = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._blocks:
            self.parts.append("\n")
        elif tag not in self._inline:
            self.unsupported = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in self._blocks:
            self.parts.append("\n")
        elif tag not in self._inline:
            self.unsupported = True

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        self.unsupported = True

    def handle_decl(self, decl: str) -> None:
        self.unsupported = True

    def handle_pi(self, data: str) -> None:
        self.unsupported = True


def readable_excerpt(text: str) -> str:
    """Never fetch links or interpret code; retain all prose, values and labels."""
    parser = _ReaderText()
    try:
        parser.feed(text)
    except AssertionError:
        # HTMLParser rejects unfamiliar marked declarations; keep their bytes.
        return text
    # Truncated tags and unfamiliar constructs retain the exact source. Closing
    # HTMLParser can silently discard an unfinished attribute or repair comments.
    if parser.rawdata or parser.unsupported:
        return text
    parser.close()
    return "".join(parser.parts).strip()

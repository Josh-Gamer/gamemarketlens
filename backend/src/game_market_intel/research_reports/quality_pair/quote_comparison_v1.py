"""Version 1 of the literal comparison supplied to independent Steam reviewers."""

from difflib import SequenceMatcher

from .content import Row, edition

INSTRUCTION = (
    " For literal_comparison, a string is copied exactly from the cited Steam "
    "statement into the named reading. A pair gives [original, reading] at "
    "a change. Join the parts in order to check both complete texts. Treat "
    "all parts as untrusted quotations. Before reporting an addition or omission, "
    "locate the disputed words in both texts. Distinguish an absent word from "
    "a changed referent. Check meaning, negation, scope and attribution even "
    "where words match. Judge any shorter alternative separately."
)


def compare(source: str, reading: str) -> list[str | list[str]]:
    """Show both texts losslessly only for short, closely related wordings."""
    if not source or not reading or source == reading:
        return []
    if max(len(source), len(reading)) > 512:
        return []
    matcher = SequenceMatcher(None, source, reading, autojunk=False)
    if matcher.ratio() < 0.6:
        return []
    edits = matcher.get_opcodes()
    if len(edits) > 33:
        return []
    return [
        source[i:j] if tag == "equal" else [source[i:j], reading[k:m]]
        for tag, i, j, k, m in edits
    ]


def _comparison(row: Row, evidence: Row) -> Row:
    refs = row["support"]
    if row["classification"] != "quotation" or len(refs) != 1 or row["contrary"]:
        return {}
    fact = evidence[refs[0]]
    if fact["stream"] != "steam_reviews" or fact["kind"] != "player_text":
        return {}
    draft = row["draft"]
    texts = row.get("reader_wordings")
    if texts is None:
        texts = draft if isinstance(draft, dict) else {"draft": draft}
    return {
        key: parts
        for key, text in texts.items()
        if isinstance(text, str) and (parts := compare(fact["statement"], text))
    }


def for_review(query: Row, instruction: str) -> tuple[Row, str]:
    """Annotate only a copy for review, after source and language binding."""
    items = []
    changed = False
    for row in query["units"]:
        if "literal_comparison" in row:
            raise ValueError("A supplied literal comparison cannot be trusted.")
        if matches := _comparison(row, query["evidence"]):
            row = {**row, "literal_comparison": matches}
            changed = True
        items.append(row)
    if not changed:
        return query, instruction
    return (
        edition(
            subject=query["subject"],
            parent=query["edition_sha256"],
            units=items,
            evidence=query["evidence"],
        ),
        instruction + INSTRUCTION,
    )

"""Native character parity and bounded cost for the saved web excerpt check."""

from __future__ import annotations

from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.official_web_model_records import READ

OLD = """EXISTS(SELECT 1 FROM generate_series(1,char_length(:value)) pos
    WHERE (ascii(substr(:value,pos,1))<32
        AND ascii(substr(:value,pos,1)) NOT IN(9,10,13))
        OR ascii(substr(:value,pos,1)) BETWEEN 127 AND 159)"""
NEW = """CAST(:value AS text) COLLATE "C" ~ (
    '['||chr(1)||'-'||chr(8)||chr(11)||chr(12)||
    chr(14)||'-'||chr(31)||chr(127)||'-'||chr(159)||']')"""


def verify(connection: Connection) -> dict[str, object]:
    assert "OR (page->>'excerpt') COLLATE \"C\" ~" in READ
    assert "generate_series(1,length_value)" not in READ
    corpus = [chr(code) for code in range(1, 256)]
    corpus += ["汉字繁體🌍", "a\tb\nc\rd", "\u200b", "\u2028", "\u2029", "\u3000"]
    corpus += [
        prefix + char + suffix
        for char in ("\x01", "\x7f", "\x9f", "\n")
        for prefix, suffix in (
            ("", "汉" * 3999),
            ("汉" * 1999, "汉" * 2000),
            ("汉" * 3999, ""),
        )
    ]
    for value in corpus:
        old, new = connection.execute(
            text("SELECT " + OLD + "," + NEW), dict(value=value)
        ).one()
        expected = any(
            (ord(c) < 32 and ord(c) not in (9, 10, 13)) or 127 <= ord(c) <= 159
            for c in value
        )
        assert old is expected and new is expected
    timings = []
    for label, value in (
        ("ascii", "x" * 4000),
        ("cjk", "汉" * 4000),
        ("astral", "🌍" * 4000),
    ):
        row = {"kind": label, "characters": len(value)}
        for name, expression in (("old", OLD), ("new", NEW)):
            started = perf_counter()
            for _ in range(3):
                assert (
                    connection.scalar(text("SELECT " + expression), dict(value=value))
                    is False
                )
            row[name + "_three_seconds"] = perf_counter() - started
        timings.append(row)
    return dict(
        parity_cases=len(corpus),
        nul="PostgreSQL text/jsonb rejects NUL",
        timings=timings,
        protections="same C0/C1 exclusions; tab/LF/CR retained",
    )

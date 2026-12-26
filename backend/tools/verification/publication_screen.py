"""Screen staged text or a whole public push without echoing private matches."""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

# Keep patterns specific. Ordinary assignments, examples, sample content and
# publisher permissions still require human review. No values in diagnostics.
_RULES = {
    "credential": re.compile(
        rb"(?<![a-zA-Z0-9])(?:sk-(?:proj-|svcacct-)?[a-zA-Z0-9_-]{36,}"
        rb"|gh[pousr]_[a-zA-Z0-9]{35,}|github_pat_[a-zA-Z0-9_]{50,}"
        rb"|rnd_[a-zA-Z0-9_-]{26,}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{20,})"
    ),
    "private key": re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    "connection": re.compile(
        rb"(?i)\b(?:postgres(?:ql)?(?:\+\w+)?|mysql|redis|mongodb)://"
        rb"[^/\s:@]+:[^/\s@]+@"
    ),
    "authorization": re.compile(rb"(?i)\b(?:bearer|basic)[ \t]+[a-z0-9+/_.-]{24,}"),
    "model reference": re.compile(
        rb"\b(?:resp_[a-zA-Z0-9_-]{50,}(?![\w-])|req_[a-fA-F0-9]{32}\b)"
    ),
    "deployment reference": re.compile(rb"\b(?:dep|srv)-[a-z0-9]{10,}\b"),
}


def findings(raw: bytes) -> set[str]:
    """Git emits NUL-delimited messages, alternating with text patches."""
    result: set[str] = set()
    for index, block in enumerate(raw.split(b"\0")):
        for line in block.splitlines():
            if index % 2 or line.startswith(b"+"):
                result.update(key for key, rule in _RULES.items() if rule.search(line))
    return result


def screen(root: Path, revisions: tuple[str, str] | None = None) -> set[str]:
    args = ["diff", "--cached"]
    if revisions is not None:
        if revisions[0] == revisions[1] or not all(
            re.fullmatch(r"[0-9a-f]{40}", sha) and sha != "0" * 40 for sha in revisions
        ):
            raise ValueError("Invalid publication range.")
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", *revisions],
            cwd=root,
            capture_output=True,
            timeout=30,
            check=True,
        )
        args = [
            "log",
            "--diff-merges=first-parent",
            "--format=%x00%B%x00",
            "..".join(revisions),
        ]
    result = subprocess.run(
        [
            "git",
            *args,
            "--no-renames",
            "--no-textconv",
            "--no-ext-diff",
            "--no-color",
            "--unified=0",
            "--patch",
            "--",
        ],
        cwd=root,
        capture_output=True,
        timeout=30,
        check=True,
    )
    return findings(result.stdout)


def require_clear(categories: set[str]) -> None:
    if categories:
        raise ValueError("Review public text for " + ", ".join(sorted(categories)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--range", nargs=2, metavar=("BASE", "HEAD"))
    pair = parser.parse_args().range
    try:
        selected = (pair[0], pair[1]) if pair else None
        require_clear(screen(Path(__file__).resolve().parents[3], selected))
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Public text screening unavailable.") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("No publication markers found in the selected Git text.")

"""Read bounded verification event streams without loading a workload driver."""

import json
from typing import Any


def event_records(content: str) -> list[dict[str, Any]]:
    """Read every complete event, including adjacent pre-fix JSON records.

    Reject truncated or mixed event data; never discard a failed event to make a
    completed workload pass. Ordinary server log lines are outside this stream.
    """
    decoder = json.JSONDecoder()
    records = []
    for line in content.splitlines():
        if not line.startswith('{"event":'):
            continue
        remaining = line
        while remaining:
            value, end = decoder.raw_decode(remaining)
            if type(value) is not dict or type(value.get("event")) is not str:
                raise ValueError("Invalid queue verification event.")
            records.append(value)
            remaining = remaining[end:].lstrip()
    return records

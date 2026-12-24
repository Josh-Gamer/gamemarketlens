"""One source vocabulary for provider limits, PostgreSQL and the worker."""

from .experiment_native_steps import HISTORY, LAST, REFERENCES, ROOT, WIDTH, Route
from .experiment_sources import CALLS, GROUPS, Call

FIRST = ROOT[0]
_DURATIONS = {start: seconds for start, _, seconds in GROUPS}
_STORE = tuple(c for c in CALLS if c.provider == "steam")
_PRICE = tuple(c for c in CALLS if c.provider == "itad")
CONTACTS = (
    *_STORE,
    *_PRICE[:-1],
    *_PRICE[1:-1],
    _PRICE[-1],
    *(
        c.model_copy(update={"group": group})
        for group in range(1, REFERENCES + 1)
        for c in _STORE
    ),
)
TURNS = (
    (42, 42, _DURATIONS[9]),
    (43, 46, _DURATIONS[10]),
    (47, 49, _DURATIONS[14]),
    (50, 51, _DURATIONS[14]),
    (HISTORY, HISTORY, _DURATIONS[41]),
    *(
        (i, i + end, _DURATIONS[original])
        for start in range(HISTORY + 1, LAST + 1, WIDTH)
        for i, end, original in ((start, 0, 9), (start + 1, WIDTH - 2, 10))
    ),
)


def contacts(path: Route) -> tuple[Call, ...]:
    if not path or any(type(i) is not int or not FIRST <= i <= LAST for i in path):
        raise ValueError("Invalid physical source slots.")
    return tuple(CONTACTS[i - FIRST] for i in path)


# The SC150 successor alone adds the 34-second quote plus scheduler overhead.
# TURNS also generates the immutable earlier SQL migration definitions.
LOOKUP_TURN_SECONDS = 38
# SC151 changes only new acquisition leases, never the first-send clock.
LOOKUP_LEASE_SECONDS = 180
# SC159 bounds a single adaptive source grant, independent of material age.
MAX_SOURCE_LEASE_SECONDS = 240


def turn(path: Route, first: int, *, lookup_retry: bool = False) -> tuple[int, int]:
    if type(lookup_retry) is not bool:
        raise ValueError("Invalid lookup timing scope.")
    for start, end, duration in TURNS:
        if lookup_retry and start == 47:
            duration = LOOKUP_TURN_SECONDS
        if start == first and start in path:
            offset = path.index(start)
            if path[offset : offset + end - start + 1] == tuple(range(start, end + 1)):
                return end, duration
    raise ValueError("Unplanned or incomplete source turn.")

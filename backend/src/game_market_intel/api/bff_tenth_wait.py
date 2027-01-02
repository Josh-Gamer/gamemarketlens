"""Pre-admission waiting for two precommitted names on one installed receiver."""

import re
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

SC184 = "gml-security-v184-standing-tenth"
SC185 = "gml-security-v185-standing-eleventh"
SC186 = "gml-security-v186-standing-twelfth"
SC187 = "gml-security-v187-standing-successions"
SC188 = "gml-security-v188-standing-expired"
SC189 = "gml-security-v189-standing-replacement"
# The wait still requires the configured session and the next name intent.
WAIT_PROFILES = (SC184, SC185, SC186, SC187, SC188, SC189)
SELECTION_PROFILES = (SC188, SC189)
FORMAT = "standing-choice-z10-v1"
WAIT_SECONDS = 180
CONTINUATION_WAIT_SECONDS = 240
SELECTION_SECONDS = 600
# Frozen 29820 bounds are also used to verify the historical bookings.
_LEGACY_SELECTION = range(24, 28)
SUCCESSOR_CYCLES = range(_LEGACY_SELECTION.stop, 34)
# 34450 and 34541 extend protocol eligibility only. Each round still needs
# its own signed grant, installation, session and remaining actual budget.
CONTINUATION_CYCLES = range(SUCCESSOR_CYCLES.stop, 40)
_READBACK_CYCLES = (*SUCCESSOR_CYCLES, *CONTINUATION_CYCLES)
_SELECTION_CYCLES = (*_LEGACY_SELECTION, *_READBACK_CYCLES)


def wait_seconds(cycle: int) -> int:
    """Only new continuations get the longer name wait, never source time."""
    if type(cycle) is not int or cycle not in _SELECTION_CYCLES:
        raise ValueError("Invalid wait cycle.")
    return CONTINUATION_WAIT_SECONDS if cycle in CONTINUATION_CYCLES else WAIT_SECONDS


def selection_login(
    plan: str, first: str, third: str, original: str, cycle: int
) -> str:
    """Bind both intents to the reviewed plan and its single round."""
    if type(cycle) is not int or cycle not in _SELECTION_CYCLES:
        raise ValueError("Invalid selection cycle.")
    return digest(
        [
            "standing-selection-v1",
            cycle,
            plan,
            first,
            third,
            original,
            SELECTION_SECONDS,
        ]
    )


@dataclass(frozen=True, slots=True, repr=False)
class TenthWait:
    plan: str
    first: str
    third: str
    login: str

    def __post_init__(self) -> None:
        pins = (self.plan, self.first, self.third, self.login)
        if len({*pins, "0" * 64}) != 5 or not all(
            type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin) for pin in pins
        ):
            raise ValueError("Invalid receiver wait configuration.")

    def name_seconds(self, session: UUID, contract: str) -> int | None:
        if type(session) is not UUID or not session.int:
            return None
        original = sha256(str(session).encode("ascii")).hexdigest()
        if self.login == digest(["standing-z10-wait-login-v1", self.plan, original]):
            return WAIT_SECONDS
        cycle = self._selection_cycle(original, contract)
        return None if cycle is None else wait_seconds(cycle)

    def matches(self, session: UUID, contract: str) -> bool:
        return self.name_seconds(session, contract) is not None

    def _selection_cycle(self, original: str, contract: str) -> int | None:
        if contract in SELECTION_PROFILES:
            cycles = _SELECTION_CYCLES if contract == SC189 else _LEGACY_SELECTION
            for cycle in cycles:
                if self.login == selection_login(
                    self.plan, self.first, self.third, original, cycle
                ):
                    return cycle
        return None

    def retains(self, session: UUID, contract: str) -> bool:
        if type(session) is not UUID or not session.int:
            return False
        original = sha256(str(session).encode("ascii")).hexdigest()
        return self._selection_cycle(original, contract) is not None

    def supports_readback(self, session: UUID, contract: str) -> bool:
        """Only a successor's installed login can opt into a split response."""
        if contract != SC189 or type(session) is not UUID or not session.int:
            return False
        original = sha256(str(session).encode("ascii")).hexdigest()
        return any(
            self.login
            == selection_login(self.plan, self.first, self.third, original, cycle)
            for cycle in _READBACK_CYCLES
        )

    def requires_ready(self, session: UUID, contract: str) -> bool:
        """The installed login, not a client header, selects the protocol."""
        from .bff_choice_ready import READY_CYCLES

        if not self.supports_readback(session, contract):
            return False
        original = sha256(str(session).encode("ascii")).hexdigest()
        return any(
            self.login
            == selection_login(self.plan, self.first, self.third, original, cycle)
            for cycle in READY_CYCLES
        )

    def receipt(self, receiver: str) -> str:
        # Keep historical receipts independent of the transient ready gate.
        fields = [FORMAT, receiver, self.first, self.third, self.login]
        return digest(fields)

    def hint(self, until: int, session: UUID, contract: str) -> str | None:
        seconds = self.name_seconds(session, contract)
        if seconds is None:
            return None
        return f"z10.{seconds}.{until}.{self.first}.{self.third}"

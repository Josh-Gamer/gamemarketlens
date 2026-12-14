"""Exercise metadata-only custody across the primary and cleanup workers."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_lookup_vault import _receipt, _state
from game_market_intel.services import experiment_token_custody as vault
from game_market_intel.services.lookup_snapshot import Inspection, Order, Row

if TYPE_CHECKING:
    from test_experiment_token_custody import (
        NEXT,
        ORIGINAL,
        SYNTHETIC,
        Keys,
        Sink,
        Store,
    )
else:
    from tests.unit.test_experiment_token_custody import (
        NEXT,
        ORIGINAL,
        SYNTHETIC,
        Keys,
        Sink,
        Store,
    )


class Cells(Store):
    def __init__(self) -> None:
        super().__init__()
        self.cipher: vault.Envelope | None = None
        self.fetches: list[str] = []
        self.corrupt_read = False

    def replace(
        self,
        scope: vault.Scope,
        prior: vault.State | None,
        new: vault.State,
        purpose: vault.Purpose,
    ) -> bool:
        value = new.held if new.stage == "sealed" else self.cipher
        if new.stage == "destroyed":
            value = None
        metadata = replace(
            new, held=None, commitment=value.commitment if value else None
        )
        if not super().replace(scope, prior, metadata, purpose):
            return False
        self.cipher = value
        return True

    def fetch(self, scope: vault.Scope, worker: str) -> vault.Envelope:
        assert scope == self.scope and self.cipher
        state = self.grant
        if not state or (state.stage, worker) not in (
            ("sealed", ORIGINAL),
            ("recovering", NEXT),
        ):
            raise vault.CustodyUnavailable()
        self.fetches.append(worker)
        if self.corrupt_read:
            return replace(self.cipher, ciphertext=b"unrelated")
        return self.cipher


@pytest.mark.parametrize("failure", ("none", "lost", "changed", "corruption"))
def test_claim_precedes_cell_and_key_access(failure: str) -> None:
    cells = Cells()
    keys, sink = Keys(cells), Sink()
    first = vault.Custodian(cells, keys, sink, ORIGINAL, lambda: cells.now)
    second = vault.Custodian(cells, keys, sink, NEXT, lambda: cells.now)
    scope = cells.scope
    sealed = first.receive(scope, cells.journal, SYNTHETIC, scope.mandate.until)
    assert sealed.commitment and not sealed.held and cells.cipher
    with pytest.raises(vault.CustodyUnavailable):
        cells.fetch(scope, NEXT)
    assert cells.fetches == [ORIGINAL] and keys.reads == 0
    if failure == "none":
        final = second.recover(scope)
        assert final.stage == "destroyed" and not final.commitment and not cells.cipher
        assert keys.reads == sink.calls == 1 and cells.fetches == [ORIGINAL, NEXT]
        assert second.recover(scope) == final
        return
    if failure == "lost":
        cells.ack = "recovering"
    elif failure == "changed":
        cells.cipher = replace(cells.cipher, ciphertext=b"unrelated")
    else:
        cells.corrupt_read = True
    for _ in range(2):
        with pytest.raises(vault.CustodyUnavailable):
            second.recover(scope)
    assert keys.reads == sink.calls == 0
    assert cells.fetches == (
        [ORIGINAL, NEXT] if failure == "corruption" else [ORIGINAL]
    )
    cells.now = sealed.until
    assert second.expire(scope).stage == "destroyed"
    assert cells.cipher is None


@pytest.mark.parametrize("corrupt", (None, "b" * 64))
def test_damage_preserves_disposal_but_no_decryption(corrupt: str | None) -> None:
    cells = Cells()
    key = cells.scope.key
    end = cells.scope.mandate.until
    rows = []
    for stage in ("receiving", "sealed"):
        fact = vault.Fact.model_validate(
            dict(at=cells.now, stage=stage, worker=ORIGINAL)
        )
        rows.append(
            Row.model_construct(
                stamp=cells.now,
                stage=stage,
                bound=key,
                expires=end if stage == "receiving" else None,
                worker=ORIGINAL,
                proof=_receipt(key, fact, "a" * 64),
            )
        )
    view = Inspection.model_construct(
        order=Order.model_construct(executor=ORIGINAL, custodian=NEXT),
        facts=tuple(rows),
        cell_digest=corrupt,
    )
    state = _state(view, key)
    assert state and state.until == end and state.stage == "sealed"
    assert state.commitment is None and state.held is None
    with pytest.raises(vault.CustodyUnavailable):
        _state(view, "d" * 64)
    cells.grant = state
    cells.cipher = vault.Envelope(b"x" * 12, b"damaged")
    keys, sink = Keys(cells), Sink()
    successor = vault.Custodian(cells, keys, sink, NEXT, lambda: cells.now)
    with pytest.raises(vault.CustodyUnavailable):
        successor.recover(cells.scope)
    with pytest.raises(vault.CustodyUnavailable):
        successor.expire(cells.scope)
    cells.now = end
    disposed = successor.expire(cells.scope)
    assert disposed.stage == "destroyed" and not cells.cipher
    assert not cells.fetches and not keys.reads and not sink.calls
    assert all(event.stage != "revoked" for event in disposed.history)

"""Owner-bound strategic commands; no implicit commit or provider activity."""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_receipt import (
    StrategyAction,
    StrategyReceipt,
    StrategyStage,
)
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload


class PostgresqlStrategyRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def _bound(self) -> None:
        self._assert_active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def plan(self) -> StrategyPlan | None:
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        value = self._session.execute(
            text(
                "SELECT plan FROM gmi.strategy_control "
                "WHERE owner_user_id=:owner AND enabled"
            ),
            {"owner": self._owner},
        ).scalar_one_or_none()
        if value is None:
            return None
        result = StrategyPlan.model_validate_json(json.dumps(value))
        if result.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        return result

    def command(
        self,
        report_id: str,
        run_id: UUID | None,
        action: StrategyAction,
        *,
        binding: str | None = None,
        plan: StrategyPlan | None = None,
        request: StrategyRequest | None = None,
        prior: UUID | None = None,
        stage: StrategyStage | None = None,
        amount: int | None = None,
        payload: bytes | None = None,
    ) -> StrategyReceipt | None:
        require_report_id(report_id)
        self._bound()
        inputs = (
            [
                {
                    "report_id": row.report_id,
                    "original_sha256": row.original_sha256,
                }
                for row in request.selections
            ]
            if request is not None
            else None
        )
        result = risk_command(
            self._session,
            text(
                "SELECT gmi.strategy_command(:owner,:report,:run,:action,:stage,"
                ":prior,:binding,CAST(:plan AS jsonb),CAST(:inputs AS jsonb),"
                ":amount,:payload)"
            ),
            {
                "owner": self._owner,
                "report": report_id,
                "run": run_id,
                "action": action,
                "stage": stage,
                "prior": prior,
                "binding": binding,
                "plan": plan.model_dump_json() if plan else None,
                "inputs": json.dumps(inputs) if inputs is not None else None,
                "amount": amount,
                "payload": payload,
            },
        )
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        if result == {"outcome": "absent"} and action == "inspect":
            return None
        receipt = StrategyReceipt.model_validate_json(json.dumps(result))
        if (
            receipt.owner_user_id != self._owner
            or receipt.report_id != report_id
            or (run_id is not None and receipt.run_id != run_id)
            or (plan is not None and receipt.plan != plan)
            or (binding is not None and receipt.binding_sha256 != binding)
        ):
            raise ResearchCostUnavailable()
        return receipt

    def read(
        self, report_id: str, run_id: UUID | None = None
    ) -> tuple[SavedStrategy, StrategyReceipt] | None:
        captured = self.read_snapshot(report_id, run_id)
        if captured is None:
            return None
        payload, receipt = captured
        return payload.validate(report_id, receipt), receipt

    def read_snapshot(
        self, report_id: str, run_id: UUID | None = None
    ) -> tuple[StoredStrategyPayload, StrategyReceipt] | None:
        require_report_id(report_id)
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        payload = self._session.execute(
            text("SELECT gmi.read_strategy(:owner,:report,:run)"),
            {"owner": self._owner, "report": report_id, "run": run_id},
        ).scalar_one()
        if payload is None:
            return None
        captured = StoredStrategyPayload.capture(payload)
        if run_id is not None and captured.selected != run_id:
            raise ResearchCostUnavailable()
        receipt = self.command(report_id, captured.selected, "inspect")
        if receipt is None:
            raise ResearchCostUnavailable()
        return captured, receipt

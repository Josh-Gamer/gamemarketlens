"""One cancellation and deadline owner for source and model work."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from threading import Event

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)


class JointExecution:
    def __init__(
        self,
        deadline: datetime,
        clock: Callable[[], datetime],
        executor: ResearchReportSyncExecutor | None = None,
    ) -> None:
        self.deadline, self.clock = deadline, clock
        self.cancelled = Event()
        self.executor = executor or InlineResearchReportExecutor()

    def check(self) -> None:
        if self.cancelled.is_set() or self.clock() >= self.deadline:
            raise JointStop("deadline")

    def stop(self) -> None:
        self.cancelled.set()

    async def run[T](self, operation: Callable[[], T], *, cleanup: bool = False) -> T:
        if not cleanup:
            self.check()
        task = asyncio.create_task(self.executor.run(operation))
        interrupted = False
        while True:
            try:
                result = await asyncio.shield(task)
                break
            except asyncio.CancelledError:
                if task.cancelled():
                    raise
                self.stop()
                interrupted = True
        if interrupted:
            raise asyncio.CancelledError()
        if not cleanup:
            self.check()
        return result

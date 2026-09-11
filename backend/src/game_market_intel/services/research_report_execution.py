"""Synchronous report-pipeline execution seam; default callers stay inline."""

from collections.abc import Callable
from typing import Protocol


class ResearchReportSyncExecutor(Protocol):
    async def run[T](self, operation: Callable[[], T]) -> T: ...


class InlineResearchReportExecutor:
    async def run[T](self, operation: Callable[[], T]) -> T:
        return operation()

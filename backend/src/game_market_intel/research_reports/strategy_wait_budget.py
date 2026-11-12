"""Opt-in strategic role timing, never a provider-latency or admission promise.

Only new plans explicitly carrying this version select these bounds. Existing
plans and other model families keep their frozen deadlines and accounting.
"""

from typing import Literal

StrategyWaitProfile = Literal["strategic-role-wait-v1"]

STRATEGY_SYNTHESIS_SECONDS = 600
STRATEGY_REVIEW_SECONDS = 300
STRATEGY_BETWEEN_ROLES_SECONDS = 30
STRATEGY_AFTER_REVIEW_SECONDS = 30
STRATEGY_OPERATION_SECONDS: Literal[960] = 960
STRATEGY_REVIEW_HEADROOM_SECONDS = (
    STRATEGY_BETWEEN_ROLES_SECONDS
    + STRATEGY_REVIEW_SECONDS
    + STRATEGY_AFTER_REVIEW_SECONDS
)

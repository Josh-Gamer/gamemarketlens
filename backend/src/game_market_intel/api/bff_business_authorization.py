"""Scope server authorization to one ASGI request and its owned workers."""

from starlette.types import ASGIApp, Receive, Scope, Send

from game_market_intel.authentication.business_session import authorization_scope


class BusinessAuthorizationScope:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        with authorization_scope():
            await self.app(scope, receive, send)

"""Provider-neutral authentication/session service foundation."""

from game_market_intel.authentication.csrf import (
    CsrfHmacKeyring,
    SessionCsrfBootstrapResult,
    SessionCsrfBootstrapService,
)
from game_market_intel.authentication.current_session import (
    CookieDisposition,
    CurrentSessionOutcome,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationOutcome,
    SessionMutationRequestMetadata,
)
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_inventory import (
    OwnApplicationSessionSummary,
    OwnSessionInventoryOutcome,
    OwnSessionInventoryResult,
    OwnSessionInventoryService,
)
from game_market_intel.authentication.session_revocation import (
    AllSessionsRevocationResult,
    CurrentSessionRevocationResult,
    OtherSessionRevocationResult,
    OwnSessionRevocationService,
)
from game_market_intel.authentication.session_rotation import (
    CurrentSessionRotationCookieAction,
    CurrentSessionRotationOutcome,
    CurrentSessionRotationResult,
    CurrentSessionRotationService,
    SessionCredentialReplacementIntent,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)

__all__ = [
    "ApplicationSessionTokenCodec",
    "SessionHmacKeyring",
    "CurrentSessionService",
    "CurrentSessionOutcome",
    "CookieDisposition",
    "SafeAuthenticatedSessionContext",
    "CurrentSessionResolution",
    "CsrfHmacKeyring",
    "SessionCsrfBootstrapService",
    "SessionCsrfBootstrapResult",
    "SessionMutationGuard",
    "SessionMutationOutcome",
    "SessionMutationRequestMetadata",
    "SessionMutationAuthorizationResult",
    "OwnSessionInventoryService",
    "OwnSessionInventoryOutcome",
    "OwnApplicationSessionSummary",
    "OwnSessionInventoryResult",
    "SafeBrowserClientMetadata",
    "CurrentSessionRotationService",
    "CurrentSessionRotationOutcome",
    "CurrentSessionRotationCookieAction",
    "SessionCredentialReplacementIntent",
    "CurrentSessionRotationResult",
    "OwnSessionRevocationService",
    "CurrentSessionRevocationResult",
    "OtherSessionRevocationResult",
    "AllSessionsRevocationResult",
]

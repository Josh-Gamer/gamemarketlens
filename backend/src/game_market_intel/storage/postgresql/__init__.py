"""Safe PostgreSQL workspace foundation exports."""

from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionOutcome,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    OidcAuthorizationAttemptCleanupResult,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptCreateResult,
    OidcAuthorizationAttemptFailureResult,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.postgresql.account_models import (
    SAFE_CLIENT_METADATA_MAX_BYTES,
    TOKEN_HASH_BYTE_LENGTH,
    USER_ROLES,
    USER_STATUSES,
    ApplicationSessionRow,
    ExternalIdentityRow,
    UserRow,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)
from game_market_intel.storage.postgresql.auth_models import (
    AUTH_DIGEST_BYTE_LENGTH,
    AUTHENTICATION_CONTROL_SINGLETON_ID,
    EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES,
    OIDC_AUTHORIZATION_FAILURE_CATEGORIES,
    OIDC_AUTHORIZATION_INTENTS,
    SEALED_PKCE_ENVELOPE_BYTE_LENGTH,
    SELF_REGISTRATION_ACTIVATION_FAILURE_CATEGORIES,
    AuthenticationControlStateRow,
    OidcAuthorizationAttemptRow,
    SecurityAuditEventRow,
)
from game_market_intel.storage.postgresql.authenticated_repositories import (
    PostgresqlAuthenticatedAccountRepository,
    PostgresqlAuthenticatedApplicationSessionRepository,
    PostgresqlAuthenticatedExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.base import (
    POSTGRESQL_METADATA,
    POSTGRESQL_SCHEMA,
    PostgresqlBase,
)
from game_market_intel.storage.postgresql.configuration import (
    POSTGRESQL_DRIVER,
    PostgresqlConfigurationError,
    parse_postgresql_url,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.owner_context import (
    OWNER_CONTEXT_SETTING_NAME,
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.pre_auth_resolver import (
    PostgresqlPreAuthResolver,
)
from game_market_intel.storage.postgresql.security_roles import (
    CAPABILITY_ROLE_MEMBERSHIPS,
    CAPABILITY_ROLE_SPECIFICATIONS,
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
    FUNCTION_OWNER_SCHEMA_PRIVILEGES,
    SCHEMA_OWNER_DATABASE_PRIVILEGE,
    CapabilityRoleMembership,
    CapabilityRoleSpecification,
    DatabasePrivilegeRequirement,
    EnvironmentLoginMembership,
    FunctionOwnerSchemaPrivilegeRequirement,
)
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    OperatorPostgresqlSessionFactory,
    PostgresqlSecuritySessionFactories,
    PreAuthPostgresqlSessionFactory,
    create_postgresql_security_session_factories,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)

__all__ = [
    "AUTH_DIGEST_BYTE_LENGTH",
    "AUTHENTICATION_CONTROL_SINGLETON_ID",
    "SAFE_CLIENT_METADATA_MAX_BYTES",
    "TOKEN_HASH_BYTE_LENGTH",
    "USER_ROLES",
    "USER_STATUSES",
    "ApplicationSessionRow",
    "AuthenticationControlStateRow",
    "AuthPersistenceGateway",
    "AuthPersistenceUnitOfWork",
    "AuthPostgresqlSessionFactory",
    "AuthenticatedPostgresqlSessionFactory",
    "CAPABILITY_ROLE_MEMBERSHIPS",
    "CAPABILITY_ROLE_SPECIFICATIONS",
    "CapabilityRoleMembership",
    "CapabilityRoleSpecification",
    "DatabasePrivilegeRequirement",
    "ENVIRONMENT_LOGIN_MEMBERSHIPS",
    "EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES",
    "EnvironmentLoginMembership",
    "ExistingBindingSignInSessionOutcome",
    "ExistingBindingSignInSessionRequest",
    "ExistingBindingSignInSessionResult",
    "ExternalIdentityRow",
    "FUNCTION_OWNER_SCHEMA_PRIVILEGES",
    "FunctionOwnerSchemaPrivilegeRequirement",
    "POSTGRESQL_DRIVER",
    "POSTGRESQL_METADATA",
    "POSTGRESQL_SCHEMA",
    "OWNER_CONTEXT_SETTING_NAME",
    "OperatorPostgresqlSessionFactory",
    "OIDC_AUTHORIZATION_FAILURE_CATEGORIES",
    "OIDC_AUTHORIZATION_INTENTS",
    "OidcAuthorizationAttemptCleanupResult",
    "OidcAuthorizationAttemptConsumeResult",
    "OidcAuthorizationAttemptCreateResult",
    "OidcAuthorizationAttemptFailureResult",
    "OidcAuthorizationAttemptRow",
    "PostgresqlBase",
    "PostgresqlAccountRepository",
    "PostgresqlAuthenticatedAccountRepository",
    "PostgresqlAuthenticatedApplicationSessionRepository",
    "PostgresqlAuthenticatedExternalIdentityRepository",
    "PostgresqlAuthenticatedPersistenceUnitOfWork",
    "PostgresqlAuthPersistenceGateway",
    "PostgresqlAuthPersistenceUnitOfWork",
    "PostgresqlApplicationSessionRepository",
    "PostgresqlConfigurationError",
    "PostgresqlExternalIdentityRepository",
    "PostgresqlPersistenceUnitOfWork",
    "PostgresqlPreAuthPersistenceUnitOfWork",
    "PostgresqlPreAuthResolver",
    "PostgresqlSecuritySessionFactories",
    "PreAuthPostgresqlSessionFactory",
    "SCHEMA_OWNER_DATABASE_PRIVILEGE",
    "SEALED_PKCE_ENVELOPE_BYTE_LENGTH",
    "SELF_REGISTRATION_ACTIVATION_FAILURE_CATEGORIES",
    "SecurityAuditEventRow",
    "UserRow",
    "VerifiedSelfRegistrationActivationRequest",
    "VerifiedSelfRegistrationActivationResult",
    "create_postgresql_engine",
    "create_postgresql_security_session_factories",
    "create_postgresql_session_factory",
    "parse_postgresql_url",
    "set_transaction_local_owner_context",
]

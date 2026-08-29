"""Safe PostgreSQL workspace foundation exports."""

from game_market_intel.storage.postgresql.account_models import (
    SAFE_CLIENT_METADATA_MAX_BYTES,
    TOKEN_HASH_BYTE_LENGTH,
    USER_ROLES,
    USER_STATUSES,
    ApplicationSessionRow,
    ExternalIdentityRow,
    InvitationRow,
    UserRow,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
    PostgresqlInvitationRepository,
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
    OperatorPostgresqlSessionFactory,
    PostgresqlSecuritySessionFactories,
    PreAuthPostgresqlSessionFactory,
    create_postgresql_security_session_factories,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)

__all__ = [
    "SAFE_CLIENT_METADATA_MAX_BYTES",
    "TOKEN_HASH_BYTE_LENGTH",
    "USER_ROLES",
    "USER_STATUSES",
    "ApplicationSessionRow",
    "AuthenticatedPostgresqlSessionFactory",
    "CAPABILITY_ROLE_MEMBERSHIPS",
    "CAPABILITY_ROLE_SPECIFICATIONS",
    "CapabilityRoleMembership",
    "CapabilityRoleSpecification",
    "DatabasePrivilegeRequirement",
    "ENVIRONMENT_LOGIN_MEMBERSHIPS",
    "EnvironmentLoginMembership",
    "ExternalIdentityRow",
    "FUNCTION_OWNER_SCHEMA_PRIVILEGES",
    "FunctionOwnerSchemaPrivilegeRequirement",
    "InvitationRow",
    "POSTGRESQL_DRIVER",
    "POSTGRESQL_METADATA",
    "POSTGRESQL_SCHEMA",
    "OWNER_CONTEXT_SETTING_NAME",
    "OperatorPostgresqlSessionFactory",
    "PostgresqlBase",
    "PostgresqlAccountRepository",
    "PostgresqlAuthenticatedAccountRepository",
    "PostgresqlAuthenticatedApplicationSessionRepository",
    "PostgresqlAuthenticatedExternalIdentityRepository",
    "PostgresqlAuthenticatedPersistenceUnitOfWork",
    "PostgresqlApplicationSessionRepository",
    "PostgresqlConfigurationError",
    "PostgresqlExternalIdentityRepository",
    "PostgresqlInvitationRepository",
    "PostgresqlPersistenceUnitOfWork",
    "PostgresqlPreAuthPersistenceUnitOfWork",
    "PostgresqlPreAuthResolver",
    "PostgresqlSecuritySessionFactories",
    "PreAuthPostgresqlSessionFactory",
    "SCHEMA_OWNER_DATABASE_PRIVILEGE",
    "UserRow",
    "create_postgresql_engine",
    "create_postgresql_security_session_factories",
    "create_postgresql_session_factory",
    "parse_postgresql_url",
    "set_transaction_local_owner_context",
]

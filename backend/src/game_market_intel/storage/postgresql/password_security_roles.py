"""Optional R5 role delta; the predecessor's eight-role manifest is unchanged."""

from typing import Final

from game_market_intel.storage.postgresql.security_roles import (
    CapabilityRoleMembership,
    CapabilityRoleSpecification,
    EnvironmentLoginMembership,
    FunctionOwnerSchemaPrivilegeRequirement,
)

PASSWORD_CAPABILITY_ROLES: Final = (
    CapabilityRoleSpecification("gmi_password_function_owner"),
    CapabilityRoleSpecification("gmi_password_receiver_runtime"),
)
PASSWORD_RECEIVER_MEMBERSHIP: Final = EnvironmentLoginMembership(
    "password_receiver",
    "gmi_password_receiver_runtime",
    inherit=True,
    set_role=False,
)
PASSWORD_SCHEMA_OWNER_MEMBERSHIP: Final = CapabilityRoleMembership(
    granted_role="gmi_password_function_owner",
    member_role="gmi_schema_owner",
    inherit=False,
    set_role=True,
    admin=False,
)
PASSWORD_FUNCTION_OWNER_SCHEMA_PRIVILEGE: Final = (
    FunctionOwnerSchemaPrivilegeRequirement(
        role="gmi_password_function_owner",
        schema="gmi",
        usage=True,
        create=False,
        grant_option=False,
    )
)

"""Bounded explicit configuration for the protected application factory."""

from __future__ import annotations

import base64
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast

from pydantic import SecretStr

from game_market_intel.api.bff_administration_config import (
    ADMINISTRATION_KEYS,
    AdministrationConfiguration,
    administration_configuration,
)
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
)
from game_market_intel.api.bff_itad_config import (
    ITAD_CONFIGURATION_KEY,
    ITAD_KEY,
    itad_configuration,
    itad_key,
)
from game_market_intel.api.bff_joint_config import (
    IGDB_KEYS,
    JOINT_CONFIGURATION_KEY,
    JointKeySource,
    joint_configuration,
)
from game_market_intel.api.bff_opencritic_config import (
    OPENCRITIC_CONFIGURATION_KEY,
    OpenCriticKeySource,
    opencritic_configuration,
)
from game_market_intel.api.bff_password_config import (
    PASSWORD_CONFIGURATION_LIMITS,
    PasswordRecoveryConfiguration,
    password_configuration,
)
from game_market_intel.api.bff_revalidation_config import (
    REVALIDATION_KEYS,
    REVALIDATION_TENANT_KEY,
    PasswordRevalidationConfiguration,
    revalidation_configuration,
)
from game_market_intel.api.bff_trial_config import (
    TRIAL_CONFIGURATION_KEY,
    trial_configuration,
)
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.csrf import CsrfHmacKeyring
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.session_security import SessionHmacKeyring
from game_market_intel.config import AppSettings
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    load_visual_configuration,
)
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import HISTORIC_MODEL, LUNA_MODEL
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url

# This finite table also owns collection-early isolation and documentation tests.
INPUT_LIMITS = {
    "GMI_BFF_MODE": 8,
    "GMI_BFF_EXPECTED_ORIGIN": 2048,
    "GMI_BFF_ISSUER": 2048,
    "GMI_BFF_CLIENT_ID": 255,
    "GMI_BFF_CALLBACK_URI": 2070,
    "GMI_BFF_CONNECTION_ID": 128,
    "GMI_BFF_CONNECTION_NAME": 36,
    "GMI_BFF_C1_CLAIM": 2048,
    "GMI_BFF_OIDC_ORIGINS": 8192,
    "GMI_BFF_LOGIN_CLIENT_SECRET": 4096,
    "GMI_BFF_SESSION_KEYS": 8192,
    "GMI_BFF_CSRF_KEYS": 8192,
    "GMI_BFF_TRANSACTION_KEYS": 8192,
    "GMI_BFF_PKCE_KEYS": 8192,
    "GMI_BFF_AUTH_MUTATION_KEYS": 8192,
    "GMI_BFF_AUTHENTICATED_DATABASE_URL": 4096,
    "GMI_BFF_PREAUTH_DATABASE_URL": 4096,
    "GMI_BFF_AUTH_DATABASE_URL": 4096,
    "GMI_BFF_IGDB_CLIENT_ID": 255,
    "GMI_BFF_IGDB_CLIENT_SECRET": 4096,
    "GMI_BFF_OPENAI_API_KEY": 4096,
    "GMI_BFF_REPORT_MODEL": 255,
}
CONTROLLED_RESEARCH_KEYS = (
    "GMI_BFF_RESEARCH_MODE",
    "GMI_BFF_RESEARCH_OWNER",
    "GMI_BFF_RESEARCH_START",
    "GMI_BFF_RESEARCH_END",
    "GMI_BFF_RESEARCH_POLICY",
    "GMI_BFF_RESEARCH_QUERY",
    "GMI_BFF_RESEARCH_LANGUAGE",
    "GMI_BFF_RESEARCH_IGDB_ID",
)
METADATA_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_METADATA"
STEAM_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_STEAM_STORE"
FEEDBACK_CONFIGURATION_KEY = "GMI_BFF_RESEARCH_STEAM_FEEDBACK"
BFF_CONFIGURATION_KEYS = (
    *INPUT_LIMITS,
    *CONTROLLED_RESEARCH_KEYS,
    METADATA_CONFIGURATION_KEY,
    STEAM_CONFIGURATION_KEY,
    FEEDBACK_CONFIGURATION_KEY,
    ITAD_CONFIGURATION_KEY,
    ITAD_KEY,
    JOINT_CONFIGURATION_KEY,
    TRIAL_CONFIGURATION_KEY,
    OPENCRITIC_CONFIGURATION_KEY,
    "GMI_BFF_OPENCRITIC_API_KEY",
    "GMI_BFF_PUBLIC_SIGNUP_ENABLED",
    *PASSWORD_CONFIGURATION_LIMITS,
    *REVALIDATION_KEYS,
    *ADMINISTRATION_KEYS,
    REVALIDATION_TENANT_KEY,
    "GMI_BFF_RESEARCH_SESSION_POLICY",
    VISUAL_KEY,
)


class BffApplicationConfigurationError(ValueError):
    """Fixed category and allowlisted field only; never the supplied input."""


def _invalid(field: str) -> BffApplicationConfigurationError:
    if field == "GMI_BFF_REPORT_MODEL":
        return BffApplicationConfigurationError(
            f"BFF configuration invalid: {field}; set {field}={LUNA_MODEL} "
            "before enabling new research."
        )
    return BffApplicationConfigurationError(f"BFF configuration invalid: {field}.")


def _text(inputs: Mapping[str, str], field: str) -> str:
    value = inputs.get(field)
    if (
        type(value) is not str
        or not value.strip()
        or len(value) > INPUT_LIMITS[field]
        or len(value.encode("utf-8", "strict")) > INPUT_LIMITS[field]
        or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)
    ):
        raise _invalid(field)
    return value


def _object(value: Any, fields: set[str]) -> dict[str, Any]:
    if type(value) is not dict or value.keys() != fields:
        raise ValueError("Invalid configuration object.")
    return cast(dict[str, Any], value)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate configuration field.")
        result[key] = value
    return result


def _json(value: str) -> Any:
    # Bound lexical depth before the JSON decoder allocates nested containers.
    depth = 0
    quoted = escaped = False
    for char in value:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 4:
                raise ValueError("Configuration nesting limit.")
        elif char in "]}":
            depth -= 1
    result = json.loads(
        value, object_pairs_hook=_unique, parse_constant=_reject_constant
    )
    pending = [result]
    count = 0
    while pending:
        item = pending.pop()
        count += 1
        if count > 128:
            raise ValueError("Configuration item limit.")
        if type(item) is dict:
            pending.extend(item.values())
        elif type(item) is list:
            pending.extend(item)
        elif type(item) is not str:
            raise ValueError("Configuration scalar type.")
        else:
            item.encode("utf-8", "strict")
    return result


def _reject_constant(value: str) -> None:
    del value
    raise ValueError("Configuration scalar type.")


def _records(value: Any, maximum: int = 2) -> list[Any]:
    if type(value) is not list or len(value) > maximum:
        raise ValueError("Configuration record limit.")
    return value


def _key(value: Any) -> bytes:
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_-]{43}", value) is None:
        raise ValueError("Configuration key encoding.")
    raw = base64.b64decode(value + "=", altchars=b"-_", validate=True)
    if len(raw) != 32 or base64.urlsafe_b64encode(raw).rstrip(b"=").decode() != value:
        raise ValueError("Configuration key encoding.")
    return raw


def _time(value: Any) -> datetime:
    if (
        type(value) is not str
        or re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{6})?Z",
            value,
        )
        is None
    ):
        raise ValueError("Configuration timestamp.")
    parsed = datetime.fromisoformat(value)
    if parsed.isoformat().replace("+00:00", "Z") != value:
        raise ValueError("Configuration timestamp.")
    return parsed


def _rotating(value: str) -> tuple[str, bytes, tuple[tuple[str, bytes, datetime], ...]]:
    data = _object(_json(value), {"active", "retiring"})
    active = _object(data["active"], {"key_id", "key"})
    retiring = []
    for item in _records(data["retiring"]):
        record = _object(item, {"key_id", "key", "retired_at"})
        retiring.append(
            (record["key_id"], _key(record["key"]), _time(record["retired_at"]))
        )
    return active["key_id"], _key(active["key"]), tuple(retiring)


def _transaction(value: str) -> OidcTransactionHmacKeyring:
    fields = {"bundle_key_id", "handle_key", "state_key", "nonce_key"}
    data = _object(_json(value), {"active", "retiring"})
    active = _object(data["active"], fields)
    retiring = []
    for item in _records(data["retiring"]):
        record = _object(item, fields | {"retired_at"})
        retiring.append(
            (
                record["bundle_key_id"],
                _key(record["handle_key"]),
                _key(record["state_key"]),
                _key(record["nonce_key"]),
                _time(record["retired_at"]),
            )
        )
    return OidcTransactionHmacKeyring(
        active_bundle_key_id=active["bundle_key_id"],
        active_handle_key_bytes=_key(active["handle_key"]),
        active_state_key_bytes=_key(active["state_key"]),
        active_nonce_key_bytes=_key(active["nonce_key"]),
        retiring_bundles=tuple(retiring),
    )


def _mutation(value: str) -> AuthMutationHmacKeyring:
    fields = {"key_id", "key", "effective_from"}
    data = _object(_json(value), {"current", "historical"})
    current = _object(data["current"], fields)
    historical = []
    for item in _records(data["historical"]):
        record = _object(item, fields | {"effective_until"})
        historical.append(
            (
                record["key_id"],
                _key(record["key"]),
                _time(record["effective_from"]),
                _time(record["effective_until"]),
            )
        )
    return AuthMutationHmacKeyring(
        current_key_id=current["key_id"],
        current_key_bytes=_key(current["key"]),
        current_effective_from=_time(current["effective_from"]),
        historical_epochs=tuple(historical),
    )


@dataclass(frozen=True, slots=True, repr=False)
class BffDatabaseConfiguration:
    authenticated: SecretStr
    pre_auth: SecretStr
    auth: SecretStr

    def __repr__(self) -> str:
        return "BffDatabaseConfiguration()"

    def __post_init__(self) -> None:
        urls = [
            parse_postgresql_url(value)
            for value in (self.authenticated, self.pre_auth, self.auth)
        ]
        for url in urls:
            if (
                not url.host
                or not url.password
                or not url.host.isascii()
                or any(c in url.host for c in ",/\\%")
                or url.username is None
                or url.database is None
                or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", url.username) is None
                or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", url.database) is None
                or url.username
                in {"postgres", "gmi_schema_owner", "gmi_operator_runtime"}
                or set(url.query) - {"sslmode", "connect_timeout"}
                or any(type(item) is not str for item in url.query.values())
                or url.query.get("sslmode")
                not in {"disable", "require", "verify-ca", "verify-full"}
                or url.query.get("connect_timeout") != "5"
            ):
                raise ValueError("Invalid application database binding.")
        if len({(url.host, url.port or 5432, url.database) for url in urls}) != 1:
            raise ValueError("Invalid application database binding.")
        if len({url.username for url in urls}) != 3:
            raise ValueError("Invalid application database binding.")


@dataclass(frozen=True, slots=True, repr=False)
class BffApplicationConfiguration:
    http: BffAuthenticationHttpConfig
    databases: BffDatabaseConfiguration
    session_keys: SessionHmacKeyring
    csrf_keys: CsrfHmacKeyring
    transaction_keys: OidcTransactionHmacKeyring
    pkce_keys: OidcPkceSealingKeyring
    mutation_keys: AuthMutationHmacKeyring
    endpoint_policy: OidcEndpointOriginPolicy
    login_credential: OidcTokenClientCredential
    research: AppSettings
    controlled_research: ControlledResearchConfiguration | None = None
    itad_key: SecretStr | None = None
    password_recovery: PasswordRecoveryConfiguration | None = None
    opencritic_key_source: OpenCriticKeySource | None = None
    joint_key_source: JointKeySource | None = None
    password_revalidation: PasswordRevalidationConfiguration | None = None
    saved_visual: SavedReportVisualConfiguration | None = None
    visual_keys: JointKeySource | None = None
    administration: AdministrationConfiguration | None = None

    def __repr__(self) -> str:
        return "BffApplicationConfiguration()"


def _metadata_research(
    source: Mapping[str, str], mode: str
) -> ControlledResearchConfiguration:
    from uuid import UUID

    from game_market_intel.research_reports.metadata_configuration import (
        METADATA_JSON_BYTES,
    )

    try:
        # Legacy R3 fields can never silently activate or widen a new profile.
        if any(key in source for key in CONTROLLED_RESEARCH_KEYS[1:]):
            raise ValueError
        if source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL:
            raise ValueError
        raw = source.get(METADATA_CONFIGURATION_KEY)
        if (
            type(raw) is not str
            or not 1 <= len(raw.encode("utf-8")) <= METADATA_JSON_BYTES
        ):
            raise ValueError
        data = _json(raw)  # Existing lexical depth=4, nodes=128, unique keys/strings.
        common = {"owner", "start", "end", "policy", "query", "language"}
        families: tuple[str, ...] = ()
        igdb: dict[str, Any] = {}
        wikidata: dict[str, Any] = {}
        if mode == "metadata_selected":
            if type(data) is not dict:
                raise ValueError
            families = tuple(_records(data.get("families"), 3))
            fields = common | {"families"}
            if set(families) & {"igdb", "combined"}:
                fields.add("igdb")
                igdb = _object(data.get("igdb"), {"id", "title"})
                if re.fullmatch(r"[1-9][0-9]{0,15}", igdb["id"]) is None:
                    raise ValueError
            if set(families) & {"wikidata", "combined"}:
                fields.add("wikidata")
                wikidata = _object(data.get("wikidata"), {"qid", "title"})
            _object(data, fields)
        else:
            _object(data, common)
        owner = UUID(data["owner"])
        if str(owner) != data["owner"]:
            raise ValueError
        return ControlledResearchConfiguration(
            mode=cast(Any, mode),
            owner=owner,
            starts_at=_time(data["start"]),
            ends_at=_time(data["end"]),
            policy_version=data["policy"],
            query=data["query"],
            language=data["language"],
            families=families,
            igdb_id=int(igdb["id"]) if igdb else None,
            igdb_title=igdb.get("title"),
            wikidata_qid=wikidata.get("qid"),
            wikidata_title=wikidata.get("title"),
        )
    except Exception:
        raise _invalid(METADATA_CONFIGURATION_KEY) from None


def _steam_research(
    source: Mapping[str, str], mode: str
) -> ControlledResearchConfiguration:
    from uuid import UUID

    key, other = (
        (STEAM_CONFIGURATION_KEY, FEEDBACK_CONFIGURATION_KEY)
        if mode == "steam_store_selected"
        else (FEEDBACK_CONFIGURATION_KEY, STEAM_CONFIGURATION_KEY)
    )
    try:
        if (
            METADATA_CONFIGURATION_KEY in source
            or other in source
            or any(field in source for field in CONTROLLED_RESEARCH_KEYS[1:])
            or source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL
        ):
            raise ValueError
        raw = source.get(key)
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 4096:
            raise ValueError
        data = _object(
            _json(raw),
            {
                "owner",
                "start",
                "end",
                "policy",
                "query",
                "language",
                "families",
                "igdb",
                "steam",
            },
        )
        igdb = _object(data["igdb"], {"id", "title"})
        steam = _object(data["steam"], {"app_id", "title"})
        if (
            re.fullmatch(r"[1-9][0-9]{0,15}", igdb["id"]) is None
            or re.fullmatch(r"[1-9][0-9]{0,9}", steam["app_id"]) is None
        ):
            raise ValueError
        owner = UUID(data["owner"])
        if str(owner) != data["owner"]:
            raise ValueError
        return ControlledResearchConfiguration(
            mode=cast(Any, mode),
            owner=owner,
            starts_at=_time(data["start"]),
            ends_at=_time(data["end"]),
            policy_version=data["policy"],
            query=data["query"],
            language=data["language"],
            families=tuple(_records(data["families"], 2)),
            igdb_id=int(igdb["id"]),
            igdb_title=igdb["title"],
            steam_app_id=int(steam["app_id"]),
            steam_title=steam["title"],
        )
    except Exception:
        raise _invalid(key) from None


def load_controlled_research(
    source: Mapping[str, str],
) -> ControlledResearchConfiguration | None:
    from uuid import UUID

    if not any(
        key in source
        for key in (
            *CONTROLLED_RESEARCH_KEYS,
            METADATA_CONFIGURATION_KEY,
            STEAM_CONFIGURATION_KEY,
            FEEDBACK_CONFIGURATION_KEY,
            ITAD_CONFIGURATION_KEY,
            JOINT_CONFIGURATION_KEY,
            TRIAL_CONFIGURATION_KEY,
            OPENCRITIC_CONFIGURATION_KEY,
        )
    ):
        return None
    mode = source.get("GMI_BFF_RESEARCH_MODE")
    if mode == "closed":
        return ControlledResearchConfiguration()
    if mode == "joint_trial":
        return trial_configuration(source)
    if TRIAL_CONFIGURATION_KEY in source:
        raise _invalid(TRIAL_CONFIGURATION_KEY)
    if mode in {"joint_selected"}:
        return joint_configuration(source)
    if JOINT_CONFIGURATION_KEY in source:
        raise _invalid(JOINT_CONFIGURATION_KEY)
    if mode == "opencritic_selected":
        return opencritic_configuration(source)
    if OPENCRITIC_CONFIGURATION_KEY in source:
        raise _invalid(OPENCRITIC_CONFIGURATION_KEY)
    if mode == "itad_price_selected":
        return itad_configuration(source)
    if ITAD_CONFIGURATION_KEY in source:
        raise _invalid(ITAD_CONFIGURATION_KEY)
    if type(mode) is str and mode in (
        "steam_store_selected",
        "steam_feedback_selected",
    ):
        return _steam_research(source, mode)
    for key in (STEAM_CONFIGURATION_KEY, FEEDBACK_CONFIGURATION_KEY):
        if key in source:
            raise _invalid(key)
    if type(mode) is str and mode in {"metadata_search", "metadata_selected"}:
        return _metadata_research(source, mode)
    if METADATA_CONFIGURATION_KEY in source:
        raise _invalid(METADATA_CONFIGURATION_KEY)
    if type(mode) is not str or mode not in {"search_only", "igdb_only"}:
        raise _invalid("GMI_BFF_RESEARCH_MODE")
    if source.get("GMI_BFF_REPORT_MODEL") != LUNA_MODEL:
        raise _invalid("GMI_BFF_REPORT_MODEL")
    values: dict[str, str] = {}
    for key in CONTROLLED_RESEARCH_KEYS[1:7]:
        value = source.get(key)
        if type(value) is not str or not 1 <= len(value) <= 80:
            raise _invalid(key)
        values[key] = value
    owner = UUID(values["GMI_BFF_RESEARCH_OWNER"])
    if str(owner) != values["GMI_BFF_RESEARCH_OWNER"]:
        raise _invalid("GMI_BFF_RESEARCH_OWNER")
    raw_id = source.get("GMI_BFF_RESEARCH_IGDB_ID")
    igdb_id = None
    if mode == "igdb_only":
        if type(raw_id) is not str or re.fullmatch(r"[1-9][0-9]{0,15}", raw_id) is None:
            raise _invalid("GMI_BFF_RESEARCH_IGDB_ID")
        igdb_id = int(raw_id)
    elif raw_id is not None:
        raise _invalid("GMI_BFF_RESEARCH_IGDB_ID")
    return ControlledResearchConfiguration(
        mode=cast(Any, mode),
        owner=owner,
        starts_at=_time(values["GMI_BFF_RESEARCH_START"]),
        ends_at=_time(values["GMI_BFF_RESEARCH_END"]),
        policy_version=values["GMI_BFF_RESEARCH_POLICY"],
        query=values["GMI_BFF_RESEARCH_QUERY"],
        language=values["GMI_BFF_RESEARCH_LANGUAGE"],
        igdb_id=igdb_id,
    )


def _research(values: Mapping[str, str]) -> AppSettings:
    # Invoke the existing model validator on an explicit instance. BaseSettings
    # __init__ would read ambient environment even with _env_file=None.
    settings = AppSettings.__new__(AppSettings)
    AppSettings.__pydantic_validator__.validate_python(
        {
            "provider": "openai",
            "openai_api_key": SecretStr(values["GMI_BFF_OPENAI_API_KEY"]),
            "openai_model": None,
            "research_report_provider": "openai",
            "research_report_openai_model": values["GMI_BFF_REPORT_MODEL"],
            "igdb_client_id": values.get("GMI_BFF_IGDB_CLIENT_ID"),
            "igdb_client_secret": (
                SecretStr(values["GMI_BFF_IGDB_CLIENT_SECRET"])
                if "GMI_BFF_IGDB_CLIENT_SECRET" in values
                else None
            ),
            "project_storage_root": None,
            "report_history_root": None,
            "database_url": None,
        },
        self_instance=settings,
    )
    return settings


def public_signup_enabled(inputs: Mapping[str, str]) -> bool:
    """A navigation capability only; no provider or research authority."""
    field = "GMI_BFF_PUBLIC_SIGNUP_ENABLED"
    value = inputs.get(field, "false")
    if type(value) is not str or value not in ("true", "false"):
        raise _invalid(field)
    return value == "true"


def load_bff_application_configuration(
    inputs: Mapping[str, str] | None = None,
    *,
    controlled_account_activation: bool = False,
) -> BffApplicationConfiguration | None:
    """Read only this namespace; None means explicitly disabled, never fallback."""
    field = "GMI_BFF_MODE"
    try:
        source = os.environ if inputs is None else inputs
        mode = source.get(field, "disabled")
        if type(mode) is not str or mode not in {"disabled", "auth0"}:
            raise _invalid(field)
        if mode == "disabled":
            return None
        field = "GMI_BFF_PUBLIC_SIGNUP_ENABLED"
        public_signup = public_signup_enabled(source)
        if type(controlled_account_activation) is not bool or (
            field in source and controlled_account_activation == public_signup
        ):
            raise _invalid(field)
        values = {}
        for field in tuple(INPUT_LIMITS)[1:]:
            if source.get("GMI_BFF_RESEARCH_MODE") in {
                "closed",
                "joint_selected",
                "joint_trial",
            } and (field in IGDB_KEYS):
                continue
            values[field] = _text(source, field)
        field = "GMI_BFF_RESEARCH_MODE"
        controlled = load_controlled_research(source)
        field = "GMI_BFF_PASSWORD_RECOVERY_MODE"
        recovery = password_configuration(source, values)
        field = REVALIDATION_KEYS[0]
        revalidation = revalidation_configuration(source, values)
        if revalidation is not None:
            if recovery is None:
                raise ValueError("Password notification configuration is required.")
            if (
                parse_postgresql_url(revalidation.database_url).username
                == parse_postgresql_url(recovery.database_url).username
                or revalidation.management.client_secret.get_secret_value().encode()
                == recovery.notification.key
            ):
                raise ValueError("Independent password credentials are required.")
        field = ADMINISTRATION_KEYS[0]
        administration = administration_configuration(source, values)
        if administration is not None and recovery is None:
            raise ValueError("Administration requires password security.")
        field = "GMI_BFF_EXPECTED_ORIGIN"
        http = BffAuthenticationHttpConfig(
            "auth0",
            values[field],
            OidcInitiationProviderConfiguration(
                values["GMI_BFF_ISSUER"],
                values["GMI_BFF_CLIENT_ID"],
                values["GMI_BFF_CALLBACK_URI"],
                ("openid", "email"),
            ),
            Auth0ProviderProfileConfiguration(
                values["GMI_BFF_CLIENT_ID"],
                values["GMI_BFF_CONNECTION_ID"],
                values["GMI_BFF_CONNECTION_NAME"],
                values["GMI_BFF_C1_CLAIM"],
            ),
            controlled_account_activation=controlled_account_activation,
            public_sign_up_enabled=public_signup,
            password_candidate=recovery is not None,
            administration_enabled=administration is not None,
            research_session_policy=source.get(
                "GMI_BFF_RESEARCH_SESSION_POLICY", "r5-fresh-auth-300-v1"
            ),
        )
        http.require_enabled()
        field = "GMI_BFF_OIDC_ORIGINS"
        origins = _records(_json(values[field]), 4)
        if len(set(origins)) != len(origins):
            raise _invalid(field)
        policy = OidcEndpointOriginPolicy(frozenset(origins))
        policy._validate_uri(values["GMI_BFF_ISSUER"], allow_query=False)
        field = "GMI_BFF_LOGIN_CLIENT_SECRET"
        credential = OidcTokenClientCredential(
            values["GMI_BFF_CLIENT_ID"], values[field]
        )
        field = "GMI_BFF_SESSION_KEYS"
        key_id, key, retiring = _rotating(values[field])
        session = SessionHmacKeyring(
            active_key_id=key_id, active_key_bytes=key, retiring_keys=retiring
        )
        field = "GMI_BFF_CSRF_KEYS"
        key_id, key, retiring = _rotating(values[field])
        csrf = CsrfHmacKeyring(
            active_key_id=key_id, active_key_bytes=key, retiring_keys=retiring
        )
        field = "GMI_BFF_TRANSACTION_KEYS"
        transaction = _transaction(values[field])
        field = "GMI_BFF_PKCE_KEYS"
        key_id, key, retiring = _rotating(values[field])
        pkce = OidcPkceSealingKeyring(
            active_key_id=key_id, active_key_bytes=key, retiring_keys=retiring
        )
        field = "GMI_BFF_AUTH_MUTATION_KEYS"
        mutation = _mutation(values[field])
        field = "GMI_BFF_AUTHENTICATED_DATABASE_URL"
        databases = BffDatabaseConfiguration(
            SecretStr(values[field]),
            SecretStr(values["GMI_BFF_PREAUTH_DATABASE_URL"]),
            SecretStr(values["GMI_BFF_AUTH_DATABASE_URL"]),
        )
        field = "GMI_BFF_REPORT_MODEL"
        research = _research(values)
        field = VISUAL_KEY
        visual = load_visual_configuration(source)
        return BffApplicationConfiguration(
            http,
            databases,
            session,
            csrf,
            transaction,
            pkce,
            mutation,
            policy,
            credential,
            research,
            controlled,
            itad_key(source, controlled),
            recovery,
            password_revalidation=revalidation,
            administration=administration,
            saved_visual=visual,
            visual_keys=JointKeySource(source) if visual is not None else None,
            opencritic_key_source=(
                OpenCriticKeySource(source)
                if controlled is not None and controlled.mode == "opencritic_selected"
                else None
            ),
            joint_key_source=(
                JointKeySource(source)
                if controlled is not None
                and controlled.mode in {"joint_selected", "joint_trial"}
                else None
            ),
        )
    except Exception:
        if (
            field == "GMI_BFF_RESEARCH_MODE"
            and source.get("GMI_BFF_REPORT_MODEL") == HISTORIC_MODEL
            and source.get("GMI_BFF_RESEARCH_MODE") != "closed"
        ):
            raise _invalid("GMI_BFF_REPORT_MODEL") from None
        raise _invalid(field) from None

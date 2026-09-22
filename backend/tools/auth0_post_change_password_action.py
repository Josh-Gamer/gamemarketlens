"""Offline renderer for the independent password-change Action, without secrets."""

import json
from dataclasses import replace
from pathlib import Path

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)


def render_password_change_action(configuration: PasswordChangeConfiguration) -> bytes:
    try:
        if type(configuration) is not PasswordChangeConfiguration:
            raise ValueError
        checked = replace(configuration)
        body = Path(__file__).with_suffix(".cjs").read_text(encoding="utf-8")
        if body.startswith("\ufeff") or "\r" in body:
            raise ValueError
        for placeholder, value in (
            ("ISSUER", checked.issuer),
            ("TARGET_ORIGIN", checked.target_origin),
            ("TENANT", checked.tenant),
            ("CONNECTION_ID", checked.connection_id),
            ("KEY_ID", checked.key_id),
        ):
            old = '"__GMI_' + placeholder + '__"'
            if body.count(old) != 1:
                raise ValueError
            body = body.replace(old, json.dumps(value, ensure_ascii=True))
        # HMAC material is intentionally never rendered into deployment bytes.
        return body.encode("utf-8")
    except Exception:
        raise ValueError("Password-change Action rendering failed.") from None

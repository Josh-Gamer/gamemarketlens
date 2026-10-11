"""Fixed R6 callback furniture: no runtime, private input or asset dependency."""

import base64
import hashlib
from html import escape
from typing import Literal

STYLE = (
    ":root{color-scheme:light;font:16px/1.6 system-ui,sans-serif;"
    "color:#152534;background:#f8f8f3}*{box-sizing:border-box}body{margin:0}"
    "header{background:#101a27;color:#f8f8f3;padding:1.25rem max(1.25rem,5vw);"
    "display:flex;align-items:center;gap:.8rem;font-weight:700}"
    "svg{width:2rem;height:2rem;flex:none;color:#9be3df}"
    "main{max-width:44rem;margin:clamp(2rem,8vw,6rem) auto;padding:0 1.5rem}"
    "h1{font-size:clamp(2rem,6vw,3.25rem);line-height:1.15;letter-spacing:-.03em}"
    "p{max-width:60ch}a{display:inline-block;margin-top:1rem;padding:.7rem 1.1rem;"
    "background:#086a71;color:white;border-radius:.35rem;text-underline-offset:.2em}"
    "a:focus-visible{outline:3px solid #1b8997;outline-offset:4px}"
)
_STYLE_HASH = base64.b64encode(hashlib.sha256(STYLE.encode("utf-8")).digest()).decode(
    "ascii"
)
CSP = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
    "form-action 'none'; style-src 'sha256-" + _STYLE_HASH + "'"
)


def callback_document(
    title: str,
    message: str,
    *,
    language: Literal["en", "zh-CN", "zh-TW"] = "en",
    login_label: str | None = None,
) -> str:
    if language not in ("en", "zh-CN", "zh-TW"):
        raise ValueError("Unsupported callback language.")
    path = "/login" if login_label is not None else "/"
    label = login_label if login_label is not None else "Return to GameMarketLens"
    return (
        f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)} | GameMarketLens</title><style>{STYLE}</style>"
        '</head><body><header><svg viewBox="0 0 48 48" aria-hidden="true" '
        'focusable="false"><path fill="currentColor" '
        'd="M14 3H34L45 14V18H36L31 12H17L12 17V31L17 36H31L36 31'
        'V29H24V21H45V34L34 45H14L3 34V14Z"/>'
        "</svg><span>GameMarketLens</span></header><main>"
        f"<h1>{escape(title)}</h1><p>{escape(message)}</p>"
        f'<p><a href="{path}">{escape(label)}</a></p></main></body></html>'
    )

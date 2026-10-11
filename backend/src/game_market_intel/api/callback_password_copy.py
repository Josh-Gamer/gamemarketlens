"""Closed callback recovery copy; browser language is presentation-only."""

from typing import Literal

type CallbackLanguage = Literal["en", "zh-CN", "zh-TW"]

_COPY: dict[CallbackLanguage, tuple[str, str, str, str, str]] = {
    "en": (
        "Password safety could not be confirmed",
        "The identity service did not provide a password-update record, and the "
        "safety check could not accept that result. Sign-in was not completed. "
        "Return to sign in and try again. If this continues, use Forgot password "
        "to reset your password, then sign in again. If you have already reset "
        "it and still cannot sign in, contact the administrator.",
        "Password safety check temporarily unavailable",
        "Sign-in was not completed because the password safety check could not "
        "finish. Return to sign in and try again later. This does not mean your "
        "password is wrong or that you need to reset it.",
        "Return to sign in",
    ),
    "zh-CN": (
        "暂时无法确认密码安全状态",
        "身份服务未返回密码更新记录，安全校验未能接受这一结果，本次登录未完成。"
        "请返回登录页重试。若持续出现，请通过“忘记密码”重置密码后重新登录；"
        "若已重置仍无法登录，请联系管理员。",
        "密码安全校验暂不可用",
        "密码安全校验未能完成，本次登录未完成。请返回登录页，稍后再试。"
        "这不表示密码错误，也不表示需要重置密码。",
        "返回登录",
    ),
    "zh-TW": (
        "暫時無法確認密碼安全狀態",
        "身分服務未傳回密碼更新紀錄，安全校驗未能接受這一結果，本次登入未完成。"
        "請返回登入頁重試。若持續出現，請透過「忘記密碼」重設密碼後重新登入；"
        "若已重設仍無法登入，請聯絡管理員。",
        "密碼安全校驗暫時無法使用",
        "密碼安全校驗未能完成，本次登入未完成。請返回登入頁，稍後再試。"
        "這不表示密碼錯誤，也不表示需要重設密碼。",
        "返回登入",
    ),
}


def callback_language(header: str | None) -> CallbackLanguage:
    """Accept only a bounded browser preference, never callback query text."""
    if header is None or len(header) > 512:
        return "en"
    choices: list[tuple[float, CallbackLanguage]] = []
    for item in header.split(",")[:16]:
        parts = item.strip().lower().split(";")
        tag = parts[0]
        weight = 1.0
        if len(parts) > 1:
            try:
                if len(parts) != 2 or not parts[1].strip().startswith("q="):
                    continue
                weight = float(parts[1].strip()[2:])
            except ValueError:
                continue
        if not 0 < weight <= 1:
            continue
        language: CallbackLanguage
        if tag in ("zh-tw", "zh-hk", "zh-hant"):
            language = "zh-TW"
        elif tag in ("zh", "zh-cn", "zh-sg", "zh-hans"):
            language = "zh-CN"
        elif tag == "en" or tag.startswith("en-"):
            language = "en"
        else:
            continue
        choices.append((weight, language))
    return max(choices, key=lambda choice: choice[0])[1] if choices else "en"


def password_failure_copy(
    evidence_unavailable: bool, language: CallbackLanguage
) -> tuple[str, str, str]:
    copy = _COPY[language]
    index = 0 if evidence_unavailable else 2
    return copy[index], copy[index + 1], copy[4]

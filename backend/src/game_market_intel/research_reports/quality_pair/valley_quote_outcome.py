"""Expose only the three authorized comments and their attributable decisions."""

from .content import Row
from .editions import LOCALE
from .localized_quote_review import standalone_reading
from .saved_game_credit import credit
from .valley_quote_review_manifest import CLAIMS
from .valley_quote_trial import QuoteMaterial


def _source_fallback(record: Row) -> Row | None:
    language = {"english": "en", "schinese": "zh-CN"}.get(record["language"])
    text = record["statement"]
    if (
        not language
        or not text.strip()
        or (any("\u3400" <= char <= "\u9fff" for char in text) != (language == "zh-CN"))
    ):
        return None
    return {
        "text": text,
        "language": language,
        "source_url": record["url"],
        "source_locator": record["locator"],
    }


def public_result(
    ordinal: int, material: QuoteMaterial, result: Row, progress: Row
) -> Row:
    visible: Row = {
        k: v
        for k, v in result.items()
        if k
        in {
            "state",
            "ordinal",
            "operation",
            "verdict",
            "next_ordinal",
            "request_sha256",
            "provider_status",
            "response_sha256",
            "parsed_sha256",
            "actual_nano_usd",
        }
    }
    if result["state"] != "settled":
        return visible
    decisions: list[Row] = []
    passages: list[Row] = []
    visible.update(decisions=decisions, passages=passages)
    if result.get("verdict") != "usable":
        return visible
    proof: Row = result["review"] if "review" in result else progress["review_progress"]
    editions: Row = result["editions"] if "editions" in result else progress
    first = proof["first_review"]
    recheck = proof["independent_review"]
    for key, ref in CLAIMS:
        if key not in material.units:
            continue
        unit = material.units[key]
        vote = first["decisions"].get(key, {})
        for lang in LOCALE:
            if material.readings[key][lang] is None:
                continue
            context = dict(
                claim_id=key,
                fact_id=ref,
                language=lang,
                section=unit["section"],
                source_fallback=None,
            )
            original = material.readings[key][lang]
            changed = proof["rewrites"].get(key, {}).get(lang, original)
            amended = changed != original
            reading = original
            label = material.credits[lang][key]
            requested = lang in vote.get("returned_languages", ())
            stage_vote: Row = {}
            reason = ""
            status = ""
            if ordinal == 100:
                stage_vote = vote
                reason = first["errors"].get(key, "")
                if requested:
                    status = "returned"
            elif ordinal == 101 and requested:
                reason = proof.get("revision_errors", {}).get(key, {}).get(lang, "")
                status = "excluded" if reason or not amended else "proposed"
                if not reason:
                    reason = vote["explanation"]
            elif ordinal == 102 and requested and amended:
                location = f"{key}/{lang}"
                stage_vote = recheck["decisions"].get(location, {})
                reason = recheck["errors"].get(location, "")
            elif ordinal == 103 + tuple(LOCALE).index(lang):
                final = proof["final"].get(lang, {})
                stage_vote = final.get("decisions", {}).get(key, {})
                reason = final.get("invalid", {}).get(key, "")
            if not status and (stage_vote or reason):
                status = (
                    "accepted" if stage_vote.get("action") == "accept" else "excluded"
                )
            if status:
                if ordinal != 100 and amended:
                    checked = recheck.get("decisions", {}).get(f"{key}/{lang}", {})
                    shorten = ordinal >= 102 and (
                        checked.get("wording_verdict") == "accept_standalone"
                        or stage_vote.get("wording_verdict") == "accept_standalone"
                    )
                    reading = (
                        standalone_reading(changed, previous=original)
                        if shorten
                        else changed
                    )
                    if reading is None:
                        raise ValueError("Verified standalone wording is missing.")
                    label = credit(
                        unit,
                        material.evidence,
                        lang,
                        {"reading": reading},
                        use_source_statement=True,
                        paraphrased=True,
                    )
                decisions.append(
                    {
                        **context,
                        "status": status,
                        "reason": reason or stage_vote["explanation"],
                        "reading": reading,
                        "source_credit": label,
                    }
                )
            if "editions" in result:
                final = proof["final"][lang]
                location = final["locations"][key]
                published = editions["candidate"][lang].get(key)
                if published is None:
                    passages.append(
                        {
                            **context,
                            "status": "excluded",
                            "reason": location["reason"],
                            "reading": None,
                            "source_credit": None,
                            "source_fallback": _source_fallback(material.evidence[ref])
                            if requested and vote.get("action") == "accept"
                            else None,
                        }
                    )
                else:
                    retained_original = key in final["first_review_retained"]
                    decision = vote if retained_original else final["decisions"][key]
                    passages.append(
                        {
                            **context,
                            "status": "retained_original"
                            if retained_original
                            else "retained_revision",
                            "reason": decision["explanation"],
                            "source_fallback": _source_fallback(material.evidence[ref]),
                            "source_credit": published["reader_visible_source_credit"],
                            "reading": published["draft"],
                        }
                    )
    return visible

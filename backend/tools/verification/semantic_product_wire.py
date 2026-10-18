"""Synthetic semantic responses for the real protected product pipeline."""

from __future__ import annotations


def wording(en, cn, tw):
    return dict(en=en, zh_cn=cn, zh_tw=tw)


def semantic_content(name, payload, fault):
    if name == "DraftReview":
        decisions = [
            dict(
                finding_id=row["finding_id"],
                status="limited",
                reason=wording(
                    "The retained source supports a bounded snapshot.",
                    "保留来源仅支持有边界的观察。",
                    "保留來源僅支持有邊界的觀察。",
                ),
                checked_evidence_ids=[*row["supports"], *row["counterevidence"]],
            )
            for row in payload["draft"]["findings"]
        ]
        if fault == "semantic-review":
            decisions[0]["reason"] = wording("", "", "")
        return dict(
            decisions=decisions,
            limitations=wording(
                "No inference beyond the retained observations.",
                "不作超出保留观察的推断。",
                "不作超出保留觀察的推斷。",
            ),
        )
    assert name == "DraftSynthesis"
    facts = payload["numeric_catalog"]["facts"]
    selected = [row for row in facts if row["meaning"] == "price"][:2]
    if len(selected) != 2:
        selected = facts[:2]
    assert len(selected) == 2
    findings = []
    for index, fact in enumerate(selected):
        marker = fact["marker"]
        findings.append(
            dict(
                finding_id=f"snapshot-{index}",
                section="pricing_and_promotions",
                kind="analysis_judgement",
                text=wording(
                    f"Retained snapshot: {marker}.",
                    f"保留的观察：{marker}。",
                    f"保留的觀察：{marker}。",
                ),
                rationale=wording(
                    "A source observation, not measured market demand.",
                    "来源观察不能证明市场需求。",
                    "來源觀察不能證明市場需求。",
                ),
                subject_ids=[fact["subject_id"]],
                supports=[fact["evidence_id"]],
                counterevidence=[],
                confidence="limited",
                limitations=wording(
                    "This does not establish continuous availability.",
                    "这不能证明持续可购。",
                    "這不能證明持續可購。",
                ),
                condition=None,
                validation_metric=None,
                stop_condition=None,
                priority=None,
            )
        )
    if fault == "semantic-finding":
        findings[0]["text"] = wording("Unbound 999", "无依据 999", "無依據 999")
    return dict(
        findings=findings,
        executive_finding_ids=[row["finding_id"] for row in findings],
    )

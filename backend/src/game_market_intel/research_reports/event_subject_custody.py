"""Derive event names from sealed source custody, without fetching or admission."""

from __future__ import annotations

import hashlib
from dataclasses import replace

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.event_evidence import event_subject
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.event_subjects import (
    EventSubject,
    require_event_subjects,
)
from game_market_intel.research_reports.joint_report import JointReportExport


def with_event_subjects(
    prepared: PreparedEventInput, captured: AutomaticNewsInput
) -> PreparedEventInput:
    """Name only the already permitted records; SQL repeats the custody proof."""
    prepared.require_source_custody(prepared.prepared_at)
    saved = prepared.journal.binding.original
    if (
        captured.execution.sha256 != prepared.scope.parent_execution_sha256
        or captured.attempt.original != saved
        or hashlib.sha256(captured.original_bytes).hexdigest() != saved.content_sha256
        or captured.execution.owner_user_id != prepared.scope.owner_user_id
        or captured.execution.attempt_id != prepared.scope.attempt_id
    ):
        raise ValueError("Event names differ from their owned original.")
    original = JointReportExport.model_validate_json(captured.original_bytes)
    names = {
        "subject-0": EventSubject(
            subject_id="subject-0",
            name=original.descriptor.scope.research_object.title,
            identity_sha256=saved.content_sha256,
        )
    }
    plan = prepared.journal.binding.plan
    sources = {row.request.subject_id: row for row in plan.sources} if plan else {}
    identities = captured.bundle.news_identities if captured.bundle else None
    wanted = tuple(
        sorted({event_subject(row) for row in prepared.records if row.use.model_text})
    )
    for identity in identities or ():
        subject_id = f"igdb-{identity.content.igdb_id}"
        if subject_id not in wanted:
            continue
        source = sources.get(subject_id)
        identity.profile.require_retained(prepared.prepared_at)
        if (
            subject_id in names
            or source is None
            or source.identity_sha256 != identity.sha256
            or not identity.profile.use.model_text
        ):
            raise ValueError("Event name lacks its exact permitted identity.")
        names[subject_id] = EventSubject(
            subject_id=subject_id,
            name=identity.profile.content.profile.canonical_title,
            identity_sha256=identity.sha256,
        )
    if any(subject_id not in names for subject_id in wanted):
        raise ValueError("Event subject name is missing from retained identity.")
    subjects = tuple(names[subject_id] for subject_id in wanted)
    if subjects:
        require_event_subjects(subjects, wanted)
    # Empty input is an evidence absence, never permission for a legacy model call.
    return replace(prepared, subjects=subjects)

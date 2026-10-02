import { expect, it } from "vitest";
import { isJointSteamAccessRequired } from "./jointSteamAccess";
import { selectedJoint } from "./jointSelection";

const selection = { canonical_source: "Wikidata", canonical_source_id: "Q42",
  selected_title: "Synthetic Orchard", research_object_revision: 3 } as const;
const selected = selectedJoint(selection);
const reply = { operation: "research_report_joint_game_evidence_run", status: "steam_access_required",
  selection, steam_app_id: 123456, reason: "age_gate", provider_call_count: 0, report_generated: false };

it("accepts only a zero-model non-report choice for the exact admitted identity and Steam binding", () => {
  expect(isJointSteamAccessRequired(reply, selected, 123456)).toBe(true);
  expect(isJointSteamAccessRequired(reply, selected, undefined)).toBe(false);
  expect(isJointSteamAccessRequired(reply, selected, 654321)).toBe(false);
});

it.each([
  { ...reply, selection: { ...selection, canonical_source_id: "Q43" } },
  { ...reply, selection: { ...selection, canonical_source: "Steam", canonical_source_id: "42" } },
  { ...reply, selection: { ...selection, selected_title: "Another game" } },
  { ...reply, selection: { ...selection, research_object_revision: 4 } },
  { ...reply, selection: { ...selection, ignored: true } },
  { ...reply, report_generated: true },
  { ...reply, provider_call_count: 1 },
  { ...reply, reason: "timeout" },
  { ...reply, status: "saved" },
  { ...reply, steam_app_id: "123456" },
  { ...reply, history_capture: { status: "saved" } },
])("rejects mismatched identity, authority, result state or extra fields %#", value => {
  expect(isJointSteamAccessRequired(value, selected, 123456)).toBe(false);
});

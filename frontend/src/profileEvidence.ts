import { keys } from "./bffWire";
import { IDENTITY_MAX_LIST_ITEMS, isReleaseAssessment, type ReleaseAssessment } from "./gameIdentity";

export type ProfileEvidence = {
  action: "review_profile"; igdb_id: number; title: string; requests: 4;
  game_type: string | null; game_status: string | null; windows_dates: number[];
  has_past_windows_full_release_row: boolean; has_parent_or_version: boolean; truncated: boolean;
  release_assessment?: ReleaseAssessment;
};

export function plain(value: unknown): value is string {
  return typeof value === "string" && value.trim() === value && value.length > 0 &&
    Array.from(value).length <= 180 && !/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/u.test(value);
}

export function isProfileEvidence(v: unknown, id: number, title: string): v is ProfileEvidence {
  const fields = ["action", "igdb_id", "title", "game_type", "game_status", "windows_dates",
    "has_past_windows_full_release_row", "has_parent_or_version", "truncated", "requests"];
  if (!keys(v, fields) && !keys(v, [...fields, "release_assessment"])) return false;
  if (v.action !== "review_profile" || v.igdb_id !== id || v.title !== title || v.requests !== 4 ||
      !(v.game_type === null || plain(v.game_type)) || !(v.game_status === null || plain(v.game_status)) ||
      typeof v.truncated !== "boolean" || typeof v.has_parent_or_version !== "boolean" ||
      typeof v.has_past_windows_full_release_row !== "boolean" || !Array.isArray(v.windows_dates) ||
      !v.windows_dates.every(d => Number.isSafeInteger(d) && d > 0 && d <= 253402300799)) return false;
  if (!("release_assessment" in v)) return v.windows_dates.length <= IDENTITY_MAX_LIST_ITEMS &&
    (!v.has_past_windows_full_release_row || v.windows_dates.length > 0);
  const a = v.release_assessment;
  return isReleaseAssessment(a) && v.truncated === (a.coverage === "limited") &&
    v.has_past_windows_full_release_row === (a.windows_full > 0) &&
    v.windows_dates.length <= a.retained && a.windows_full <= v.windows_dates.length + (a.checked - a.retained) &&
    (a.verdict !== "supported" || (!v.has_parent_or_version && v.game_type === a.kind && v.game_status === a.overall));
}

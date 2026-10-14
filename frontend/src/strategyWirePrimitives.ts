import { keys, type Guard } from "./bffWire";
import type { Wording } from "./strategyWire";

export const text = (v: unknown, max = 1600): v is string => typeof v === "string" && v.length > 0 && v.length <= max;
export const key = (v: unknown): v is string => typeof v === "string" && /^[a-z][a-z0-9_-]{0,79}$/.test(v);
export const hash = (v: unknown): v is string => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
export const integer = (v: unknown, min: number, max: number): v is number => Number.isSafeInteger(v) && Number(v) >= min && Number(v) <= max;
export const one = (v: unknown, values: readonly unknown[]) => values.includes(v);
export const list = <T>(v: unknown, guard: Guard<T>, min: number, max: number): v is T[] =>
  Array.isArray(v) && v.length >= min && v.length <= max && v.every(guard);
export const ids = (v: unknown, min = 0, max = 192): v is string[] => list(v, key, min, max) && new Set(v).size === v.length;
export const decimal = (v: unknown, integerDigits = 13): v is string => {
  if (typeof v !== "string") return false;
  const parts = /^-?(\d{1,24})(?:\.(\d{1,20}))?(?:E([+-]?\d{1,2}))?$/.exec(v);
  if (!parts) return false;
  const exponent = Number(parts[3] ?? 0);
  // Accept Pydantic's scientific Decimal notation within the same bounded scale.
  return parts[1].length <= integerDigits && exponent >= -20 && exponent <= 23 &&
    parts[1].length + exponent <= integerDigits &&
    (parts[2]?.length ?? 0) - exponent <= 20;
};
export const wording = (v: unknown): v is Wording => keys(v, ["en", "zh_cn", "zh_tw"]) &&
  text(v.en) && text(v.zh_cn) && text(v.zh_tw) &&
  [v.zh_cn, v.zh_tw].every(s => JSON.stringify(s.match(/[0-9]+(?:[.,][0-9]+)*/g)) ===
    JSON.stringify((v.en as string).match(/[0-9]+(?:[.,][0-9]+)*/g)));

/** Small closed schemas for administration projections; unsafe integers are refused. */
import { keys, type Guard } from "./bffWire";
import { integer } from "./administrationIncidentWire";

export type Decoded<G> = G extends Guard<infer T> ? T : never;
export const bool: Guard<boolean> = (value): value is boolean => typeof value === "boolean";
export const count: Guard<number> = (value): value is number => integer(value);
export const bounded = (minimum: number, maximum: number): Guard<number> =>
  (value): value is number => integer(value, minimum, maximum);
export function oneOf<const T extends readonly (string | boolean)[]>(...values: T): Guard<T[number]> {
  return (value): value is T[number] => values.some(candidate => candidate === value);
}
export function nullable<T>(guard: Guard<T>): Guard<T | null> {
  return (value): value is T | null => value === null || guard(value);
}
export function arrayOf<T>(guard: Guard<T>, maximum: number, minimum = 0): Guard<T[]> {
  return (value): value is T[] => Array.isArray(value) && value.length >= minimum &&
    value.length <= maximum && value.every(guard);
}
export function objectOf<S extends Record<string, Guard<unknown>>>(schema: S) {
  type Result = { [K in keyof S]: Decoded<S[K]> };
  return (value: unknown): value is Result => keys(value, Object.keys(schema)) &&
    Object.entries(schema).every(([key, guard]) => guard(value[key]));
}
export function checked<T>(guard: Guard<T>, check: (value: T) => boolean): Guard<T> {
  return (value): value is T => guard(value) && check(value);
}

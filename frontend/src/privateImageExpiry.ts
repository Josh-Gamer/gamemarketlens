import { TransportValidationError } from "./transportDiagnostics";

/** Convert the server's bounded lease into a conservative monotonic deadline. */
export function privateImageExpiry(headers: Headers, started: number): { expiresAt: string; expiresMonotonic: number } {
  const expiresAt = headers.get("X-GML-Image-Expires");
  const serverDate = headers.get("Date");
  const expires = expiresAt === null ? NaN : Date.parse(expiresAt);
  const issued = serverDate === null ? NaN : Date.parse(serverDate);
  const lifetime = expires - issued;
  // HTTP Date has whole-second precision. Discount its rounding uncertainty and
  // the entire request duration, including transfer and session revalidation.
  // Local wall-clock skew or adjustment must not extend or reject a valid lease.
  const expiresMonotonic = started + lifetime - 1000;
  if (!expiresAt || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(expiresAt) ||
      !Number.isFinite(expires) || !Number.isFinite(issued) ||
      new Date(expires).toISOString().replace(".000Z", "Z") !== expiresAt ||
      new Date(issued).toUTCString() !== serverDate || lifetime <= 0 || lifetime > 3_600_000 ||
      expiresMonotonic <= performance.now()) throw new TransportValidationError("image_expiry");
  return { expiresAt, expiresMonotonic };
}

import { instant } from "./bffWire";
import type { AdministrationAccess } from "./administrationWire";

export interface AdministrationClock { monotonic: number; wall: number }
export interface AdministrationDeadline {
  started: AdministrationClock;
  duration: number;
  elapsed: number;
}
export const administrationClock = (): AdministrationClock => ({
  monotonic: performance.now(), wall: Date.now()
});

/** The whole request latency is deducted, conservatively. Client clock offset is irrelevant. */
export function administrationDeadline(access: AdministrationAccess, started: AdministrationClock): AdministrationDeadline | null {
  if (!access.reauthenticated || !access.observed_at || !access.sensitive_expires_at) return null;
  const observed = instant(access.observed_at), expires = instant(access.sensitive_expires_at);
  if (observed === null || expires === null || expires <= observed || expires - observed > 300_000_000n) return null;
  return { started, duration: Math.floor(Number(expires - observed) / 1000), elapsed: 0 };
}

/** Neither a delayed browser timer nor a backwards wall-clock change renews confirmation. */
export function administrationRemaining(deadline: AdministrationDeadline | null, now = administrationClock()): number {
  if (!deadline) return 0;
  deadline.elapsed = Math.max(deadline.elapsed, now.monotonic - deadline.started.monotonic, now.wall - deadline.started.wall);
  return Math.max(0, deadline.duration - deadline.elapsed);
}

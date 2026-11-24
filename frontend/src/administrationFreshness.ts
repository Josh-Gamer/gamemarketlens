import { confirmationDurationMicroseconds, type AdministrationAccess } from "./administrationWire";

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
  if (!access.reauthenticated) return null;
  const duration = confirmationDurationMicroseconds(access.observed_at, access.sensitive_expires_at, access.confirmation_covers_reads === true);
  if (duration === null) return null;
  return { started, duration: Math.floor(Number(duration) / 1000), elapsed: 0 };
}

/** Neither a delayed browser timer nor a backwards wall-clock change renews confirmation. */
export function administrationRemaining(deadline: AdministrationDeadline | null, now = administrationClock()): number {
  if (!deadline) return 0;
  deadline.elapsed = Math.max(deadline.elapsed, now.monotonic - deadline.started.monotonic, now.wall - deadline.started.wall);
  return Math.max(0, deadline.duration - deadline.elapsed);
}

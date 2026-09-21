import type { BffTransport } from "./bffTransport";
import { AUTH_ERRORS, envelopeGuard, isAuthenticationCapabilities } from "./bffWire";

export type PublicSignupCapability = "enabled" | "disabled" | "unavailable";
// Public configuration is independent of identity, epochs and private leases.
// Cache one bounded read per transport, including failure: no polling or retry.
const reads = new WeakMap<BffTransport, Promise<PublicSignupCapability>>();
export function readPublicSignupCapability(transport: BffTransport): Promise<PublicSignupCapability> {
  const existing = reads.get(transport);
  if (existing) return existing;
  const read = transport.request("capabilities", envelopeGuard(isAuthenticationCapabilities, AUTH_ERRORS),
    { current: () => true }).then((reply): PublicSignupCapability =>
    reply.ok ? reply.data.public_sign_up_enabled ? "enabled" : "disabled" : "unavailable",
    (): PublicSignupCapability => "unavailable");
  reads.set(transport, read);
  return read;
}

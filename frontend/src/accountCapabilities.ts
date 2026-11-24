import type { BffTransport } from "./bffTransport";
import { AUTH_ERRORS, envelopeGuard, isAuthenticationCapabilities } from "./bffWire";

export type PublicSignupCapability = "enabled" | "disabled" | "unavailable";
// Public configuration is independent of identity, epochs and private leases.
// Cache one bounded read per transport, including failure: no polling or retry.
export interface SignInCapabilities { publicSignup: PublicSignupCapability; deviceLogin: boolean }
const reads = new WeakMap<BffTransport, Promise<SignInCapabilities>>();
const observed = new WeakMap<BffTransport, SignInCapabilities>();
export const currentSignInCapabilities = (transport: BffTransport) => observed.get(transport);
export function readSignInCapabilities(transport: BffTransport): Promise<SignInCapabilities> {
  const existing = reads.get(transport);
  if (existing) return existing;
  const unavailable: SignInCapabilities = { publicSignup: "unavailable", deviceLogin: false };
  const read = transport.request("capabilities", envelopeGuard(isAuthenticationCapabilities, AUTH_ERRORS),
    { current: () => true }).then((reply): SignInCapabilities => reply.ok ? {
      publicSignup: reply.data.public_sign_up_enabled ? "enabled" : "disabled",
      deviceLogin: reply.data.device_login_enabled === true
    } : unavailable, () => unavailable).then(value => {
      observed.set(transport, value);
      return value;
    });
  reads.set(transport, read);
  return read;
}
export async function readPublicSignupCapability(transport: BffTransport): Promise<PublicSignupCapability> {
  return (await readSignInCapabilities(transport)).publicSignup;
}

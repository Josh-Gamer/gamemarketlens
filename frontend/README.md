# React workspace

The ordinary application keeps the same **Research a game** and **Recent
reports** destinations. The G18F candidate adds an explicit protected profile
around that shared application. Bounded native acceptance passed, including
user-operated extension Send, exact protected disk downloads and real Chrome
200% interaction. See the [G18F record](../docs/phase_6g_g18f_react_protected_reports.md)
for evidence boundaries and the handoff for delivery; production activation and
independent closure/readiness remain separate.

## Public startup profile

Missing `VITE_GMI_APP_PROFILE`, or the exact value `local`, retains the local
filesystem API. The exact value `protected` selects the existing report BFF.
Empty and unknown values fail before application API requests. URL parameters,
browser storage, navigation and request failures cannot switch the profile.

Protected mode requires a valid HTTPS page origin and same-origin relative
`/api/v1` requests. A nonempty `VITE_GMI_API_BASE` is rejected. Cookies use
browser credentials; session and CSRF state remain in memory. No OIDC tokens,
credentials, owner IDs or provider configuration belong in frontend settings.

Explicit profile builds and tests disable Vite environment-file loading.
For a task-owned protected build in PowerShell:

```powershell
try {
  $env:VITE_GMI_APP_PROFILE = 'protected'
  $env:VITE_GMI_API_BASE = ''
  npm run build
} finally {
  Remove-Item Env:VITE_GMI_APP_PROFILE -ErrorAction SilentlyContinue
  Remove-Item Env:VITE_GMI_API_BASE -ErrorAction SilentlyContinue
}
```

Use `local` for the explicit local build. Vite's existing HTTP development
proxy belongs only to local mode. Protected assets must be served on the same
trusted HTTPS origin as the BFF; starting the Vite HTTP server does not establish
that contract. The task fixture uses `https://g18f.localhost:8443`; it is not a
production launcher, accepted hosted origin, or default-entry cutover.

## Account and report behavior

The session boundary distinguishes checking, anonymous, authenticated and
unavailable states. Registration and sign-in start with an empty POST and use
the server-returned navigation URL. The original BFF callback completes the
authentication flow. Private work is discarded on session invalidation,
rotation, relevant page lifecycle events and a minimal peer-tab invalidation
signal. Uncertain account mutations require an explicit new check.

Current generation and history capture are separate. Saved, unavailable,
uncertain, committed-response-unavailable and conflict capture outcomes remain
distinct; none automatically repeats generation. A saved download reads the
actual owner-bound artifact and checks byte count and SHA256 before handing
those bytes to the browser. Browser completion and native disk verification
remain separate acceptance obligations.

History uses the actual public BFF summary, detail and lineage. Metadata-v1
reports remain readable without gaining invented regeneration metadata.
Metadata-v2 regeneration obtains a fresh server intent for the immutable
parent's exact scope and uses the existing direct or Steam browser workflow.
The normal Steam action remains player feedback; no duplicate initial
store-only action is added.

## Verification and support boundary

Use existing worktree-local dependencies prepared by Codex Environment Setup.
Do not install or upgrade dependencies as a verification side effect.

```powershell
npm run typecheck
npm run test -- --run
```

Windows execution, fresh process inventory, default Vitest workers/isolation/
timeouts/retries, and external wait budgets follow [AGENTS.md](../AGENTS.md).
Local and protected builds are both required. Unit tests and DOM-created
captures do not establish native extension Send, browser Cookie behavior,
actual 200% zoom, or downloaded disk bytes. The unpacked loopback extension,
a hosted extension and a browser-store package have separate support gates.
Actual Auth0/Resend, managed PostgreSQL, account lifecycle, migration, selected
sources, recovery, user research and release acceptance remain separately gated.

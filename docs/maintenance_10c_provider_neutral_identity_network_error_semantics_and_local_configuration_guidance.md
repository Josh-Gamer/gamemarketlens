# Maintenance.10C — Provider-Neutral Identity Network/Error Semantics and Local Configuration Guidance

## Classification and diagnostic basis

This is backend runtime maintenance plus documentation and offline regression
coverage. It adds no user story, route, operation, capability, schema, source,
request, persistence, or provider. It starts from pushed `main`
`dcf1a485a005a69c5bc6d21a9ec77096262d7702` and is delivered as the second
material commit after Phase 6G-G10B.1.4.

The sanitized network diagnostic was a token-stage connection/TLS failure before a
trusted HTTP response. The former aggregate projection classified that condition as
authentication, even though no credential rejection was observed, and discarded
the service's restart guidance. No host, URL, proxy, exception text, credential,
token, response body, log, or private path is retained here. No live provider was
rerun, and the observation is not provider acceptance evidence.

## Token-stage taxonomy and latch

Maintenance.10C keeps the existing public categories and changes no model shape:

| Observed boundary | Category | Latch |
| --- | --- | --- |
| Token-stage timeout before a trusted issuance result | `identity_timeout` | Set |
| Transport/upstream failure with no trusted token response | `identity_upstream` | Set |
| Invalid bounded token-stage response, including malformed HTTP 200 payload | `identity_response_invalid` | Set |
| Trusted token/validate HTTP 400, 401, or 403 | `identity_authentication` | Not set by the rejection |
| Validated client mismatch, non-app token, or invalid expiry | `identity_authentication` | Existing cleanup path preserved |

Unexpected token-stage exceptions fail closed as `identity_upstream`, never as a
credential rejection, and expose no exception detail. Timeout, upstream, invalid,
and unexpected uncertain outcomes make no retry and instruct the user to restart
the backend process before another lookup. The message also states that restart
does not prove an uncertain upstream token was revoked or expired.

The existing service-instance latch remains process-memory-only. After uncertain
token issuance or cleanup, a subsequent lookup makes zero transport calls and
returns `identity_cleanup_uncertain` with the same restart caveat. A fresh service
instance represents a backend restart and may attempt a new lookup. Validate,
games, and revoke ordering, cleanup-before-publication, one-active guards, timeouts,
response caps, no-redirect/no-cookie policy, `trust_env=False`, and retry count zero
are unchanged.

## Aggregate and warning semantics

The aggregate accepts only allowlisted, fixed messages owned by a typed
`IdentityServiceError`; arbitrary injected text falls back to a bounded category
message. Thus token-stage no-response, authentication rejection, and cleanup/latch
guidance can reach the UI without permitting raw exception, URL, path, proxy, or
transport text. Provider labels come from one canonical helper:

```text
wikidata → Wikidata
igdb     → IGDB
```

This helper owns completed, empty, failed, canceled, and unavailable messages.
`Igdb` is not a lawful user-visible spelling.

`identity_no_matches` now requires both zero aggregate matches and at least one
provider with a truthful `completed` or `empty` terminal result. All-failed,
all-canceled, all-unavailable, and failure/unavailable combinations publish only
their deterministic failure/unavailable counts and provider statuses. A truthful
empty result may coexist with no-match and failure counts; a usable partial result
remains selectable and keeps the existing partial warning. Warning order remains
no-match, partial, failure count, then unavailable count.

## Explicit local configuration

The FastAPI module application deliberately remains:

```python
load_settings(env_file=None)
```

It reads the backend process environment and does not discover or load
`backend/.env`. From `backend/`, using the optional untracked file is explicit:

```powershell
python -m uvicorn `
  game_market_intel.api.app:app `
  --reload `
  --env-file .env
```

Without `--env-file .env`, the ordinary Uvicorn command reads only the process
environment. `.env` remains Git-ignored and credentials must not be committed or
displayed. `GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` must belong to the same
Twitch application. OpenAI, Project Records, and Report History remain independent
configuration. Uvicorn defaults to port 8000; when it is occupied, use an available
loopback port and point frontend-process `VITE_GMI_BACKEND_ORIGIN` at that origin.
No machine-specific port, process, proxy, or path is repository authority.

## Verification, preservation, and delivery

Synthetic offline tests cover token timeout/upstream/invalid/auth boundaries,
latching and fresh-instance recovery, later-stage cleanup, fixed safe aggregate
messages, canonical provider labels, the complete warning matrix, unchanged API
shape, and the explicit startup documentation contract. Combined verification also
covers 26 operations and 26 capabilities, history and Project Records, frontend and
WebExtension preservation, fake-provider browser states, responsive widths, and
exact real-Chrome 200% presentation. Live Twitch, IGDB, Wikidata, Steam, and OpenAI
gates and native Save As remain omitted, not passed.

The screenshot truth audit found that the current provider-neutral route image
contained the corrected success-path label as the stale spelling `Igdb`. After
explicit user authorization, only
`docs/assets/current/react-provider-neutral-research-route.png` was recaptured
from the synthetic `Strong Match` loopback state. The 1765 × 1500 PNG now shows
the canonical `IGDB` label, contains only `IHDR`, `IDAT`, and `IEND` chunks, and
has SHA-256
`b0ad046b84029f6dbda28aed11d0fceb54e2df897a289ace4af0c36559bd1d3b`.
The other two reviewed current screenshots remain byte-identical; no error-state,
startup-command, live-provider, or user-data screenshot was added.

The material commit title is
`fix: clarify identity network failures and local startup`. Delivery is direct
fast-forward after G10B.1.4, with no pull request, remote feature branch, repository
metadata change, tag, or Release. The fixed annotated tag
`v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled commit
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`; the published latest asset-free
`v0.9 — Provider-Neutral Game Research` Release and its historical body are
unchanged.

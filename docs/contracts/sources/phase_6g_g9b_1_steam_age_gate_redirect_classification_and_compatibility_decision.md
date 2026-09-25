# Phase 6G-G9B.1 — Steam Age-Gate Redirect Classification and Compatibility Decision

## 1. Status, classification, and authority

Phase 6G-G9B.1 is complete as a `docs-only / planning-only / product-and-
architecture compatibility decision / human-in-the-loop source-continuation
contract` slice. It makes zero production runtime, API operation, frontend
runtime, public schema, provider, dependency, fixture, test, or configuration
change. It performs no live Steam product-page request.

## Later G9B.1.1 amendment relationship

This document remains the 2026-08-07 decision-time historical authority. The
later [G9B.1.1 browser-assisted handoff amendment](phase_6g_g9b_1_1_browser_assisted_steam_page_handoff_authority_amendment.md)
is the canonical current planning authority for the future handoff architecture.
It does not overturn G9B.1's evidence classes, `007 First Light` observation
limits, Valve/provider risk, challenge distinctions, or non-capability findings.

G9B.1.1 preserves all requirements that the user complete every provider
challenge and that the product perform no automatic age-form submission, use no
fabricated or application-owned date of birth, solve no CAPTCHA through OCR,
image classification, or a challenge service, and import or replay no Cookie,
session, header, CSRF token, or browser profile. It also preserves no Steam
login, password, QR, Steam Guard, OTP, payment, banking, proxy, regional bypass,
automated browser, WebView, Playwright, Selenium, challenge observation,
challenge automation, or provider-permission conclusion.

G9B.1.1 supersedes only the decision-time recommendation that manual HTML-only
upload be the sole preferred G9B.2 method, the deferral of browser-extension DOM
capture beyond G9B.2, the old G9B.2 phase name and manual-file-only route
contract, and manual upload as a mandatory or primary UX. Manual HTML is now an
optional, separately approval-gated fallback. G9B.2 remains separately approval-
gated, unapproved, and unimplemented.

At decision time, this document was the canonical subject authority for Steam
age-gate redirect classification and the then-selected next compatibility
method. It extends, but does
not reinterpret, the shipped [G9B two-source report contract](phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md).
The [G9A source-method decision](phase_6g_g9a_first_official_product_source_method_selection.md)
and [G6 multi-source planning authority](../product/phase_6g_g6_multi_source_report_coverage_and_north_star_information_architecture_planning.md)
retain their historical and planning roles.

The selected outcome is:

> **Outcome 1 — User-assisted challenge completion with local HTML handoff is
> eligible; automated challenge bypass is not approved.**

G9B.1 makes only the separately bounded G9B.2 runtime slice described below
eligible for explicit approval. G9B.2 is not implemented or approved by this
decision.

## 2. Evidence classification

The decision keeps six evidence and authority classes separate:

| Class | Accepted input | Decision use | What it does not establish |
| --- | --- | --- | --- |
| Current shipped behavior | Repository code, tests, and pushed G9B authority | Exact current failure and compatibility baseline | Future age-gate classification or HTML import |
| User observation | AppID `3768760`; the existing request returned `source_redirect_rejected`; no OpenAI call was observed because source acquisition stopped first | Bounded product-problem input | A verified redirect target, provider-wide behavior, a formal live checkpoint, or support for the title |
| First-party web facts | Current public Valve/Steam support, agreement, privacy, security, and Store-announcement materials | Conservative account, automation, privacy, and age-assurance boundary | Provider permission for this project or a stable machine-readable Store contract |
| Product-owner preference | Pause for user action, then explicit continuation; no automated bypass | Outcome selection and product intent | Runtime implementation or legal/provider approval |
| Selected future architecture | Exact redirect classifier plus external-browser/manual-HTML handoff | Contract for a separately approved bounded runtime slice | Shipped behavior |
| User-supplied analogy | “小黑盒” as pause → human action → continue | UX analogy only | Knowledge of that product's implementation, legality, provider relationship, or suitability for copying |

No screenshot, OpenAI dashboard material, local path, Cookie, credential, raw
page material, or private browser state is repository evidence for this decision.

## 3. Current shipped G9B behavior

The shipped G9B direct route remains exactly:

```text
POST /api/research-reports/igdb-steam-store-profile
```

It is the seventeenth FastAPI method/path operation. Its strict five-field
request, six-key success data, result discriminant
`research_report_igdb_steam_store_profile_run`, schemas
`automatic_research_report_v1` and `general_game_report_v1`, and current-response-
only publication remain unchanged.

Current Steam transport uses one exact request to the confirmed AppID page with
`follow_redirects=False`, `trust_env=False`, no authentication, no accepted
Cookie, and zero retry. The current source service maps every `3xx` response to:

```text
source_redirect_rejected
```

It follows no redirect, parses no redirect body, invokes no OpenAI report stage,
and publishes no partial source or report. G9B.1 preserves that behavior.

The user-supplied `007 First Light` observation is consistent with this fail-
closed stage order: source acquisition stopped at the redirect response before
OpenAI. The observation does not include a trusted `Location` projection and
therefore does not prove that the redirect was an age gate. The title remains
unsupported by the current direct route.

## 4. Age gate, CAPTCHA, and age assurance are distinct

An **age gate** is a provider-presented content-access step that asks the user to
make an age-related choice before viewing a page. It is not, by itself, proof of
identity or a CAPTCHA.

A **CAPTCHA or anti-automation challenge** attempts to distinguish a human from
automation. Image selection, text recognition, device attestation, or another
challenge can appear independently of an ordinary age gate. This project will
not solve, classify, outsource, or simulate those challenge interactions.

**Age assurance** can require an authenticated account or another legally or
regionally prescribed verification method. Valve's current UK-specific support
material describes an account and payment-linked process for some adult-content
access. That is not equivalent to the ordinary Store age-check redirect and is
outside the approved continuation path.

Human completion of any provider step does not establish Valve permission for
automated acquisition, reuse, retention, or publication.

## 5. First-party web facts and limits

The bounded review used only current public first-party materials and made no
Steam product-page or account request:

- [Steam Subscriber Agreement](https://store.steampowered.com/agreement/?l=english)
  states that account credentials and account information are personal, restricts
  non-human-controlled automation, and prohibits using a proxy or other method to
  disguise place of residence.
- [Valve Privacy Policy](https://store.steampowered.com/privacy_agreement/)
  describes website interaction data, bot-detection processing, Cookies, and
  personalization. A browser-saved page can therefore be session- or user-
  influenced and cannot be trusted merely because it came from a browser.
- [Steam Guard support](https://help.steampowered.com/en/faqs/view/06B0-26E6-2CF8-254C)
  treats login credentials and a Steam Guard code as account-security layers.
  This project must not request or handle either.
- [Steam's UK age-assurance support](https://help.steampowered.com/en/faqs/view/292B-3DA3-CFC8-97F6)
  describes a region-specific authenticated account and payment-linked process
  for access to some adult-content Store pages. The project will not integrate
  with that process.
- [Steam's Store-content FAQ](https://store.steampowered.com/news/posts/?enddate=1549303621&feed=steam_blog)
  explains that Store age gates can recur because age may be retained only for a
  browsing session under rating-agency rules. This supports treating an ordinary
  age gate as session-scoped presentation, not as durable identity proof.

These materials justify a conservative product boundary. They do not grant this
project permission to fetch, automate, reproduce, or republish Steam material.
Automation and reuse risk remains unresolved and must stay visible.

## 6. Selected human-in-the-loop meaning

The selected direction permits a future application to pause and ask the user to
complete a provider-presented step in an ordinary external browser. The user—not
the application—must perform any birth-date selection, image selection, one-time
code entry, bank/card confirmation, or other human verification.

The application must not:

- solve or classify CAPTCHA images or use OCR for a challenge;
- simulate challenge clicks or automatically submit an age-check form;
- submit a fabricated or hard-coded date of birth;
- create, accept, import, extract, copy, persist, or replay Steam Cookies;
- import session headers, CSRF tokens, or an authenticated browser profile;
- request a Steam username, password, QR login, or Steam Guard code;
- log in to Steam or operate a Steam account;
- collect, inspect, or process card, security-code, one-time-code, billing, or
  banking-app data;
- operate an embedded WebView, Playwright, Selenium, or another automated
  browser for provider access;
- bypass regional or legal age assurance;
- use a challenge-solving service, proxy, or alternate region;
- follow an unknown redirect; or
- use an undocumented Steam endpoint or third-party site as a hidden fallback.

“小黑盒” remains only a user-supplied UX analogy for pause → human action →
continue. No implementation claim about that product is accepted.

## 7. Future exact redirect classification

> **Historical classifier record — completed by G9B.1.1 planning.** Current G9B
> behavior below is unchanged. The canonical amendment now freezes the future
> eligible status set as `301`, `302`, `303`, `307`, and `308`, plus exact ASCII
> length/control-character constraints; none is implemented by either docs slice.

The current direct network method remains strict and fail-closed. A future
runtime may classify one response as Steam age-gate-required only when every
condition below passes:

- the status is one of the redirect statuses explicitly selected and tested by
  the future runtime contract;
- `Location` is present exactly once;
- the target is HTTPS or a safe same-origin relative path;
- resolution produces host exactly `store.steampowered.com`;
- userinfo is absent;
- an explicit port is absent;
- query and fragment are absent;
- the path contains no percent encoding;
- the path contains no repeated slash;
- the path is exactly `/agecheck/app/{same_positive_uint32_app_id}/`; and
- the redirected AppID equals the submitted AppID.

The future classifier must not follow that redirect, follow a second redirect,
parse a redirect body, or create or accept a Cookie. G9B.2 must freeze the exact
eligible status-code set before implementation; G9B.1 does not guess it.

The planned safe public category is:

```text
source_age_gate_required
```

The suggested HTTP status is `409`. The safe message meaning is:

> Steam requires user-completed age verification in a normal browser. No
> redirect was followed and no challenge was automated.

Every redirect that fails any condition remains `source_redirect_rejected`.
This classification must not become general redirect following.

## 8. Selected next compatibility method

> **Historical method record — superseded by G9B.1.1.** The following manual-
> file-only flow records the G9B.1 decision-time recommendation. It is no longer
> the current primary G9B.2 method; G9B.1.1 selects an explicit active-tab
> WebExtension and retains manual HTML only as a separately approval-gated
> optional fallback.

The sole selected G9B.2 MVP method is **user-assisted external-browser completion
plus explicit local HTML-only upload**.

The future flow is:

1. The user invokes the unchanged G9B direct route.
2. Only an exact eligible redirect returns `source_age_gate_required`.
3. React preserves the confirmed IGDB + Steam binding and any prior compatible
   report.
4. React explains that Steam requires manual verification, no redirect was
   followed, no CAPTCHA or age step will be automated, and Steam credentials or
   Cookies must not be supplied. It recommends a signed-out/private browser when
   possible and states that some regional/account age-assurance flows remain
   unsupported.
5. The user explicitly activates **Open Steam page for manual verification**.
6. The operating system opens only
   `https://store.steampowered.com/app/{confirmed_appid}/` in an ordinary external
   browser.
7. The application makes no observation of that tab and receives no browser
   session state.
8. The user performs every displayed step manually.
9. After reaching the product page, the user saves **Webpage, HTML Only**.
10. The user returns and explicitly selects that single `.html` file.
11. A separate local import route reads and validates the file request-scoped.
12. Publication occurs only after the existing AppID, title, canonical URL,
    structure, source-budget, and report validations pass.

This is a human-assisted source handoff, not automated bypass. There is no
automatic fallback to G4; the user may separately choose the unchanged G4
profile action.

## 9. Exact future G9B.2 contract

> **Historical contract record — superseded by G9B.1.1.** The phase name,
> multipart/manual-file request, and imported-page result discriminant below are
> no longer the current G9B.2 contract. The canonical amendment freezes the
> Chrome/Edge WebExtension-assisted phase, strict JSON begin/submit/cancel union,
> parser-preserving capsule, and browser-page result discriminant instead.

The one recommended next runtime slice is:

> **Phase 6G-G9B.2 — User-Assisted Steam Product-Page HTML Import for Age-Gated
> Titles MVP**

Its classification is `full-stack bounded local runtime / explicit user-supplied
source snapshot / no Steam request on the import route / eighteenth FastAPI
operation / current-response only / no browser automation / no credential or
Cookie handling`.

The recommended separate operation is:

```text
POST /api/research-reports/igdb-steam-store-profile/user-page
```

The multipart fields are exactly:

```text
igdb_id
selected_title
steam_app_id
steam_expected_title
research_object_revision
steam_page
```

The upload contract is:

- exactly one `.html` file;
- maximum `1,048,576` bytes;
- display-safe filename that is never trusted as identity;
- request-scoped read and close on every endpoint path;
- strict UTF-8;
- no compression, archive, directory, secondary asset, or MHTML;
- no image, script, CSS, Cookie, header, or browser-profile upload;
- no client-supplied URL accepted as authority; and
- no persistence, logging, export, browser storage, Project Record, or history.

The import route performs zero Steam requests. It may preflight OpenAI before
IGDB acquisition, reacquires the exact-ID IGDB profile through the unchanged
lifecycle, and passes the uploaded text through the same production Steam parser
and projection contract. It requires exact AppID, canonical/OG binding,
case-sensitive expected-title parity, short description, and About structure.

An age-check-only, login, challenge, consent, error, unrelated,
personalized-unsafe, or mismatched document fails closed. Rejection should be
based on the exact allowlisted product-page structure and identity contract; it
must not inspect or classify challenge images.

Successful import creates the same `official_product_page` /
`steam_store_app_page` Source Record, uses the same two-source 18-draft budget,
requires at least one Steam fact, and invokes exactly one extraction plus one
primary selection. It publishes no partial source or report, performs no
fallback, and creates no persistence or history.

G9B.2 must make provenance explicit with a distinct result discriminant. The
recommended value is:

```text
research_report_igdb_steam_store_user_page_run
```

The Source Record reuse note and report disclosure must state that:

- the user supplied a browser-saved page after manually completing provider
  access steps;
- the application did not fetch the Steam page;
- the application did not observe or automate the challenge;
- the snapshot was request-scoped, current-response-only user-supplied material;
- Store copy remains marketing material, not independent validation; and
- technical import success is not provider permission.

Raw uploaded HTML must be removed from memory after projection and never enter a
dataclass representation, Source Record, fact, claim, audit, response, download,
log, cache, browser storage, Project Record, or report history.

## 10. Regional and account age-assurance boundary

No continuation path is approved when access requires authenticated or payment-
linked age assurance. The project will not add Steam account integration,
username/password, QR login, Steam Guard, payment-card collection, security-code
collection, one-time-code collection, banking-app interaction, stored-payment-
method inspection, account preference changes, authenticated browser-profile
import, Cookie files, browser-profile folders, or session export.

A future compatible surface reports:

```text
source_age_assurance_unsupported
```

when the required product page can be accessed only through that class of flow.
G9B.1 does not implement this category or select its HTTP status.

## 11. Rejected and deferred alternatives

| Alternative | Decision for G9B.2 | Reason |
| --- | --- | --- |
| `follow_redirects=True` | Rejected | Weakens the exact no-follow trust boundary and can cross into unknown flows |
| Automatically POST an age-check form | Rejected | Automates a provider-presented human access step |
| Submit a hard-coded or fabricated birth date | Rejected | Falsifies user input and bypasses the selected human-control boundary |
| Set age-related Cookies | Rejected | Creates provider session state and hidden continuation behavior |
| Import browser Cookies | Rejected | Exposes private authenticated/session material |
| Reuse the user's Steam session | Rejected | Couples the application to private account state |
| CAPTCHA-solving service | Rejected | Outsources challenge bypass |
| OCR or image classification for CAPTCHA | Rejected | Automates challenge interpretation |
| Playwright, Selenium, or browser automation | Rejected | Observes or controls provider interaction |
| Embedded WebView | Rejected | Creates account, Cookie, challenge, and security ownership the project does not accept |
| Browser-extension DOM capture | Deferred / planning-required | Potential later UX work, not the selected local HTML MVP |
| Steam login or API account integration | Rejected | Requires credentials, account state, and a separate provider contract |
| Proxy or region switching | Rejected | Attempts to change regional access conditions |
| Undocumented Store API fallback | Rejected | Hidden, unsupported provider method |
| Third-party site fallback | Rejected | Changes provider, provenance, and compliance scope |
| SteamDB | Rejected | Third-party, no public API, and outside the official-product source contract |
| Title-only content reconstruction | Rejected | Cannot establish source-backed product content |
| Ask an LLM to fill missing Steam text from memory | Rejected | Fabricates unsourced facts and breaks evidence identity |

The final two extension statements above are historical decision-time text.
G9B.1.1 is the separately approved planning amendment that supersedes them: an
explicit active-tab WebExtension is now the primary future G9B.2 handoff, while
runtime approval remains separate.

## 12. Compatibility and preservation matrix

> **Historical future-column record.** The current-behavior column remains
> accurate. G9B.1.1 supersedes the manual-import future column with its
> WebExtension, capsule, pairing, and strict JSON route contract while preserving
> the same compatibility boundaries.

| Boundary | Current after G9B.1 | Future G9B.2 direction |
| --- | --- | --- |
| Direct G9B request | Unchanged strict network request | Remains unchanged |
| Redirect behavior | Every `3xx` is `source_redirect_rejected` | Exact same-AppID age-check classifier may add a safe planned category |
| FastAPI operation count | Exactly seventeen | Separate import route would be the eighteenth |
| Steam request on import | Does not exist | Exactly zero |
| G4 | Separate and byte-compatible | No automatic fallback; remains separately user-selectable |
| Public schemas | Unchanged | Must remain unchanged unless a separately approved migration is required |
| OpenAI | One extraction plus one primary selection after valid sources | Same call budget after valid imported projection |
| Raw material retention | No raw Steam body retention | Uploaded HTML request-scoped and deleted after projection |
| History and persistence | None | None |
| Provider permission | Not established | Not established by human completion or import success |

## 13. Future implementation and verification obligations

> **Historical verification record — superseded in part by G9B.1.1.** The
> redirect, parser, identity, privacy, atomicity, and continuity obligations stay
> preserved. The multipart/file-specific obligations are replaced by the
> canonical amendment's extension, capsule, pairing, strict JSON, and real-
> browser verification matrix.

A separately approved G9B.2 must freeze the exact eligible redirect status list,
strict singleton `Location` parsing, URL resolution rules, category/status
mapping, multipart request and result discriminant, upload closure, memory
cleanup, parser reuse, identity parity, source disclosure, and frontend focus/
stale-result behavior before implementation.

Its offline verification must cover accepted and rejected redirect shapes,
duplicate or missing `Location`, foreign AppID, unsafe schemes/hosts/ports,
query/fragment/encoding/repeated-slash variants, zero redirect follow, zero
Cookie, zero Steam request on import, upload size/extension/UTF-8/closure,
age-check/login/challenge/consent/error/unrelated/personalized-unsafe rejection,
exact parser parity, raw-body non-retention, atomic failure, source budgets,
OpenAI call order, current-response continuity, accessibility, and exact route
inventory. Live provider acceptance, browser challenge interaction, regional
age-assurance, and provider permission remain separate.

## 14. Closure and non-capability statement

> **Historical closure — amended by G9B.1.1.** The closure below remains the
> exact G9B.1 decision-time record. Its manual-HTML-as-sole-method and old G9B.2
> contract bullets are superseded; all human-challenge, safety, privacy,
> provider-risk, and planned-not-implemented conclusions remain preserved.

G9B.1 closes only the compatibility decision:

- current G9B remains strict and fail-closed;
- the `007 First Light` redirect is a user-supplied observation, not a formal
  checkpoint or successful source run;
- age gate, CAPTCHA, and account/payment-linked age assurance remain distinct;
- user-assisted completion is selected;
- automated bypass is not approved;
- the exact future same-AppID age-check classification shape is frozen;
- local HTML-only handoff is the sole selected next MVP method;
- G9B.2 has one exact recommended route, file boundary, parser/identity contract,
  provenance disclosure, and zero-Steam-request import rule; and
- automation/reuse terms, provider permission, product acceptance, and target-
  user acceptance remain unresolved.

`source_age_gate_required`, `source_age_assurance_unsupported`, the eighteenth
operation, local HTML upload, external-browser action, and imported-source result
discriminant are planned—not implemented. No current title, including `007 First
Light`, gains support from this document.

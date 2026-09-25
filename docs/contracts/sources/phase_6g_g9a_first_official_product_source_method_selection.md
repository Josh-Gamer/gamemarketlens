# Phase 6G-G9A — First Official Product Source Method Selection

## 1. Status and classification

Phase 6G-G9A is a `planning-only / source-specific feasibility / compliance /
runtime-contract selection` authority record.

The original G9A planning occurred at conversation level. This document
formalizes that planning in the repository only under the user's later explicit
approval; it does not claim that the original conversation created repository
authority. G9A itself made no provider or product request, added no runtime, and
did not approve Phase 6G-G9B. G9B remains separately gated.

## 2. Repository authority and product problem

This formalization was prepared against GitHub pushed `main` at
`67e0cdfc0a02fc7de7641c33db98f38e45f8102e` (`docs: close Phase
6G-G8A.1 verification`), tree
`42ebe000e7887e3751da781b8cc05b8ecdaa2f68`, with sole parent
`ef4ac0e15d44fbad629bf68969a2aeaeea900016`.

The [G6 planning authority](../product/phase_6g_g6_multi_source_report_coverage_and_north_star_information_architecture_planning.md)
distinguishes collection coverage, extraction coverage, publication coverage,
and product adequacy. Those remain separate concepts. Current G4/G8A provides
identity and profile metadata, partial core-experience text, and explicit
one-source limitations. It does not adequately provide product positioning,
official feature descriptions, business-model observations, or richer
core-experience detail.

G4 therefore remains a technically functional one-source game-profile report,
not the general research-report promise. G9A selects only methods for a bounded
diagnostic; it does not change collection, extraction, publication, or adequacy
status in the shipped product.

## 3. Candidate-method comparison

This section records the original conversation-level planning conclusions. This
repository formalization performs no new external webpage research and makes no
additional product request.

### Documented Steam Web API

The documented Steam Web API is Steam's structured data path. Every candidate
method still requires method-specific review of key requirements, terms, rate
limits, and fields. The G9A review found no documented per-AppID Web API method
for short description or `About This Game` product copy.

`ISteamUserStats/GetNumberOfCurrentPlayers/v1` is a time-point market-context
signal. It is not a product-description source. Success on that method would not
solve official product-description coverage.

### Steam Store public app-page HTML

`https://store.steampowered.com/app/{appid}/` is an official Valve-hosted product
page. Its short description and `About This Game` copy have clear potential value
for product positioning and core-experience coverage.

The page is not a formal Web API. Page automation, reuse, applicable terms, and a
stable machine contract remain unresolved. A path omitted from `robots.txt` is
not thereby permitted, and low request frequency reduces load without itself
establishing provider permission. G9A does not approve generic crawling or
production scraping.

### SteamDB

SteamDB is a third-party Steam-derived source, not an official product source. It
has no public API, and existing planning authority records that its FAQ does not
permit scraping or crawling. It remains manual analyst reference or
permission-only material and is excluded from G9A.1 automatic acquisition.

### Other future sources

GameSpot, Metacritic, HowLongToBeat, and other sites are outside this checkpoint
and are not official product sources. Any future use requires a separate
provider/site-specific review of API availability, terms, robots, attribution,
sampling, methodology, retention, and fake-test contracts. A generic multi-site
scraper must not introduce them together.

## 4. Original G9A outcome and later user risk decision

The chronology is:

1. The initial G9A decision found no method already qualified to enter G9B
   runtime.
2. Exact Steam Store AppID page HTML was the only reviewed method with enough
   official-product content value for the missing product-description dimension.
3. The user later explicitly accepted one local, single-user, fixed-AppID,
   two-request, no-retry, no-browser, and no-retention technical checkpoint.
4. That risk decision creates **Conditional diagnostic eligibility** only.
5. It does not create G9B eligibility, production permission, terms resolution,
   API/schema/frontend approval, or source-adapter approval.

The replacement execution and its consequences are governed separately by the
[G9A.1 frozen protocol](phase_6g_g9a_1_steam_api_and_store_html_bounded_acquisition_checkpoint_protocol.md)
and its sanitized result authority.

## 5. Selected exact diagnostic methods

The fixed object is **Hades**, Steam AppID **1145360**.

Method A:

```text
GET https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/
query: appid=1145360
response form: JSON
```

Method B:

```text
GET https://store.steampowered.com/app/1145360/
query: none
response form: HTML
```

Method A is an official structured-signal diagnostic. Method B is an official
product-copy technical diagnostic. Method A does not automatically become a G9B
official-product source. G9B's core method question remains dependent primarily
on Method B or a future formally documented product-description API.

## 6. Public compatibility

G9A planning and the G9A.1 checkpoint change no public boundary. The current G4
request contains no Steam AppID, and current G4 success data contains the singular
`research_source`. A future two-source runtime must not silently reinterpret the
existing G4 operation.

A future G9B would likely need a separately approved operation, request, result,
and frontend contract. That migration is not performed by G9A or G9A.1. Exactly
sixteen FastAPI method/path operations, `automatic_research_report_v1`,
`general_game_report_v1`, current-analysis `3c.3`, one extraction plus one
primary-fact selection, `store=False`, and zero retry, fallback, repair, or third
model call remain unchanged.

## 7. G9B eligibility

The later G9A.1 final recordable execution closed as **Partial**: the structured
API projection succeeded, while the bounded Store HTML body failed the frozen
strict projection with `source_structure_changed`. G9B is therefore **not
technically eligible on this evidence** and remains unapproved.

Even a future technical success could establish only
`eligible for a separately approved G9B contract decision`; it could not approve
G9B implementation. Terms and reuse authority, identity lifecycle, the exact
two-source budget, public API migration, and frontend migration still require a
separate approved contract.

## 8. Non-goals and stop conditions

G9A and G9A.1 do not authorize:

- a generic fetcher, crawler, scraping framework, or arbitrary URL;
- title-only AppID guessing, slug guessing, or search-result-first selection;
- browser automation, JavaScript, cookies, login, credentials, API keys, or
  ambient proxy use;
- WAF, CAPTCHA, age-gate, region, access-control, or technical-control bypass;
- retry, fallback, pagination, detail fan-out, or silent G4 fallback;
- raw HTML persistence, source snapshots, cache, report history, or Project
  Records;
- a third model call;
- SteamDB scraping or adjacent multi-site expansion; or
- G9B implementation, runtime source adapters, API/schema/frontend changes,
  accepted-evidence expansion, report generation, history, refinement, or
  persistence.

The diagnostic must stop if its frozen protocol cannot be followed exactly or
if any prohibited access mechanism becomes necessary.

## 9. Closure

Phase 6G-G9A closes as:

```text
Planning complete
Conditional diagnostic eligibility only
G9B not approved
```

No live request occurred within G9A itself. The later G9A.1 checkpoint remains a
separate diagnostic authority record and cannot retroactively turn G9A into a
runtime implementation.

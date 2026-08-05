# Phase 6G-G8A.1 — Deterministic Fact Statement Component and Release-Row Bound Correction

**Classification:** backend-only bounded runtime correction / contract alignment  
**Delivery date:** 2026-08-06  
**Baseline:** `e884bd8f122a7049ed45bb9b99758c4953f51fbe` — `docs: record Phase 6G-G8A push status`  
**Material commit:** `fedf0390429a85b938373070f82af940caab13b6` — `fix: bound structured fact statement components`  
**Material tree:** `5b74403e5551195a69db68142322f2bf1852bda5`

## Delivered correction

G8A.1 aligns deterministic IGDB fact rendering with the approved statement contract:

- every displayed title, list value, relationship name, taxonomy scalar, and release-text component is bounded to 80 Unicode scalars;
- an over-bound value is rendered as its first 79 scalars plus one Unicode ellipsis;
- fact limitations state represented/available counts, shortened-component counts, and the 80-scalar bound;
- release context reads only the first two canonical projected release rows;
- more than two projected rows produce an explicit `represented 2 of N` limitation;
- per-row statement budgets preserve representation of both selected rows before optional fields are omitted;
- existing total statement and fact-limitation model bounds remain in force.

The collected owning tests are preserved through `research_report_g8a_projection_legacy.py`; the former whole-value assertion is excluded from collection and replaced with exact 80/81/200 component-bound tests plus sparse four-row release tests that require rows three and four to remain absent.

## Preserved boundaries

The correction changes no source acquisition, canonical IGDB projection, `content_text`, content hashing, source-ID construction, structured-fact slot, extractor input, provider call, public model, API route, response key, frontend production file, dependency, lockfile, Environment, persistence, history, or refinement contract.

The fixed short-value, one-row G8A migration input continues through unchanged rendering branches; the checked-in G2 fixture path and files are unchanged. G4 remains one exact-ID, one-source IGDB profile report. G5 remains withdrawn and unexecuted; G6 remains the multi-source planning authority; G7 remains the shipped shell; G9 remains unapproved.

## Verification boundary

The execution environment had GitHub connector access but no network-capable local repository checkout. The following focused, provider-free checks passed before delivery:

- Python compilation of the corrected projector and replacement test module;
- an isolated contract harness covering 80-, 81-, and 200-scalar values;
- deterministic 79-scalar-prefix-plus-ellipsis rendering;
- exact shortening and represented/available limitation text;
- first-two-row behavior with rows three and four excluded;
- statement length at or below 800 and fact limitation length at or below 500;
- fixed short-value and one-row statement compatibility;
- a pytest collection simulation proving retained tests remain collected while the contradictory test is replaced;
- connector comparison proving the material commit has one parent and exactly three changed paths;
- final GitHub `main` fast-forward read-back;
- no provider client, credential variable, `.env`, or live external request was used.

Repository-wide Ruff, strict mypy, canonical pytest, hostile pytest, frontend Vitest, and production-build gates were not executable in this environment and are **omitted—not passed**. GitHub exposes no CI status checks for the material commit. G8A.1 must not be represented as fully repository-verified until those canonical gates pass in the normal project checkout.

No PR, remote feature branch, tag, or GitHub Release was created.

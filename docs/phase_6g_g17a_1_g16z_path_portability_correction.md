# Phase 6G-G17A.1 — G16Z Authority-Path Windows Worktree Portability Correction

## 1. Classification and starting authority

G17A.1 is an approved docs-only repository-path-portability correction. Its
material scope is one path-only rename, current-link alignment, historical-path
preservation, this authority record, and one prospective filename rule. It adds
zero production runtime, test change, database or migration change, PostgreSQL
execution, provider work, dependency or configuration change, application
composition, FastAPI behavior, frontend, or WebExtension behavior.

The verified starting pushed `main` is
`81846fe63927c4482a8184ad42c6cce2b08204db`, titled
`docs: record Phase 6G-G17A push status`, with tree
`5453f53b3a1a9edd1bf48ec48365a288cec4c365` and sole parent
`ed3f7723978bca2ac23f0d49c55f0c7e8a6ad3b4`. Native Git, direct remote, and
GitHub agreed on this identity at preflight.

## 2. G17A closure preservation

The bounded G17A closure review passed. G17A material
`ed3f7723978bca2ac23f0d49c55f0c7e8a6ad3b4`, titled
`feat: add session-bound CSRF bootstrap`, has tree
`2caa53fb943e18708305fb33e849b7709d14092d`, sole parent
`7d249a1a82773ec370f89a32252c13fda7ba3938`, and exact 19-path 2,179/23 scope.
The starting commit is G17A's exact two-path 243/0 pushed-status commit. Their
ancestry is pure and linear; the G17A feature branch is remote-absent and no
associated pull request exists.

Static source inspection continues to show SessionSvc-1 and SessionSvc-2A as
implemented, accepted, uncomposed, and not user-facing. The authentication
package has the exact ten public exports; the request proof remains private;
the `c1` bootstrap exists; and there is no SessionSvc-2B same-origin mutation
guard, FastAPI authentication composition, Cookie delivery, or complete browser
CSRF enforcement. G17A's recorded runtime evidence is historical and is not
rerun by G17A.1.

## 3. Observed Windows/Codex checkout failure

A Windows/Codex worktree initialization attempt reported the bounded failure
class:

```text
Filename too long
Could not reset index file to revision 'HEAD'
```

The reported tracked repository-relative path was:

```text
docs/phase_6g_g16z_session_svc_2_private_current_session_proof_handoff_session_bound_csrf_and_same_origin_mutation_guard_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
```

No private absolute cache path, user-profile path, machine identifier,
credential, or environment value is repository authority.

## 4. Repository-side root cause

The starting tree contains that path exactly once. Its repository-relative
ASCII length is 191 characters and its filename-component ASCII length is 186
characters. Under the selected 80-UTF-16-code-unit absolute worktree-root
envelope, its projected full path is `80 + 1 + 191 = 272` code units, above the
repository-selected maximum of 259.

The worktree Retry established only that one local checkout later succeeded. It
did not remove the tracked pathname. G17A.1 removes this observed repository-side
offender without claiming that every possible Windows path issue is impossible.

## 5. Pre-rename tracked-path inventory

Native `git ls-tree` authority reported 719 tracked paths. The 20 longest paths
before the rename were:

| Repository-relative path | Relative | Filename | Projected at root 80 |
| --- | ---: | ---: | ---: |
| `docs/phase_6g_g16z_session_svc_2_private_current_session_proof_handoff_session_bound_csrf_and_same_origin_mutation_guard_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md` | 191 | 186 | 272 |
| `docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md` | 172 | 167 | 253 |
| `docs/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md` | 164 | 159 | 245 |
| `docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md` | 155 | 150 | 236 |
| `docs/phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md` | 152 | 147 | 233 |
| `docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md` | 151 | 146 | 232 |
| `docs/phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md` | 144 | 139 | 225 |
| `docs/phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution_and_row_level_security_architecture_freeze.md` | 141 | 136 | 222 |
| `docs/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md` | 139 | 134 | 220 |
| `docs/phase_6g_g14_1a_6_4_4_wikidata_match_enrichment_projection_failure_stage_classification_and_hostile_compatibility_coverage.md` | 130 | 125 | 211 |
| `docs/phase_6g_g10b_1_6c_steam_review_item_local_language_polarity_rejection_and_simplified_chinese_pair_preservation_hardening.md` | 129 | 124 | 210 |
| `docs/phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md` | 129 | 124 | 210 |
| `docs/phase_6g_g12_5_end_to_end_same_scope_regeneration_lineage_source_outcome_variability_and_history_continuity_acceptance.md` | 126 | 121 | 207 |
| `docs/phase_6g_g10b_1_6b_1_steam_review_response_contract_safe_substage_classification_and_compatibility_evidence_hardening.md` | 125 | 120 | 206 |
| `docs/phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md` | 124 | 119 | 205 |
| `docs/phase_6g_g10a_1_bounded_english_and_simplified_chinese_steam_review_language_sampling_and_trust_contract_amendment.md` | 122 | 117 | 203 |
| `backend/src/game_market_intel/research_reports/providers/prompts/fact_extractor_selected_profile_player_feedback_v1.txt` | 119 | 54 | 200 |
| `backend/src/game_market_intel/research_reports/providers/prompts/fact_extractor_selected_profile_player_feedback_v2.txt` | 119 | 54 | 200 |
| `backend/src/game_market_intel/research_reports/providers/prompts/fact_extractor_selected_profile_player_feedback_v3.txt` | 119 | 54 | 200 |
| `backend/src/game_market_intel/research_reports/providers/prompts/fact_extractor_selected_profile_player_feedback_v4.txt` | 119 | 54 | 200 |

The old G16Z path was the only tracked pathname whose projected full length
exceeded 259. Long prose stored inside a file is not a tracked-path checkout
offender.

## 6. Exact old-to-new path mapping

The only renamed authority path is:

```text
old current path:
docs/phase_6g_g16z_session_svc_2_private_current_session_proof_handoff_session_bound_csrf_and_same_origin_mutation_guard_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md

new current path:
docs/phase_6g_g16z_session_svc_2_contract_freeze.md
```

The repository-relative length changes from 191 to 51 characters; the filename
component changes from 186 to 46 characters. The reduction is 140 characters.

## 7. Blob and document-content preservation

The starting old-path and renamed new-path object mode is `100644`; both resolve
to blob `db6d21b0c6b7d627add18c25737baa482f4e22ef`. Each is 33,570 bytes, has
707 LF-terminated lines, strict UTF-8 without BOM, LF line endings, and a final
newline. Their SHA-256 is
`0bbe4a31c52f170453cef99c2a6397d550027f96a4a4abae4f8e2047ffa6d3c5`.

Git reports the entry as a 100% rename. The unchanged H1 is:

```text
# Phase 6G-G16Z — Provider-Neutral SessionSvc-2 Private Current-Session Proof Handoff, Session-Bound CSRF, and Same-Origin Mutation-Guard Critical-Path Decomposition and Exact First-Runtime Contract Freeze
```

All headings, prose, tables, code fences, embedded links, architecture decisions,
historical facts, and G16Z/G16Z.1/G17A relationships remain byte-identical.

## 8. Current links versus historical exact paths

The material link alignment makes contributor, product, backend, architecture,
G15, G16H, G16J, G16X, and G16Y authorities use the compact current path.
G16Z.1 and G17A state the later G17A.1 relationship. The post-first-push status
correction updates the current handoff and milestone links after material
delivery is proved.

Exact prior-commit path inventories remain historical facts. In particular,
G16Z, G16Z.1, and G17A material-scope records continue to show the pathname that
those commits actually changed. Such literals are not current links and are not
rewritten as though prior Git history used the compact path. This document's
mapping is the approved G17A.1 rename record.

## 9. Prospective compact-filename rule

Starting after G17A.1, every newly created phase-authority Markdown file under
`docs/` must use an ASCII repository-relative path of at most 120 characters
and an ASCII final filename component of at most 100 characters. The full
descriptive English title belongs in the Markdown H1; the filename uses a
compact phase-and-subject slug. A longer new path requires a separately approved
portability review.

The rule is prospective only. It does not claim every historical path already
complies, automatically authorize historical renames, or provide a universal
operating-system guarantee. G17A.1 adds no hook, CI workflow, validator,
configuration, or dependency.

## 10. Eighty-character-root portability envelope

The bounded acceptance uses one repository-external ASCII-only detached
worktree root whose resolved absolute path is exactly 80 UTF-16 code units.
For every tracked path, projected full length is `80 + 1 + relative length`.

After the rename, the compact G16Z full path projects to 132 code units. The
longest projected tracked-file path is the G16X authority at 253 code units,
within the selected maximum of 259. This envelope does not certify arbitrary
worktree roots, every editor or archive tool, every operating system, or a
universal `core.longpaths` policy.

## 11. Command-scoped core.longpaths=false checkout acceptance

The final material commit is accepted only through a complete detached
`git -c core.longpaths=false worktree add` checkout at the exact 80-unit root.
Acceptance requires material HEAD/tree equality, clean status, equal tracked
counts, every tracked path present, the old path absent, the new path present,
and the new G16Z blob equal to the starting blob. The override is command-scoped
only and creates no persistent Git setting or user setup requirement.

The actual post-commit checkout result, maximum actual full path, and cleanup
result are recorded only in the post-first-push closure status after they exist;
this material authority does not preclaim a future commit or delivery result.

## 12. Temporary verification-worktree cleanup

The one GUID-scoped verification worktree and its task-owned empty parent must
be removed after a clean successful inspection. The worktree list must then
contain no verification entry, lock, prunable record, or filesystem residue.
Cleanup is a mandatory delivery gate and grants no authority over any other
registered worktree.

## 13. Zero-runtime and zero-database impact

G17A.1 changes no Python source, test, integration script, verifier, Alembic
file, dependency manifest, lockfile, configuration, `.env.example`, Codex
Environment, FastAPI module, frontend, or WebExtension file. It performs no
PostgreSQL, provider, Auth0, OIDC, OAuth, email, browser, deployment, or live
source operation.

## 14. Verification boundary

Executed acceptance is limited to native Git authority, tracked-path inventory,
path-length arithmetic, rename/blob integrity, Markdown/current-link checks,
historical-path classification, documentation/static checks, the command-scoped
detached checkout, verification-worktree cleanup, and native/direct/GitHub
delivery read-back.

The following are **OMITTED — NOT PASSED**: Automatic Setup; Python environment
execution; `pip check`; Ruff; mypy; pytest; Alembic execution; PostgreSQL;
Docker; CLI; frontend; WebExtension; browser; real Chrome; native download;
SessionSvc-2B; SessionSvc-3; OIDC; Auth0; OAuth; email; live provider;
penetration testing; deployment; backup/restore/PITR; and Gate 2. G17A's Ruff,
mypy, pytest, CLI, Alembic, PostgreSQL, and cleanup evidence is
repository-recorded historical G17A evidence reported by Codex and is not rerun
in G17A.1.

## 15. Current-state preservation

G17A remains Closed. SessionSvc-1 and SessionSvc-2A remain implemented,
accepted, uncomposed, and not user-facing. SessionSvc-2B and SessionSvc-3 remain
unapproved, unimplemented, and not started. AuthDB-3 remains Closed.

Database head remains `g16v0011`: 11 revisions, 6 business tables, 69 columns,
31 indexes, 25 policies, 13 production functions, 27 logical
auth-function-owner ACL groups, and 11 auth-runtime EXECUTE signatures. The
current application remains filesystem-backed and PostgreSQL-uncomposed at 30
FastAPI operations and 30 health capabilities, with no browser authentication,
authentication Cookie, FastAPI CSRF endpoint, same-origin mutation guard, or
complete browser CSRF protection. Gate 1 remains Mixed / Narrow and Closed;
Gate 2 remains mandatory, unapproved, and not started.

## 16. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G17A.1 does not
move the tag or modify the Release.

## 17. Delivery boundary

Delivery uses the approved direct fast-forward path: local-only branch
`codex/phase-6g-g17a-1-g16z-path-portability`, one material commit, bounded
detached checkout and cleanup, fresh moved-main guard, fast-forward of local
`main`, first main-only push and read-back, exact two-file compact status
correction, and second main-only push. Commit identities and push results are
recorded only after they exist.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick, force push, tag, Release, asset, repository metadata, visibility,
ruleset, branch-protection, runtime implementation, or successor phase belongs
to this slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

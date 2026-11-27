# Dependency security and workspace repair

This record tracks dated dependency findings and their verification.

## November 25 review of the report and comparison dependencies

The review started at pushed main `9e36ec69`. The approved Windows Setup
ran in an independent worktree so the retained private connection process
could continue using its original interpreter.

| Surface | Version change | Applicability |
| --- | --- | --- |
| Pillow, production | 12.3.0 → 13.0.0 | The report image path decodes supplier bytes. The earlier version matched critical and high advisories. [PyPI version record](https://pypi.org/pypi/Pillow/13.0.0/json) |
| certifi, production dependency graph | Minimum 2026.10.18, locally resolved 2026.11.20 | The previous 2026.7.22 trust bundle matched GHSA-6q48-6c7w-9gw2. Render configures an OS certificate bundle. The effective trust store can depend on the client. [Advisory](https://github.com/advisories/GHSA-6q48-6c7w-9gw2) |
| opentelemetry-api, production dependency graph | 1.45.1 → minimum 1.45.2 within major version 1 | The earlier version matched a telemetry advisory. [Advisory](https://github.com/advisories/GHSA-mf5v-w3w3-f6cg) |
| pypdf, PDF verification | 6.19.0 → 6.21.4 | The development reader matched high advisories. ReportLab produces the hosted PDF. [PyPI version record](https://pypi.org/pypi/pypdf/6.21.4/json) |
| Vite and Vitest, frontend and extension | 7.3.6 → 7.3.7 and 4.1.11 → 4.1.12 | Vite runs during development and builds. Vitest and its mocker run in tests. Both locks retain their existing package names and registry integrity hashes for the new versions. [Vite version](https://registry.npmjs.org/vite/7.3.7) · [Vitest version](https://registry.npmjs.org/vitest/4.1.12) |

On the updated manifests, npm's public advisory endpoint reported no affected
versions across the 259 frontend and 144 extension package names, including
platform-specific lock entries. PyPI supplied version-specific metadata for
all 57 external distributions installed in the Windows worktree. Each registry
record returned an empty advisory list.

At deployed commit `797cf56d`, both Node lockfile hashes matched the reviewed
files. All 38 external Python packages in Render's install summary and all 55
in the Linux development install matched reviewed names and versions. The CI
runtime install and Render listed identical packages. The registry checks
sent only public package identifiers and versions. The base image and
temporary build tools were outside the install comparison. [CI1044 install jobs](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/45664322985)

All four offline Terraform fixtures pin Auth0 provider 1.56.0. The provider
module itself returned zero advisories. A separate November 25 OSV inventory
matched six of the 95 dependency versions declared in the tagged go.mod.
The 22 matched records include aliases. Two gRPC advisories carry an explicit
high severity rating. These fixtures run in an isolated local verifier. GML's
CI and hosted report service do not load the provider. The initial comparison used the upstream module manifest.

On November 27 the review of deployed commit `16d49f92` covered 259 frontend
and 144 extension package names from the exact locks. The registry reported
no advisories for these versions. Per-version PyPI metadata covered 57
Windows distributions, 55 Linux CI distributions and all 38 external
distributions in the resumed Render install log. The Linux and Render
installs resolved HTTPX 0.29.0, checked separately from the Windows version.
All returned empty advisory lists. Base images and transient build tools
remain outside that installed-package comparison.
[CI1051 install](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/46073603317/job/140756141407)
· [HTTPX version metadata](https://pypi.org/pypi/httpx/0.29.0/json)

The exact Windows and Linux provider archives and extracted executables
matched the verifier's SHA-256 pins. Static Go build metadata identified
the linked dependencies. OSV matched five of the 54 checked module/version
and standard-library entries, including gRPC 1.82.1 and Go 1.25.8.
The two gRPC high-severity matches apply to the linked version. The native
provider serves the offline verifier only. Its vulnerable functions have
no demonstrated path from hosted research. The owner accepted retaining these fixed binaries as historical evidence
and paused native execution pending review and update. The Windows verifier,
Linux proof runner and Linux engine worker reject the archived version.
Windows passed 107 verifier tests. Two isolated Linux tests checked the
parent, worker and ambient-authority checks, and the public CLI returned
blocked before opening its evidence or launching Terraform. Existing mirrors,
hashes, results and the omitted regression retain their original status.
Any future execution needs a reviewed replacement and compatibility evidence.
[Tagged module manifest](https://proxy.golang.org/github.com/auth0/terraform-provider-auth0/@v/v1.56.0.mod)
· [gRPC advisory](https://github.com/advisories/GHSA-2v4p-qf9q-27wj)
· [gRPC advisory](https://github.com/advisories/GHSA-vp52-pcj8-j9qc)

The build declaration allows Hatchling 1.x. PyPI reported no advisory for 1.33.0.
The exact transient build environment and changes in upstream advisory data
remain outside the installed Windows inventory.

Setup completed, `pip check` passed, and 90 selected image/PDF backend cases
passed. The frontend passed 11 comparison tests and its build, with a bundle
size warning. The extension passed 13 capture, source and browser adapter tests,
type checking and its build.

## Scope and authority

On October 9 the user approved dependency repair for the existing f83c checkout, the
sekiro-source-binding checkout and the primary checkout. The independent
codex/dependency-security-repair branch isolates the shared manifest changes.
It was fast-forwarded from24c7e34 to verified pushed main114ea0f1; the intervening
SC21 receipt commits changed only documents and did not overlap these edits.
No rebase, stash, reset, framework installation or toolchain upgrade occurred.

SC21 is already adopted under its separate production receipt. This maintenance
changes no schema, source/model request, fee policy, concurrency or production
configuration. The existing CI-gated Render deployment remains the delivery path.

## Findings and minimal fixes

| Package / surface | Finding and applicability | Fixed version |
| --- | --- | --- |
| source-map-js, frontend and extension build/test transitive | [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q), high: malicious indexed source maps can cause synchronous denial of service. Present through tooling; no user-uploaded source-map route was identified. Build dependencies are still relevant | 1.2.1 → 1.2.2 |
| Vitest and @vitest/mocker, test tooling | [GHSA-82fw-gwwq-j7x9](https://github.com/vitest-dev/vitest/security/advisories/GHSA-82fw-gwwq-j7x9), moderate: redirect-mock file disclosure. The inspected app uses jsdom and no public mocker/interceptor plugin route, but the installed vulnerable tooling is patched | 4.1.10 → 4.1.11 |
| pytest, backend development | [9.0.3 security fix](https://docs.pytest.org/en/9.0.x/changelog.html) for CVE-2025-71176 temporary-directory ownership/symlink handling. The former <9 constraint could not select this fix | exact9.0.3 |
| pip, development installer | [PYSEC-2026-3721](https://github.com/pypa/advisory-database/blob/main/vulns/pip/PYSEC-2026-3721.yaml), malicious index URL handling. This does not establish an exploited index or runtime application vulnerability | exact26.2.1 |

Both npm locks were generated by npm, then installed through the exact existing
Setup body. Related allowed-range resolutions include chai6.3.0,
tinyrainbow3.2.0 and extension @jridgewell/sourcemap-codec1.6.0; their full lock
diffs were reviewed. No new production dependency was added. Vitest, mocker and
these related packages use MIT; source-map-js uses BSD-3-Clause. Installed
pip/pytest metadata reports MIT and Python>=3.10, compatible with the supported
Python3.12/3.13 range. Node24.21.0, Vite, TypeScript, worker pool, isolation,
parallelism, global timeouts and retries remain unchanged.

The dev pip pin applies after Setup installs the development requirements.
It does not change ensurepip's bootstrap wheel or claim that bootstrap itself
was patched. Setup still uses the existing trusted registry flow; no alternate
index or package-upload endpoint was introduced. Production installs without
the dev extra are outside this installed-dev snapshot. Python dependencies
with existing ranges remain resolver-dependent; this is not a new complete
Python lockfile.

## Manual Setup and audit evidence

The explicitly authorized manual execution used the unmodified tracked Setup
body, SHA256
9cf8121318d71cebf1e8a7533f6b77c019b77831c94cd448010a6c019010b0a4.
The environment configuration remained unchanged, SHA256
db39e752bfbee3b60bcbd5adc26bcb03a9e470e17c7d332778ef0b05bae5ca9e.
Setup completed with exit0, schema2 marker, both locked node_modules and
current-worktree editable Python authority. pip check found no broken
requirements. Pydantic remained at the accepted2.13.5 pin. This proves manual
exact-body execution, not automatic client Setup dispatch or Cleanup.

Repository-external evidence is retained under the task-owned
gml-dependency-audit-8571314b2d32420d953e316c7ed1d64f directory:

| Receipt | SHA256 |
| --- | --- |
| setup-manual01.log | ffb71912766325c956745cac66257bd880ecdfe2205756734c18196c8dffafde |
| frontend-audit-after.json | 82ea66e0ccad84a853962102ade810a958204034a528b96f9760c189a3be75f5 |
| extension-audit-after.json | 2b4262af269845d19e10aac18594d6d24770dc4f1969977febc7da5a9eec445c |
| python-advisories-after.json | 0dd5fe52748e2906dc3f136b028737f83fa6b4abf422c729561178f6eee9c619 |

Both pre-fix npm audits reported three affected package entries covering the
two distinct npm advisories above. Both post-fix audits exited0 with zero known
findings across development and production dependencies. At04:30:25Z,
exact-version [PyPI JSON](https://docs.pypi.org/api/json/) queries checked all57
installed public Python distributions: zero reported advisories, zero unknown
query outcomes. The local editable project was excluded; only public package
names and versions were requested. No private inputs, credentials or provider
data were sent. These feeds are time-bounded advisory coverage, not proof of
absence of all vulnerabilities.

## Local compatibility and retained failure

Changed owners are backend development tooling and frontend/extension build
and test dependencies. Local feedback owns Windows authority and focused
regressions; actual material CI owns complete backend, typing, CLI, frontend,
extension and production bundle gates.

- Backend pytest9.0.3:467 passed in4.50s for offline execution guards,
  CI scope/required-step validation and protected web-bundle checks.
- Frontend and extension TypeScript checks passed.
- Initial frontend four-file selection:82 passed, one failed in
  ItadPriceSnapshot's first protected success case. Its default1s query did
  not find Game name after navigation; total case time was1.373s. Other cases
  passed. This is retained as a failed run, not a pass.
- Static diagnosis found the private ResearchEntry lazy import. Cold transform
  timing is a supported explanation, not a measured upstream Vitest defect.
  The corrected query scopes itself to the actual research workspace, keeps
  the textbox role/name and all business assertions, and allows5s for that
  local query. The whole test's existing deadline and global settings remain.
- Corrected owning-file run:23 passed in5.53s test time,8.62s elapsed.
  The other three files retain their first-run passes. No unchanged full run
  was retried, and no full-suite waiting exception is claimed.
- Extension capture, bridge, popup languages and source security:51 passed
  in four files. Before each Vitest invocation, no attributable current-worktree
  Vitest process remained. No worker/RPC error or retry was observed.
- One preparatory file-list command used root-relative paths from frontend and
  returned path-not-found; the root-scoped read corrected that inspection only.

Complete local suites/builds are NOT RERUN — CI-owned. New browser200%, native
download and formal PDF acceptance are not claimed by this tooling-only change;
the existing product/UI/export source is unchanged. New paid generation,
provider calls, migrations and public registration are not part of this slice.

## Delivery and remaining work

Material709cad5662b7136d55d5a6f3d1dff627cb45d8e9 was FF-pushed with fresh
native/connector agreement. Actual CI37884559179/job113671525867 passed:
12220 backend cases and two existing skips,959-file Linux/win32 typing,
1262-file Ruff/format,two network-guarded offline CLI paths,1397 frontend cases
in115 files,162 extension cases in15 files, typechecks, production builds and
the protected loader. The complete run ended successfully on October9.

Render automatically deployed the same709cad56 as dep-db474shsrm7s738c1ev0;
the Events page independently showed Live at04:51Z. No manual deploy or
production configuration/SQL operation was performed for this maintenance.
The compact handoff/history correction completes the dated delivery status.

The three requested existing workspaces completed manual exact Setup and
independent editable-authority/pip-check validation. Their six manifest hashes
match their own schema2 completion markers and tracked Git state is clean:

| Workspace | Code baseline | Installed pip / pytest / Pydantic / Vitest |
| --- | --- | --- |
| f83c | unchanged detached e3f430ca | 25.3 / 8.4.2 / 2.14.0 / 4.1.10 |
| sekiro-source-binding | normal FF to709cad56 | 26.2.1 / 9.0.3 / 2.13.5 / 4.1.11 |
| primary main | delivered709cad56 | 26.2.1 / 9.0.3 / 2.13.5 / 4.1.11 |

f83c deliberately retains its historical source and dependency manifests. Its
dependency health passed; it has NOT adopted this security patch, and its older
tooling findings are not cleared. No existing code was replaced to make Setup
pass. The three environments are not interchangeable.

The first sekiro Setup failed during npm ci with EPERM unlinking the exact
lightningcss.win32-x64-msvc.node module. Read-only process-module inspection
identified the old task-owned stable-loading-smoke server, PID18684, listening
on127.0.0.1:19785. The exact module, command and listener were checked before
stopping that process alone. No unrelated process or production service was
stopped. With the known file owner removed, the unchanged Setup body completed
on the second attempt; the failed marker had correctly been invalidated.
No permission changes, manual package deletion or cache workaround was used.

Retained Setup log SHA256 values:

- f83c01:9eebf0ad4c6caf821091c4461fe80feaea42b91111b210c2ffeabc33ecd39e8c.
- primary01:bd6702997d2fd24d84d1a369749079dee8fdf2dce37b310077c49fe87f1f5fa9.
- sekiro01 failed:d7b4642cebffca01bd8e98258e789132f29768d33449a3d3dfeafca0c9794de1.
- sekiro02:632c8cd7ccfa5e0a23d0765312dba7c163f256bcbf8bad1f3f124c687488a32f.

These manual repairs do not validate automatic lifecycle dispatch. Re-audit the
final A–D commit and locks, including later chart/quality-flow dependencies,
before the persistent Goal is complete.

Documentation review covered AGENTS, handoff, README, architecture, positioning,
walkthrough and the relocated legacy sample. Their product/schema/provider
claims are unaffected. Only this record, the current Vitest contract and the
compact handoff/history are maintained. No PR, tag or Release is planned.

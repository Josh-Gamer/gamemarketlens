# G17Y offline Auth0 contract

Native execution with Auth0 provider 1.56.0 is paused. The fixed verifier
rejects this version before opening a mirror or starting Terraform. The
original pins and results remain available for historical review.
[Dependency decision](../../../docs/project/dependency-security-repair.md#november-25-review-of-the-report-and-comparison-dependencies)

This root models one undeployed post-login Action. The historical verification
used Terraform 1.15.9 and six native mocked plan runs. Its original invocation
from the backend directory was

```text
.venv/Scripts/python.exe tools/verify_auth0_iac_contract.py
  --mode offline
  --terraform-executable <absolute-reviewed-terraform.exe>
  --provider-mirror <absolute-reviewed-packed-mirror>
  --scratch-root <absolute-new-empty-external-directory>
  --engine-sha256 <reviewed-executable-sha256>
  --provider-sha256 <reviewed-windows-provider-executable-sha256>
```

The mirror contains only the signed windows_amd64 and linux_amd64 provider ZIPs
under registry.terraform.io/auth0/auth0/. The SHA parameters identify extracted
executables, not ZIPs. Package authentication and native two-platform lock
generation belong to a separately authorized acquisition stage. The verifier
does not download or generate locks. Both platforms have package and lock
coverage; executable acceptance is Windows-only.

Before any Terraform/plugin starts, admission checks cover incoming authority
keys (including empty values), exact binary/ZIP/lock identities, complete G17W
artifact bytes rendered from the fixed G17U synthetic profile, path ownership,
and the exact reviewed HCL token streams and file inventory. The bounded lexer
preserves strings, skips only recognized comments, and balances blocks; any
different token stream is rejected, including additional execution entry points.
This deliberately admits one reviewed configuration, not arbitrary HCL.

The verifier requires an actual restricted Windows process token and Job,
then reads the official offline account's all-program outbound firewall rule
and enabled profiles. The outer official sandbox owns network/file enforcement
for the verifier and all descendants. A fixed read-only Windows policy query is
the only non-Terraform child. It neither changes policies nor accepts commands.
Full access, environment flags, fake credentials, invalid domains and Python
socket mocks are insufficient. Local plugin IPC must remain available.

Each command starts suspended, enters its own nested Windows Job, then resumes;
all descendants are terminated and reaped before the next command. Deadlines
are 30 seconds for version/fmt/policy, 180 for init/validate/schema and 300 for
filtered tests. Stdout caps are 16 MiB for schema and 1 MiB otherwise (policy
8 KiB); stderr is capped at 512 KiB. Failures are not retried. Raw diagnostic
files remain in the unique external scratch; public output contains only closed
check names and reviewed summary fields.

Only the fixed version, three-file fmt check, readonly-lock backend-disabled
init, validate, provider schema and filtered mock test commands execute. No
standalone plan, apply, destroy, import, refresh, console or state command is
permitted. The snapshot preserves the local module layout and uses a private
CLI configuration with a filesystem mirror and no direct fallback. Child HOME
and configuration paths are newly owned scratch directories.

The root has exactly five inputs; its local module receives the latter four.
The outputs reflect actual resource code and draft attributes. Native negative
runs target exact variable validations or the actual resource preconditions.
Fixed local-module test runs expose those preconditions without replacing the
module. Deploy/runtime/trigger, absent secrets/dependencies/bindings and all
other source mutations are also rejected by the Python owner before spawning.
Unknown profile keys are rejected before Terraform object conversion.

No real secret-exclusion proof, tenant readiness, deployment, binding, W3–W9,
BFF, database composition or release gate follows from this scaffold. See the
[acceptance record](../../../docs/auth0_iac_offline_scaffold_contract_acceptance.md)
for actual execution and delivery evidence.

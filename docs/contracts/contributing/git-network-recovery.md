# Git Network Recovery — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 329–525 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

#### Command-runner network proxy diagnosis and native-Git recovery

The Codex interactive terminal and Codex agent command execution are distinct
authority surfaces and may have different Process environments. When that
difference is observed, the absence of a proxy in the interactive terminal does
not prove that the agent child process has no proxy. Diagnose the actual
command-runner Process environment that executed the failing command. A working
browser, interactive terminal, or Windows system proxy also does not prove that
the native Git command runner has a working network path. Do not generalize an
observed difference into a claim that every Codex environment injects a proxy.

When a native Git remote command fails, perform the following read-only checks
before attributing the failure or attempting recovery:

1. Verify the configured remote URL and classify its actual scheme as HTTPS,
   SSH (including scp-like `git@host:path` and `ssh://` forms), `git://`, or a
   file/local remote before judging proxy or SSH-environment relevance.
2. Inspect only the allowlisted uppercase and lowercase HTTP, HTTPS, ALL, and NO
   proxy variables in the command-runner Process environment. When present, also
   inspect `GIT_HTTP_PROXY`, `GIT_HTTPS_PROXY`, `GIT_ALL_PROXY`,
   `GIT_PROXY_COMMAND`, `GIT_SSH`, `GIT_SSH_COMMAND`, and `GIT_SSH_VARIANT` as
   transport-affecting or potentially transport-affecting Process signals.
3. Inspect the same relevant names in the Windows Process, User, and Machine
   environment scopes.
4. Inspect Git configuration and its origin at system, global, and local scope
   for `http.proxy`, URL-scoped `http.<url>.proxy`, `remote.<name>.proxy`, and
   `core.gitProxy` without exposing credentials. Treat exit code 1 from a
   no-match query as `no matching configuration entries`, not as a Git failure.
5. Preserve and inspect the exact Git error path and any reported effective
   proxy, SSH, or transport endpoint.
6. Treat DNS resolution as a separate signal rather than a default root cause.
7. Check whether the error explicitly reports using a loopback or other proxy
   endpoint.

The presence of an environment variable is a clue, not proof that Git consumed
it for the failing command. The effective failing transport path is authority.
Attribute a failure only by combining the configured remote URL and scheme, the
allowlisted Process environment, Git configuration plus origin, the exact error,
any reported effective endpoint, and independent DNS evidence. For example,
`GIT_SSH_COMMAND` being set does not explain an HTTPS fetch without effective-path
evidence, and `HTTPS_PROXY` being set does not prove that an SSH remote used it.

Apply protocol-specific relevance before diagnosing or recovering:

- For an HTTPS remote, prioritize the uppercase and lowercase HTTP, HTTPS, ALL,
  and NO proxy variables, any observed Git-specific HTTP/HTTPS proxy signals,
  `http.proxy`, matching `http.<url>.proxy`, `remote.<name>.proxy`, and the exact
  error's reported endpoint. SSH variables are not automatically an HTTPS root
  cause.
- For an SSH remote, prioritize `GIT_SSH`, `GIT_SSH_COMMAND`,
  `GIT_SSH_VARIANT`, safe and necessary SSH configuration evidence, and the exact
  SSH/Git error. Generic HTTP proxy presence is not automatically relevant, and
  an HTTP proxy workaround must not be presented as an SSH repair.
- For a `git://` remote, prioritize `GIT_PROXY_COMMAND`, `core.gitProxy`, the
  exact remote scheme, and the exact error. Do not apply HTTPS proxy rules to
  this transport.
- For a file or local remote, do not attribute a failure to a network proxy
  merely because proxy variables exist in the Process environment.

Environment inspection must be allowlisted and credential-safe. Do not dump the
complete command environment with an unfiltered command such as
`Get-ChildItem Env:`. Report a proxy URL at most as `scheme://host:port`, removing
userinfo, username, password, query, and fragment. Report sensitive transport
variables as set or unset and, when safe, only an executable basename or redacted
argument classes. Do not echo a complete `GIT_SSH_COMMAND`, private-key filename
or path, username-specific path, private local executable path, credential,
token, bearer material, proxy password, or full private command.

If the Git error explicitly says it connected through a loopback or other proxy
endpoint, do not describe DNS as the direct cause without additional evidence.
A real remote address returned by DNS does not prove that the proxy path is
usable. Likewise, GitHub connector access does not prove that the native Git
command runner can reach GitHub, and connector-only evidence cannot replace a
native Git delivery requirement.

One Git remote failure does not authorize mutation of Windows User or Machine
proxy state, the Windows system proxy, Process-wide environment inherited by
unrelated commands, Git system/global/local proxy configuration, repository
configuration, Clash or Mihomo configuration, TUN, PAC, DNS, `NO_PROXY`,
`.codex/environments/environment.toml`, package scripts, or project runtime
configuration. A temporary diagnosis is not a reason to persist a repair. Never
record a machine-specific proxy endpoint, username, worktree path, or local port
as repository authority.

`GIT_SSH`, `GIT_SSH_COMMAND`, and `GIT_SSH_VARIANT` may affect SSH Git transport,
but their presence authorizes no mutation. Do not automatically unset or
overwrite them, select or read a private key, print a private key or private SSH
command, modify SSH configuration or `known_hosts`, bypass authentication or MFA,
or switch between HTTPS and SSH to evade a network restriction. If the current
environment prohibits SSH transport, stop rather than using a localhost tunnel
or changing sandbox policy. Likewise, evaluate `GIT_PROXY_COMMAND` and
`core.gitProxy` only in the relevant transport context; do not automatically
clear or execute an unknown proxy command, and do not print a command that may
contain a private path or secret. Record configuration origin read-only.

Use this recovery order:

1. First use a supported, network-authorized execution path explicitly provided
   by the current Codex or Environment configuration.
2. For an already approved native Git remote read or delivery action over HTTPS,
   the stable command-scoped recovery authority below may be used after an
   ordinary transport failure. It does not require a second task-specific user
   confirmation.
3. If no supported and authorized path exists, or command-scoped recovery fails,
   stop before merge or push. Report the exact required Git action and blocker,
   preserve all authority checks, do not substitute connector-only evidence,
   and do not claim delivery complete.

Stable recovery authority activates only when all of the following are true:

- the current slice already authorizes the exact native Git remote read or
  delivery action;
- the configured remote uses HTTPS and an ordinary attempt failed for a network
  or transport reason, not authentication, MFA, permission, ref, ancestry,
  non-fast-forward, or repository-integrity reasons;
- the allowlisted diagnosis above found no repository defect or corresponding
  persistent Windows or Git configuration defect that must instead be stopped
  and reported;
- the current platform does not prohibit outbound network access; and
- recovery remains limited to the already approved Git action.

For each affected task, rediscover candidates through one read-only
`Get-NetTCPConnection -State Listen` query. Restrict the result to loopback
listeners and inspect only address, port, owning process ID, and process basename.
Do not inspect process command lines, proxy configuration, credentials, or
unrelated listeners, and do not perform active port scanning. Only a clearly
recognizable user-controlled local proxy-core process may be a candidate. If no
such candidate exists, multiple candidates remain ambiguous, a candidate is not
loopback-only, or credentials would be required, stop.

Evaluate a deterministic, bounded candidate order and validate candidates one at
a time with the exact current remote and expected ref:
`git -c http.proxy=<sanitized-loopback-endpoint> ls-remote <configured-https-remote> <expected-ref>`.
The first successful exact read is the only endpoint authorized for that task;
stop after it succeeds. An endpoint that is merely present or that worked in an
earlier task has no authority. If every bounded candidate fails, stop. Never
record an endpoint, port, process ID, process basename, or availability result as
stable repository authority; the stable authority is this rediscovery and
validation procedure.

Apply the validated endpoint only through `git -c http.proxy=...` on the exact
required native Git `fetch`, `ls-remote` or equivalent direct read, `push`, and
post-action reconciliation commands for the current repository and slice. Never
apply it to npm, pip, a provider or live source, a browser, `curl`, another
repository, or any unrelated network command.

Do not guess a recovery endpoint, select one through port scanning, persist it in
the repository, expose proxy credentials in command output, or set a blanket
shell-wide proxy. A command-scoped Git recovery path must not be reused for a
provider or live-source request.

An HTTPS Git proxy recovery must be applied only to the exact authorized Git
remote command. Do not mutate the Process environment, set a shell-wide variable,
persist Git configuration, apply the path to npm, pip, a browser, or a provider,
or reuse it as a general network tunnel. Do not modify Windows Process, User, or
Machine environment; Windows or Git proxy configuration; repository settings;
Clash or Mihomo configuration; DNS, TUN, PAC, or `NO_PROXY`; the Codex
Environment; or the remote transport scheme. Do not apply an HTTPS proxy override
to an SSH or `git://` remote; use a supported network-authorized path or stop and
report the blocker.

After any successful command-scoped recovery, repeat the applicable delivery
authority checks: native fresh fetch, `FETCH_HEAD`, local `main`, fetched
`origin/main`, direct remote `main`, GitHub connector read-back,
commit/tree/parent, ahead/behind, push result, and post-push fresh read-back. Stop
if the recovered refs disagree. A previously failed remote command is neither a
passed gate nor authority evidence; it may be reported only as an excluded
environment incident.

Report evidenced conditions precisely and distinguish a repository defect, DNS
defect, Git configuration defect, persistent OS proxy defect, command-runner
Process proxy injection, transient remote or network failure, user-controlled
local proxy availability, and successful command-scoped recovery. When a
delivery used command-scoped recovery, its final report must state the
Process-scoped condition, that persistent scopes remained unchanged, the class
of Git command affected, and that recovery was command-scoped only. It must also
state that no repository, Windows, Git, Clash, DNS, or Environment persistence
occurred; native/direct/GitHub read-back was repeated; invalid failed attempts
were excluded; and no provider or live-source permission was implied. Avoid
unnecessary machine usernames, private paths, or endpoint details.

When an incident occurs, the report must distinguish the remote scheme, generic
Process proxy state, Git-specific transport-environment state, Git proxy
configuration state and origin, relevant SSH override state, DNS state, exact
failure class, evidenced effective endpoint or path, persistent scopes, recovery
class, and post-recovery authority status. Do not repeat a long transport
diagnosis for an ordinary successful slice. Never generalize one command's
environment, one browser or connector success, one DNS result, one prior Git
success, or one local endpoint into a permanent fact about Git, Codex, or Windows.

Command-scoped Git recovery authorizes only the transport path for already
approved Git delivery. It does not authorize provider or live-source access,
`.env` or credential access, dashboards, private artifacts, bypass of login,
MFA, repository permissions, platform security controls, or sandbox-policy
changes. If the current environment explicitly prohibits outbound network, do
not evade that prohibition through a localhost tunnel.

<!-- End of retained source segment. -->

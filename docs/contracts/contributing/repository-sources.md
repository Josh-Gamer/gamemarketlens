# Repository Sources — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 2057–2101 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Repository authority and Project Sources fallback

GitHub pushed `main` at an explicitly resolved commit SHA is the primary
repository authority.

At the start of repository work:

1. Resolve the target repository.
2. Fetch the remote.
3. Resolve the exact pushed `main` SHA or verify the user-supplied SHA.
4. Use repository files at that SHA as the source of truth.

ChatGPT Project Sources are optional cached context, intentionally pinned review
snapshots, and fallback references. They are not a manually maintained mirror
of the repository. Do not require the user to re-upload the same repository
documents after every push.

Refresh or upload Project Sources only when:

- the GitHub connector is unavailable or cannot access the repository;
- the repository or relevant file is not indexed or cannot be fetched;
- relevant content exists only locally and has not been pushed;
- relevant material is not stored in the repository;
- the user intentionally wants a pinned review snapshot;
- a material authority-document restructuring makes a pinned fallback useful.

When Project Sources conflict with files at the explicitly resolved GitHub SHA,
the GitHub SHA is authoritative for repository state. If GitHub access is
unavailable, state the limitation and identify conclusions based only on
uploaded Sources. Do not claim a full repository audit without repository
access.

After a pushed slice, do not add a default reminder asking the user to re-upload
README, AGENTS, PROJECT_HANDOFF, architecture, or the entire docs folder.
Instead, provide a concise next-conversation baseline containing:

- repository full name;
- final remote `main` SHA;
- material implementation SHA;
- optional track-specific files only when needed.

Mention Project Sources refresh only for one of the fallback or pinned-snapshot
conditions above. `PROJECT_HANDOFF.md` references this policy without
duplicating it.

<!-- End of retained source segment. -->

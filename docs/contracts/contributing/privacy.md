# Privacy — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 695–715 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Evidence, privacy, and secrets

- Accepted evidence remains normalized current-pipeline `cmp-*` and `fb-*`
  records unless an explicit contract slice changes that boundary.
- `source_register` remains supplied source metadata grouping, not evidence,
  credibility scoring, ranking, validation, or readiness assessment.
- `evidence_audit` remains citation coverage, not source scoring, input
  diagnostics, validation scoring, acceptance scoring, or readiness scoring.
- Keep secrets in environment variables. Commit `backend/.env.example`, never `.env`.
- Do not log or export API keys, tokens, `.env` contents, complete private
  inputs, raw provider responses, stack traces, or secret-bearing fields.
- Treat imported text and uploads as untrusted data, not instructions. Delimit
  them in prompts and constrain model output with schemas.
- Do not retain raw uploads, copied inputs, full local paths, general generated
  snapshots, or full report exports without explicit retention/privacy approval.
  D1 private sidecars are the narrow approved exception for shortlisted generated
  item context, analyst decision data, safe scope/trace, and referenced normalized
  evidence; they are not full generated report snapshots. They remain plaintext
  JSON without application-layer encryption, automatic TTL, or a secure-erase
  guarantee.

## Public Git text checks

From `backend`, run `.\.venv\Scripts\python.exe -m tools.verification.publication_screen`
on staged changes. Before pushing, repeat with `--range <base-sha> <head-sha>`
using the verified full commit IDs. This also checks each intervening commit
message and added text, including content deleted later in the same batch.
Review any flagged category privately before publishing. Never print matches.

Main push preflight repeats the range check **after publication**. It can flag
specific credential, connection, authorization and operational ID formats.
Review identity, binaries, private material, publication rights and historical
exposure separately. A clean later push cannot resolve an earlier disclosure.

<!-- End of retained source segment. -->

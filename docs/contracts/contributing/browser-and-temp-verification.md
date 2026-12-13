# Browser And Temp Verification — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1380–1613 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### FastAPI browser-smoke port selection

These rules govern agent-run Windows verification only; they do not define
product runtime defaults or repository configuration.

- Preflight the intended loopback port before starting FastAPI.
- Prefer `127.0.0.1:8011` for agent-run browser smoke rather than assuming
  port `8000` is available. If `8011` is unavailable, select another free
  loopback port.
- Report the actual backend port used for the smoke.
- Configure Vite for that backend through process-local environment variables.
  Do not change repository configuration solely to record or accommodate the
  temporary smoke port.

### Browser selection reference

The complete browser selection, current-profile, download and native-picker
rules are at the [front of this contract](browser-surfaces.md#browser-surfaces-for-windows-interactions).
Read them before browser verification or recovery.

### Extensionless offline browser fixtures

When browser or WebExtension acceptance requires an exact extensionless
loopback URL, do not serve that endpoint with an unmodified generic static-file
server such as `python -m http.server`. Its default MIME inference or directory
redirect can make Chrome download the fixture, append a trailing slash, or cache
the wrong navigation.

- Serve the exact path directly with `200`, no redirect, and
  `Content-Type: text/html; charset=utf-8`; any `Content-Disposition` must be
  `inline`, never `attachment`.
- Use a task-owned, loopback-only response handler and send a correct
  `Content-Length`. Prefer `Cache-Control: no-store` for ephemeral acceptance
  fixtures.
- Before opening Chrome, verify the raw response status, final response URI,
  MIME type, disposition, expected marker, and absence of a trailing-slash
  redirect.
- In real Chrome, verify that the first navigation renders a document instead
  of creating a download and that the address bar remains the exact required
  URL before exercising the extension. A command-line HTTP check alone is not
  browser acceptance.
- If an earlier invalid response has already poisoned Chrome's redirect or
  download cache, use a fresh task-owned loopback port or a single-use
  cache-busting bootstrap that restores the exact URL with `history.replaceState`
  after rendering. Do not clear unrelated browser data, and do not treat the
  bootstrap URL as the final accepted identity.

### Screenshot byte-format and native-PNG evidence

A screenshot filename, extension, requested format, returned MIME label, or tool
description is never sufficient evidence of its actual byte format. Inspect the
persisted signature before the image participates in visual review, stitching,
hashing, documentation, a commit, or handoff. A required PNG must have the exact
eight-byte PNG signature, a structurally valid first `IHDR` chunk, positive
expected dimensions, a bounded successful chunk/metadata inventory, and a
recorded SHA-256 digest. Treat a JPEG `FF D8 FF` signature or any other mismatch
as invalid regardless of a `.png` target name.

For required browser PNG evidence, prefer the same controlled tab's CDP
`Page.captureScreenshot` with `format: "png"`. Verify the persisted bytes rather
than trusting the request. Never rename a JPEG to `.png`, convert the unexpected
JPEG into the required PNG, retain the mismatched bytes as final evidence, or
pass them to a later image step. Keep a mismatch only long enough inside the
validated task-owned temporary root to classify it, then overwrite it through a
fresh native-PNG capture or remove it with that task root.

If the Windows compositor repeats, clips, or corrupts a large single-frame
capture, a bounded same-tab fallback may use native-PNG segmented captures with
explicit scroll or clip positions and device-pixel-ratio calibration. Verify
every segment before deterministic stitching, use no JPEG intermediate, restore
any transient emulation or page style, and verify the final PNG signature,
`IHDR`, exact expected dimensions, chunk/metadata inventory, visual continuity,
and SHA-256. Record that segmented capture and stitching were used; do not
misdescribe the result as one untouched CDP frame. Required screenshots are
captured only after the production tree is frozen and must pass privacy review
before repository delivery.

### Browser zoom, reflow, and responsive acceptance

For UI slices that change React layout, responsive behavior, or user
interactions, deterministic reflow and interaction evidence is a mandatory
acceptance gate. Exercise at least:

- a `320 CSS-pixel` viewport for WCAG-aligned reflow;
- the project's `390-pixel` mobile regression viewport;
- a `640-pixel` project-defined desktop zoom-pressure proxy;
- no page-level horizontal overflow, clipped content, overlapping controls, or
  loss of information or functionality;
- keyboard behavior, focus behavior and focus return, dialogs, validation and
  error states, and critical end-to-end interaction flows; and
- a clean browser console and expected network behavior.

Record the actual viewport widths used. `320 CSS px` is a reflow-check width,
not real browser zoom. `390 px` is the retained mobile regression viewport.
`640 px` is a project-defined desktop zoom-pressure proxy; it is neither a WCAG
substitute nor proof that real Chrome page zoom was set to `200%`. Do not bind
this stable rule to a viewport height, device model, or specific Chrome profile.

**Batch by layout impact.** Pure backend or documentation work with no rendered
layout/interaction change does not create a product UI acceptance gate. For a
local UI change, cover its affected states, keyboard/focus and deterministic
320/390/640 reflow. Shared layout changes require representative affected pages;
the real-zoom triggers below and explicit Goal criteria still apply.

Plan one batch of 100% checks and one batch of required 200% checks on the same
approved tab/origin where possible. An explicit user confirmation remains valid
within that unchanged browser zoom context; do not request it again merely
because a slice, language or same-origin route changed. Record the context and
recheck affected final layouts after edits. A changed tab/origin/zoom context or
uncertain state needs fresh evidence. Reuse unchanged layout results with their
exact scope; do not call old screenshots acceptance of a new layout.

The acceptance objective remains `200%` text enlargement without loss of content
or functionality. Real browser page zoom at `200%` is a conditional
real-browser acceptance requirement and MUST be performed when a slice changes
any of the following:

- the global typography system;
- global font size, line height, or text scaling;
- global layout scaling;
- major responsive breakpoints;
- fixed or sticky navigation or toolbars;
- complex modal or dialog layout;
- tag or portfolio Release readiness acceptance;
- an area with existing evidence of a browser-zoom problem; or
- acceptance criteria that explicitly require real browser zoom.

For other UI slices, real `200%` verification remains recommended. Reports MUST
distinguish user-performed manual zoom setting and browser-chrome confirmation,
agent-automated real-zoom verification, agent-performed in-page acceptance under
a user-established zoom state, and a state that was not independently verified.

**User-assisted real Chrome 200% verification.** When real Chrome `200%` is a
mandatory gate, first determine whether the available automation can both:

1. set actual Chrome page zoom to exactly `200%`; and
2. independently observe browser chrome or another authoritative browser
   indication that proves the exact `200%` state.

Only when both capabilities are available may the coding agent report
agent-automated real-zoom verification. If either capability is unavailable, do
not perform a meaningless proxy attempt. Before entering real-zoom in-page
acceptance, pause and ask the user to set Chrome page zoom to `200%` only on the
current approved test page, visibly confirm that exact value in the browser UI,
and reply explicitly when complete. Wait for that reply; this request is not
background work or an asynchronous promise, and the mandatory gate may not
continue before confirmation.

After user confirmation, the coding agent may continue under that
user-established zoom state and inspect reflow, horizontal overflow, clipping,
overlapping controls, keyboard behavior, focus and focus return, dialogs,
critical interactions, console output, and network behavior. Report the split
accurately, for example:

```text
Real Chrome page zoom was set to 200% by the user and visibly confirmed in the
browser UI. The coding agent then performed the required in-page interaction,
focus, reflow, console, and network acceptance under that user-established zoom
state.
```

If the user cannot or does not confirm the manual setting, the real-zoom gate is
not completed. When that gate is mandatory, stop; do not downgrade it to a pass,
substitute the `640 px` proxy or any other evidence, or fabricate an automated
attempt.

`devicePixelRatio`, CSS viewport measurements, the `640 px` proxy, Device
Toolbar, CSS zoom, font-size overrides, screenshot scaling, image enlargement,
and content emulation are supporting evidence only and cannot independently
prove real Chrome `200%`. If a device-pixel-ratio change is recorded, state
explicitly that it is not the sole proof.

Operate only the approved test page. Do not change zoom on unrelated tabs or
windows, close the user's existing windows, or inspect or manipulate unrelated
private browser state. After the user establishes the zoom state, do not reset or
change it. The user decides whether to restore zoom after acceptance unless the
user explicitly authorizes the coding agent to do so.

When real zoom is not mandatory and cannot be independently established, the
automation surface's inability to observe browser chrome is not itself a blocker
when every mandatory deterministic gate is complete. Use or minimally adapt this
limitation without changing its meaning:

```text
Real Chrome 200% zoom was not independently verified because the available
automation surface could not observe browser chrome. Deterministic reflow,
keyboard, focus, interaction, console, and network acceptance were completed
instead.
```

Never describe "not independently verified" as passed. Viewport resizing,
Device Toolbar, CSS viewport emulation, the `640 px` proxy, CSS font-size
overrides, screenshot scaling, image enlargement, and browser screenshot
comparison without an independently established zoom state may support reflow,
layout-pressure, or visual evidence, but they are not proof that real browser
page zoom was set to `200%`.

Report mandatory deterministic reflow acceptance separately from conditional or
mandatory real-zoom status. Do not fabricate a failed attempt merely because
browser chrome is unobservable, or repeat a known-meaningless automation step
only to demonstrate that expected limitation. Do not present a viewport proxy,
CSS emulation, screenshot scaling, or device-pixel-ratio change as
browser-chrome evidence. Real-zoom status never overrides a failed mandatory
reflow, keyboard, focus, dialog, or functional gate; any such mandatory failure
remains a blocker.

### External pytest and mypy directories

For backend work, complete the [worktree interpreter checks](python-authority.md)
and [child isolation](verification-failures.md#bounded-execution-and-evidence-preserving-failure-handling)
before running either tool. Establish the external temp boundary as follows.

1. Resolve the candidate parent dynamically from `[IO.Path]::GetTempPath()`.
2. Resolve it to an absolute local path and prove that it is outside this
   repository and every Git worktree path reported by native Git.
3. Create a fresh GUID-scoped slice root. Never reuse a prior slice, attempt, or
   failed basetemp.
4. Under that root, perform a UTF-8-without-BOM probe write, exact read-back,
   probe-file deletion, and child-directory create/delete cleanup probe.
5. Do not change ACLs or ownership and do not inspect, take ownership of, or
   delete an inaccessible fixed temp path.
6. Give focused pytest, clean full pytest, hostile-environment full pytest, and
   mypy distinct fresh children of the verified root.
7. After the gates, apply the general proportional cleanup rule. If cleanup is
   necessary and allowed, recheck the resolved location and recursively delete
   only that exact slice-owned root. Otherwise retain it and record the omission
   or user waiver. A blocked or omitted nonessential cleanup is not itself a
   verification failure; do not claim that retained artifacts were removed.

Do not record the dynamically resolved machine path in public documentation.
Assign the verified unique children to `$FocusedBaseTemp`, `$FullBaseTemp`,
`$HostileBaseTemp`, and `$MypyCache`, then run:

```powershell
& $Python -m pytest <focused-paths> --basetemp $FocusedBaseTemp
& $Python -m mypy src tests --cache-dir $MypyCache
& $Python -m pytest --basetemp $FullBaseTemp
& $Python -m pytest --basetemp $HostileBaseTemp
```

The hostile command owns only checked-in synthetic non-secret values for the
[seven provider variables](verification-selection.md#tests-and-quality-gates),
removes them in a `finally` block, and must pass
without a network/OpenAI guard trigger. Do not reuse another slice's pytest
basetemp or mypy cache directory.

If widened execution is unavailable, stop, report an environment blocker, and
do not claim verification passed or invent a sandbox failure that was not run.
If a command fails in the approved widened context, treat it as a real
verification failure unless its output clearly proves another environment
problem.

<!-- End of retained source segment. -->

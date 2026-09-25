# Browser Surfaces — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 65–117 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### Browser surfaces for Windows interactions

- Use the built-in browser for ordinary browser verification.
- When a task depends on Chrome-owned state or Chrome-specific behavior—such as
  the user's current Chrome tabs, an existing signed-in Chrome session, an
  extension, Chrome download UI, or a Chrome-only reproduction—prefer the
  `chrome:control-chrome` dedicated skill as the primary control surface when it
  is available. Similar recovery and retry work should return to that dedicated
  surface instead of silently switching to a generic browser controller.
- Use the current connected Chrome profile for approved task-owned tabs by
  default. A new profile is required only when the user or an applicable explicit
  isolation contract requires it; profile creation is not a routine prerequisite.
- This Chrome preference grants no permission to read or reuse cookies, browser
  history, `localStorage`, or unrelated profile state. Honor the task's exact
  isolation contract; when it requires fresh state, use a fresh agent-owned tab
  and task-owned origin and preserve unrelated user tabs and windows.
- Use the connected Chrome integration as the default for agent-run real local-
  file upload and other Chrome-specific interaction.
- `filechooser.setFiles(...)` requires narrow authorization for the exact
  fixtures used; keep authorized file transfers localhost-only.
- A Chrome-extension upload proves a real browser upload, but it does not prove
  interaction with the native Windows file-picker dialog.
- Use user-assisted native Windows picker interaction only when acceptance
  criteria explicitly require the native dialog itself and user participation is
  authorized. Use fully automated native picker interaction only when the same
  acceptance requirement applies and safe automation is available.
- Inability to automate the native picker does not invalidate an otherwise
  successful Chrome-integration upload smoke. Report native picker status
  separately and accurately.
- Report actual download verification according to what was checked; do not
  imply native Save As dialog coverage unless that dialog was exercised.
- When acceptance requires proof that a browser download reached the filesystem,
  resolve the effective Windows Downloads Known Folder first. Use the Windows
  Known Folder contract for `FOLDERID_Downloads`
  (`{374DE290-123F-4565-9164-39C4925E467B}`), or an equivalent Windows Shell
  mapping when the direct API is unavailable; expand the resolved value and
  validate the resulting absolute directory. Never assume that the effective
  directory is `%USERPROFILE%\Downloads`, because the user may have redirected
  it. An explicitly exercised Save As destination is the only task-scoped
  replacement for that known-folder lookup.
- Snapshot the resolved destination before the action, correlate only newly
  created files with the expected filename and any browser collision suffix,
  and verify the required byte count and SHA-256 or exact expected bytes. Chrome
  download history, a visible download bubble, an automation download event, or
  a click alone is corroborating evidence, not a substitute for disk read-back
  when filesystem completion is mandatory. If the effective destination cannot
  be resolved or read, report the download gate as incomplete rather than
  checking a guessed directory.
- Preserve existing user browser windows, tabs, profiles, and session state.
  Close separate test windows and safely stop task-owned temporary processes
  after the smoke. Nonessential artifact-directory cleanup follows the general
  proportional cleanup rule; retained artifacts must be reported.

<!-- End of retained source segment. -->

# Reading and managing reports

Status: current workflow guide. Hosted access is controlled; public registration and research remain closed at the last recorded observation. A visible implementation is not permission to start a live run. [Source support](../product/source-support.md) describes each family's actual evidence.

1. Open **Research** and enter an English, Simplified Chinese or Traditional Chinese game name in the single search box, regardless of interface language. Search uses normalized names, bounded source queries and a reviewed multilingual alias catalog tied to exact provider IDs. Catalog coverage is finite; an empty result does not prove the game is absent. Search does not call AI or translate guessed titles. The form asks only for a game name; if no suitable result appears, try its full name or a known alias. Explicitly select the intended identity. Check edition/platform and any required source binding rather than accepting a similar title. Selection focuses and scrolls to preparation; other results collapse into an expandable group. An unavailable result explains its research restriction beside the selection control. The preparation view separates requested sources, saved-report space and the single Generate action.
2. With an authorized profile, use the single **Generate report** entry. Requested sources are intent; acquired/missing/excluded describe actual collection. Successful generation scrolls to and focuses the new report title once, after any confirmation dialog closes. This also applies to same-scope children and Steam-supplement roots. Later image loading, interface-language changes and ordinary session checks do not restart that focus transition.
3. Read the Report with Evidence and limitations. Facts, cited analysis and recommendations are different. A limited or partial result should make absent coverage visible.
4. Distinguish the current response from a confirmed saved record. Only confirmed persistence supports the Saved claim. **Library** lists the owner's recent reports and reopens immutable originals. Its thumbnails prefer a permitted game cover, then artwork, then a missing-image icon. Saved images load progressively within the current browser session; opening a report prioritizes its main image and cancels unsent Library images. Existing reports need no regeneration. Reopening or refreshing Library reads existing permitted images only; image failure does not prevent opening a report. A recoverable failure offers a local **Retry artwork reading** control, which disappears after success. Confirmed absence, ended display permission and report-version changes have distinct explanations; a generic 404 is not treated as permanent absence. Local library filtering and Evidence filters make no new research request; citation controls open an evidence drawer and return focus when closed.
5. For a saved joint report, choose **Download PDF** for its GameMarketLens research edition. **Advanced downloads · Canonical originals** retains exact JSON/Markdown. Other report families retain their original downloads; PDF is currently joint-only. A download request/acknowledgement is not independent proof that the file reached disk.
6. Regenerate only the exact saved scope through explicit reauthorization. A child has a new generation and immutable parent/root linkage; changed inputs require a new root.
7. Ordinary accounts default to five shared active root/child slots across supported families; the eight designated [test accounts](../project/test-account-product-policy.md) have unlimited saved-report capacity. In **Library**, **Manage saved reports** shows Delete beside each Open action; **Done managing** hides those actions. Deleting still requires confirmation of the named report; cancellation returns focus and success refreshes capacity. From **Research**, Manage opens Library. There is no automatic eviction. Deletion semantics retain tombstone/cost/audit duties and do not promise secure erase or full account closure.

## Library and reading pages

Library retains its introduction, saved count, refresh and management controls.
Opening a specific report shows a single **Return to report library** action
above the report; it does not repeat the Library introduction or a second
**Back to research** action. The global Research navigation remains available.
An empty Library offers **Start research**. A failed saved-report read still
shows its own explanation and read-only retry.

Library saved/generated dates follow the browser's system time zone and selected
interface language, with a visible UTC offset. Expanded dates include seconds;
the date tooltip and machine-readable timestamp preserve the exact stored UTC
value. Changing this display does not change sorting, evidence dates, PDF dates,
daily quota resets or server deadlines. Report-body and source-collection instants
use explicit UTC with seconds; reader-facing PDF dates use UTC with minutes.
Date-only source values keep their original date without inventing a time zone.
Exact source records, saved notes and canonical downloads retain their original
precision; display formatting does not rewrite evidence or its hashes.

A source comment already in the chosen report language is shown exactly as saved,
without an AI-translation label or a duplicate original disclosure. New translations
exclude such comments from model input. This requires explicit saved language
metadata; unknown language and Simplified/Traditional conversion retain the
translation path. Earlier revisions and canonical evidence are not rewritten.

## Loading and connection states

The report entrance accepts one active request per account and at most three
new starts per rolling minute, within the unchanged shared ten-start limit.
A busy-account or frequent-submission message applies to that account's new
request; saved reports remain readable. Existing request status/replay does not
start another report or consume another entrance allowance. Accepted starts
that later fail still count for that minute. This service protection is separate
from saved-report capacity, daily product policy and the model execution queue.
See [entrance fairness](../project/generation-entry-fairness.md) for its bounded
single-worker implementation and acceptance.

A local loading card describes the actual operation while keeping the public
navigation, title and footer. Short pages fill the viewport; the footer follows
long content without covering it. Saved reports, Evidence and strategic figures
remain readable during an ordinary same-account check, with dependent actions
temporarily disabled. Account-security controls retain their stricter hidden
state. A changed or invalid identity clears private content.

If Library refresh loses the network or times out, previously verified rows stay
visible with an explicit stale-list notice and **Refresh**. This does not confirm
current capacity or renew access. Invalid data and loss of authorization are not
treated as safe refresh failures. Loading, language, research and PDF messages keep
their own meanings. A timeout is not proof that dispatched work stopped, and no
status display automatically retries research or translation.

On the admitted SC21 product-coordinator profile, interrupted requests retain an
opaque request reference in this browser tab. Reload and **Retry status read**
only read that request; they do not repeat generation. Automatic status reads
pause after a failure or a finite observation budget. A completed request links
to its saved result; a partial request identifies missing required stages and
opens the available saved report. Opening a recovered new-research result in the
same tab also permits its one original, still-authorized Web-image attempt if
none has been dispatched. This does not create an image allowance: the server
still enforces the report, owner, original, permissions and finite claim. Saved
Library opens, translation results, remounts and image retries only read saved
bytes. Image absence never reruns the research. A verified status clears the same request's
earlier connection or pending notice; unresolved and unrelated failures remain
visible. Dismissing a terminal notice only clears this tab's notice. A new
explicit research submission after reload is a new request.

Full success requires the enabled research, strategic review and language stages
to validate, save and reopen. A saved original alone does not mean full success.
Daily report, attempt and cost refusals explain which rule applies and display
the server's reset time with a timezone. Unconfigured admission has no invented
reset time. Existing reports, Evidence and PDFs remain independently readable.
Long-term account exemptions do not remove shared capacity or platform budgets.
[Product coordination evidence](../project/daily-product-admission.md) and the
runtime baseline distinguish implementation from hosted schema adoption.

Saved-image recovery only rereads the current owner's existing, version-bound
bytes. It cannot fetch replacement images, reset a claim or extend display
permission. Valid images can remain during ordinary same-account checking;
account changes, lost permission and display expiry clear private image URLs.
Only the affected image region shows its reading failure; the report, Evidence
and permitted PDF operation retain independent states. See
[saved-image recovery](../project/saved-image-read-recovery.md) for acceptance
and the separately adopted database capability.

Saved strategic analysis loads automatically into the report and Evidence; there
is no separate strategic creation form or saved-status confirmation step.
Choose **Download PDF** directly after normal loading. A report with no saved
analysis exports its original content; an existing analysis is bound to its saved
version. Only a failed or timed-out read shows a local explanation and read-only
**Retry** beside the affected report, Evidence or export area. Recovery removes
that message without starting research or a model call. The
[implementation and bounded verification](../project/report-owned-strategy-reading.md)
retain the exact behavior and limits.

## Private research access

The private profile admits explicitly authorized existing accounts. Search any
game through IGDB and Wikidata, then confirm the intended identity and available
sources. The native-source profile also accepts a verified Wikidata result or an
exact Steam AppID/store link through **Verify a game by source ID**. It verifies
the source record against the entered game name before preparing research.
There is no user-access deadline, cumulative generation limit or
application monetary total limit. Ordinary accounts default to five saved reports;
the eight designated test accounts are exempt from all current and future
public-account product limits, including report capacity. Reports remain until
manual deletion. Provider allowances, per-operation service limits and current
session/account checks still apply. Public self-registration remains disabled.

An auxiliary ID conflict or ordinary provider credential, quota or network failure
excludes that source with an explanation. Other authorized substantive evidence
can produce a partial report. An uncertain main identity, invalid account/session,
no substantive evidence or exhausted applicable saved-report capacity still
prevents generation.
A verified Wikidata-only identity can support a report under the native-source
profile when substantive evidence is available. **Add a missing source** inspects
an exact OpenCritic game ID or ITAD game UUID. Read the linked record and confirm
that it describes the selected game; a conflicting verified ID cannot be
overridden. Finish or cancel this review before generating. No report is generated
by inspecting or confirming a source.

Steam links are reviewed in **View Steam identity**. An already-linked AppID
needs no duplicate verification; another ID requires an explicit relationship
review and cannot overwrite a conflicting verified ID. You can normally generate
to try automatic store-page reading. **Need help reading the Steam page?** keeps
the optional extension instructions collapsed. An actual page-access decision
offers those steps, while successfully collected Store content hides the
redundant supplement entry. A game name alone cannot establish whether a page
will require an age check.

For a verified edition or bundle, preparation retains the selected version and
labels any separately verified base-game evidence. **Review purchase options**
reads the linked Steam app page; a Steam app, package or bundle URL identifies a
candidate, not proof. Review its listed contents and confirm the intended product.
Only complete, unambiguous contents belonging to the base game and its own add-ons
can be confirmed. Finish or cancel the review before generating. Confirmation
does not buy anything or generate a report. Generation collects a fresh dated
price observation; missing prices remain visible. The report separates these
purchase products from base-game price comparisons and does not promise checkout
eligibility or the same price in another region.

Retired legacy generation screens do not reopen. See the
[private-access record](../project/activated-feature-access.md) and
[native-entry acceptance](../project/research-experience-backlog.md#item19--native-entry-and-independent-collection)
for implementation; the [runtime baseline](../project/runtime-baseline.md) owns
actual security-profile adoption. The older trial/SC3 entry retains its IGDB gate
until the native profile is adopted.

The compatible A-only trial profile retains its original 24-hour and
end-plus-seven-day behavior when explicitly configured. Its
[historical record](../project/a-only-research-trial.md) does not impose those
deadlines on private members.

## Interface preferences

Choose English, 简体中文 or 繁體中文 in the header, or in Menu on a narrow screen.
The first visit follows the browser's first preferred language: explicit Hans
selects Simplified Chinese; Hant/TW/HK/MO selects Traditional Chinese; other Chinese
preferences select Simplified, and other languages select English. Manual choices
are remembered. Traditional uses regional TW glyphs; both Chinese interfaces use
actual400/500/600/700 weights for body, controls, section and page headings.
Theme offers Light, Dark and Follow system; only Follow system follows subsequent
OS changes. These preferences preserve the current route, draft, selected game and
report view without starting new research. GameMarketLens remains the English
brand. Interface changes do not translate a saved report. Evidence originals and
canonical exports retain their original language; the PDF remains a light research
edition. Structured price displays use two decimals, while original supplier
precision stays in canonical JSON.

## Report language

Before generating a private joint report, choose its first display language:
English, Simplified Chinese or Traditional Chinese. The default follows the
interface until you choose explicitly. Generate saves the original first, then
the server starts the selected language with its own queue and cost admission.
After root model dispatch, an observed browser disconnect does not cancel this
bounded continuation while the server process remains alive. Open Library to
read the saved result and language status. A language failure keeps the original;
reopening does not dispatch or retry translation. Process-restart recovery is not
guaranteed by this mechanism.

The saved report's **Report language** controls switch between existing versions
without calling the model. **Add language version** translates only saved permitted
text. A complete original with recorded language provenance is reused directly;
mixed or unknown-language originals are not relabelled as complete English.
**Retry translation** handles known failure or partial coverage.
**Saved translations and retranslation** contains earlier revisions and the
explicit **Retranslate this language** action. A successful new revision becomes
current; failed, incomplete or unknown attempts preserve earlier complete text.
An unknown outcome offers a status check. Once the SC18 finite-risk profile is
separately adopted, a server-verified expired isolation can offer **Start a new
translation** while the previous unknown cost remains reserved. This explicit
new task still passes shared budget and queue checks; nothing retries automatically.
Older profiles keep their existing restriction. Other saved languages remain
readable while a translation is running. See [finite admission](../project/finite-model-risk-admission.md).

All language versions and revisions belong to the same research and use one report
slot. They do not recollect sources or update the research date. A selected saved
revision is retained in the report link and used for PDF export.
**Read original text** opens
the exact original beside a web translation. AI translation labels and source
citations remain. New translations include all retained critic excerpts shown in
PDF, including entries outside the selected high/low summary. Text without
model-use permission stays untranslated. Older saved translations that omitted
reader excerpts show partial coverage and its reason; opening them never silently
replaces their saved text or starts another call. Application-owned IGDB
field labels (such as game type, game modes and player perspectives) use the
report language when the saved statement exactly matches the retained source
projection. Source values keep their original wording; the original statement
remains available, and these fixed labels are not presented as AI translation.
A translation does not add evidence or remove an insufficient-evidence status.
Reopening, exporting and changing interface language never call the model.
Same-scope children keep the parent's initial language; adding a language to an
existing report does not create a child or another research report.

This feature requires the separately admitted translation profile and finite model
policy. The [implementation and acceptance record](../project/report-language-translations.md)
and [runtime baseline](../project/runtime-baseline.md) distinguish implemented
behavior from current production adoption.

## Joint evidence notes

**Evidence available** means a chapter has supporting material, not that every
source or conclusion was independently verified. **Evidence limits and checks**
starts collapsed; expand it for sample counts, limits and the original saved note.
Player and critic explanations retain their distinct sampling and score meanings.
[Readable note presentation](../project/reader-evidence-notes.md) preserves the
canonical originals and does not perform new research.

The final two joint chapters can remain **Insufficient evidence for game/market conclusions** while containing useful saved limits or pending checks. Read those notes in the chapter and Evidence view. They distinguish retained versus cited samples, missing streams, source scope, unknown score denominators and supplier observation time from retrieval. A dated quote is not a current checkout guarantee; high/low critic scores are not positive/negative player sentiment.

Pending checks are questions tied to saved gaps, not completed research or automatic new requests. Reopening an older report shows its original notes and canonical JSON/Markdown; it does not generate new analysis. [The bounded correction record](../project/r4-joint-evidence-utility.md) explains the preserved limits.

## GameMarketLens PDF

Reopen a confirmed saved current joint report before exporting. Full and partial
coverage both support PDF. Missing sources, insufficient evidence and absent game
images do not disable export. The complete no-image edition retains every chapter.
Wikidata/Steam canonical reports can use separately admitted IGDB artwork when
their saved scope includes a verified official IGDB association and no recorded
IGDB identity conflict. Native IDs alone grant no image access. Without that
association or a current image allowance, the complete no-image edition remains
available. See [native artwork and its acceptance limits](../project/native-report-artwork.md).
PDF includes an executive brief, fourteen chapters, complete saved limitations and
linked source/fact/claim references. It is a derived publication, not a refreshed research result. Export
creates no new model research, report slot, generation or fee operation. Original
research time, PDF export time and template/font versions are separate facts.
PDF filenames include the game title, actual report language and original UTC
generation date. Internal report IDs remain inside the report. PDF exports the
selected saved language and revision. The unchanged original remains available
when a complete target-language version does not exist; its excerpts retain their
actual source languages. Changing interface language alone does not translate it.
PDF v21 uses translated body text with exact originals in a rear appendix. Each translated passage links
to its original, which links back to every body occurrence, including retained
critic excerpts outside the selected summary. A missing permitted translation
is disclosed as partial coverage, not a complete translated edition. Original
notes and attribution remain inspectable. Times use YYYY-MM-DD HH:MM UTC;
date-only source values stay dates. The missing-personal-author explanation
appears once at the critic introduction. It retains v11's
[readable IGDB release rows](../project/readable-igdb-dates.md), including each
row's own platform and conditions. It preserves v10's date-local Wikidata
observations and v9's player/critic notes. Exact originals remain in the evidence appendix. The web
reader also offers a collapsed original date statement; unknown conditions and
unverified references remain explicit. It retains v8 screenshot handling and renders every admitted screenshot within the existing three-image budget, preferring one hero
and two distinct screenshots when available. Valid cached images are reused;
export does not force a new collection. [Download and screenshot acceptance](../project/report-export-filenames-screenshots.md)
records the bounded checks. The v7 cover finding actions retain their body-reading destinations;
C/F/S citations still open their claim/fact/source evidence, and contents entries
open chapters. Metadata uses measured columns and a bounded preview, with full
values linked in Game profile. Source-listed platforms do not independently
verify release availability. [The PDF record](../project/reader-facing-research-pdf.md)
separates v6 acceptance from the required v7 original/native checks.

For an older original without a recorded report language or a saved language
version, the primary action is **Download original PDF** after automatic saved
state validation. It preserves original content and any saved strategic analysis;
it does not invent a translation or require a separate confirmation step. A
failed status read keeps export blocked with the affected area's read-only retry.

The server checks ownership/session before rendering and again before returning
the file. The private response uses no-store. Wait while preparation is
in progress; a busy/limit failure requires an explicit later attempt. Logging out
cancels pending work and clears undelivered browser objects. Files already saved
to your device remain there. The UI says download requested; check the browser's
download list for the actual saved file.

IGDB image embedding in PDF is an author-approved purpose. Actual acquisition
still requires the exact admitted game, owner, original and active presentation
scope. Without active admission, the branded no-image edition is available without
looking up keys or contacting IGDB. Opening a confirmed saved report automatically
reads its existing permitted artwork; it cannot consume an unused acquisition
allowance. Only the newly generated report's initial artwork path may acquire
images under its original admission. After a recoverable saved-image failure,
**Retry artwork reading** rereads saved bytes only; it cannot renew permission or
fetch replacement images. Language/theme changes do not fetch images.
PDF keeps its own independently admitted preparation. Each allowance is consumed
before acquisition and is not replenished by failure, cache loss or restarting.
Image failure does not refresh facts, change coverage or bypass authorization.
[Automatic image behavior](../project/security-contract-visual-automation.md)
and [private persistence](../project/durable-saved-report-visual-cache.md) explain
separate acquisition/display windows. An explicitly adopted v2 private cache
survives deployments and fresh same-owner sessions until its fixed display cutoff.
Web and PDF retain separate permissions. Expiry denies release; report deletion
or explicit closure also removes the active cached bytes. Backups/downloads are
independent, and production adoption is recorded separately.
For private members, an admitted first acquisition establishes a one-hour
acquisition window and a thirty-day display/cache window, with separate Web and
PDF preparations. A saved-only read cannot create that grant. Reopening never
resets those allowances or reopens an
older closed grant. Images can expire while the report remains available until
manual deletion; the no-image PDF remains available.

[PDF implementation](../project/gamemarketlens-research-pdf.md) and
[standard image wiring/acceptance](../project/saved-report-visual-live-acceptance.md)
retain earlier bounded evidence.

## Optional Steam page supplement

The C17 flow separates Steam identity from optional Store-page content. **Review Steam identity** shows the current AppID and matching source. If a Steam identity is missing, enter an exact AppID or store link, inspect the returned record and explicitly confirm that it describes the selected game. Confirmation re-reads that record and saves a new selection revision. **Verify another Steam link** opens the same review for an existing binding; conflicting verified IDs are not silently replaced. The former **Find Steam candidates** action only redisplayed an existing mapping and has been removed.

Identity matching does not prove Store content was acquired. **Add page content through the extension** starts collapsed, even after expanding the outer Steam section. In private joint research, an actual Store age check pauses before any model call or saved report: choose extension steps, continue with available sources, or cancel. Continue starts a fresh authorized attempt; unavailable Store content stays explicit while Steam Reviews remain a separate stream. During an active supplement handoff, finish or cancel it before using the main Generate action. Open the **English Steam product page** before Check or Send, even when the GameMarketLens interface is Chinese. Check readiness/Send is explicit; complete an age form manually. Login, verification, errors and wrong-game pages are separate outcomes. Never supply cookies, account/payment state or credentials.

For a first local extension target, use **Advanced: local development**, enable local targets and select the exact address before Check/Send. The formal package and the offline acceptance package have separate permissions and content boundaries. See the [extension workspace](../../webextension/README.md). GameMarketLens received means acknowledgement; Generate with supplement and confirmed Save are separate actions.

## Login, account access and errors

The header login status opens an account menu. **Sign in** from that menu or
Account visits **/login** and continues to the existing secure identity page
with one deliberate click. Opening **/login** directly does not start a request
until Sign in is clicked. A failed attempt requires an explicit status check
and new action; browser Back/Forward does not replay it. The application never
collects a password. Login-domain adoption and existing account bindings keep
their separate migration acceptance.

Use **Forgot password?** on the secure identity page to reset a password.
Complete the email/code and new-password steps yourself. The success page's
**Return to sign in** button opens GameMarketLens **/login**; it does not mean
you are already signed in. Continue through the normal sign-in action.
The [brand/reset-return record](../project/auth0-brand-reset-return.md) distinguishes
adopted configuration, language previews and real flow acceptance.

A callback may explain that the password safety check could not finish. This
does not mean the password is wrong or must be reset: return to login and try
later. If a verified missing password-update record was not accepted, the page
explains that separate condition and suggests Forgot password only if it persists;
contact the administrator if a reset has already been completed and login still
fails. These pages follow the browser language preference, and their **Return to
sign in** action opens /login without replaying the failed callback. Existing
sessions and saved reports are not erased by this error page. See
[callback recovery](../project/callback-password-recovery.md).

For a new account prepared by the author, complete email verification and use
**Activate a prepared account** in **Registration, verification & account help**
on Account after the author arranges activation. Later visits use ordinary
**Sign in**. Activation does not grant research qualification or open public
registration; server-side eligibility checks still apply.

**Account** shows the current login once, with timestamps in the viewing device's
time zone and explicit offsets. Original UTC timestamps remain in the time
elements' diagnostic titles. Technical IDs stay in collapsed **Technical details**;
there is no manual credential-replacement control. The main **Account** navigation
opens account management. The account page and expanded status menu show the
current account's verified email when available; the header button retains its
stable-width status label. Long emails wrap, and a short viewport lets the menu
scroll internally. Checking, logout and account changes hide stale identity.
**Sign out** remains the status menu's only action.

Preparation and saved-report capacity use the current server product policy.
Ordinary accounts retain the five-report limit; designated exempt test accounts
see their saved count without a storage limit. Supplier/service limits still
apply. Unconfirmed capacity is labelled unknown, without assuming an exemption.
**Sign out** ends this browser's GameMarketLens
login after confirmation; saved reports and downloads remain. The next sign-in
may not require entering a password again.
**Other login management** is folded by default. Records load only on request
and omit the current login already shown above. Missing browser/OS families are
not displayed or inferred. Ending another login and signing out everywhere have
distinct confirmations; the latter includes this browser. Sensitive actions
retain their existing reauthentication.
The [item27 record](../project/account-login-experience.md) distinguishes
implementation from completed browser and hosted acceptance.

Ordinary background checks may temporarily hide private content while retaining same-epoch layout. Hard invalidation clears private state. Sign in and Retry are explicit; failed authentication does not replay a research operation. Sensitive confirmation can preserve the ordinary session while requiring fresh purpose-bound authentication. The [runtime baseline](../project/runtime-baseline.md) owns adopted timing and error facts.

If an optional pending-session-confirmation read fails, its local notice explains
a security rejection, rate limit, service failure, timeout, connection failure or
unverifiable response. **Retry confirmation check** only rereads that status.
It does not end a login or start research. Successful recovery removes the notice;
a successful ordinary login check alone does not hide the unresolved read error.
A real expired or revoked login still follows the normal sign-in flow.

## Model execution messages

Saved-report capacity is separate from model execution occupancy. A busy task
asks you to wait; unconfirmed model usage asks the site operator to reconcile it;
paused execution asks the operator to review admission. A failure to verify
allowance keeps its own service error. Share the displayed diagnostic ID.
Repeated clicks do not clear a held task, and an unknown result is never assumed
free or automatically retried. Previously saved reports remain readable.
The [recovery record](../project/model-cost-recovery.md) distinguishes implemented
SC14 behavior from actual production adoption and recovery.

## What this guide does not certify

Complete real owner export, full account closure, current recovery, sustained/public research, broader source reuse, all-browser/native and human quality acceptance remain open. Historical bounded reports are useful evidence within their game/source/window, not an unrestricted product guarantee.

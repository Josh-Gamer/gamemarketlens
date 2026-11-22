# Reading and managing reports

Use this guide with [GameMarketLens](https://gamemarketlens.com/). It describes
the current website workflow; access is controlled and public registration is
closed. Button names below use the English interface.

## Sign in and check access

Choose **Account** or **Sign in**, then continue from the login page to the
secure identity page. Use an existing approved account. Signing in alone does
not grant research access; the site also checks account eligibility and source
permissions. If the author prepared a new account for you, complete email
verification and follow **Registration, verification & account help** on Account.

Use **Forgot password?** on the identity page if you need to reset your password.
After resetting, **Return to sign in** returns to the login page; it does not
sign you in automatically. Do not send passwords or verification codes to support.

**Account** shows your login and session controls. **Sign out** ends this browser's
login after confirmation; it does not delete saved reports or downloaded files.
Sensitive account actions may ask you to confirm your login again.

## Understand the different limits

Check the allowance shown for your account before generating. These limits have
different purposes:

| Limit | What it means |
| --- | --- |
| Saved-report capacity | How many reports you can keep. Ordinary accounts default to five shared saved-report slots; designated exempt accounts can have unlimited storage. All language versions of one report use the same slot. |
| Daily allowance | Successful reports, dispatched requests and fee risk are tracked separately. A failed dispatched request can still use an attempt or incur cost. Standalone translation uses an attempt but is not a new report. |
| Concurrent work and service capacity | Your account or the shared service may be busy even when you have storage and daily allowance remaining. Repeated clicks do not bypass the queue. |

Reports stay until you delete them; there is no automatic eviction. Deleting a
report can free storage but does not refund an attempt or erase fees. Unlimited
storage does not mean unlimited concurrent work or waived source permissions.
Daily windows reset at **00:00 UTC**, independently of your local date. Follow the
site's account-specific allowance and reset messages; exemptions do not remove
shared service protections. Details are in the
[daily policy record](../project/daily-product-admission.md) and
[account policy record](../project/test-account-product-policy.md).

## Search, confirm and generate

1. Open **Research** and enter a game name. English, Simplified Chinese and
   Traditional Chinese names are accepted regardless of interface language.
   Search does not call a model. If results are missing, try the full name or a
   known alias; an empty result does not prove the game is unavailable.
2. Select the intended game. Check its title, edition, platform and linked sources
   rather than choosing a similarly named result. If offered, **Verify a game by
   source ID** lets you check an exact Steam AppID/store link or supported source
   record. Finish or cancel any identity or source review before continuing.
3. Review the preparation area. Requested sources describe what will be attempted,
   not what has already been collected. Resolve any access, identity or capacity
   message, then choose the initial **Report language**.
4. Choose **Generate report** once. Research can wait for sources and model
   capacity. Follow its progress or status-read controls rather than submitting
   another request. Leaving the page does not necessarily stop dispatched work
   or its cost.
5. When the report opens, check its saved status and **Reading notes**. The report
   may be ready to read with a few analysis findings omitted or passages retained
   in their original language. **View explanation** shows what the saved record
   can establish; older records may lack individual reasons. This differs from
   processing that ended before all requested work was ready.

Optional **Add a missing source**, Steam identity and purchase-option reviews
require you to inspect and confirm the matching record. Confirmation alone
does not generate a report or buy anything. A conflicting verified identity
cannot be overridden. A price observation is not a checkout guarantee.

If Steam blocks automatic page reading, normal research continues with other
available substantive evidence and records the missing coverage. You can provide
a permitted page before generation through the optional
[Steam page supplement](#optional-steam-page-supplement). Do not bypass an age
check. If no source supplies usable substantive evidence, the request ends with
a saved source explanation and no generated report; checking its status does
not retry collection.

## Read reports and evidence

Read the report alongside its coverage and limitations. Use the contents to move
between chapters and citation controls to inspect **Evidence**, source records
and original text. Adjacent empty topics with the same saved reason share one
explanation; each topic keeps its contents link. Different reasons and retained
findings remain separate. **Evidence available** means supporting material exists, not
that every conclusion has been independently verified. **Analysis with cited sources**
means a saved finding cites supporting evidence in a chapter where the original
report recorded no separate observations. Follow the numbered citation to inspect
the source. The original coverage note remains in the chapter details and PDF appendix.

Expand **Evidence limits and checks** when you need sample counts, missing
sources or pending questions. Pending checks are not completed research. Facts,
analysis and recommendations serve different purposes:

- Sampled player comments are not a representative survey.
- Professional critic scores and player sentiment are different measures.
- Prices are dated observations, not sales or revenue.
- Missing evidence stays unknown; a partial report does not fill those gaps.

Source availability and permitted uses vary. Consult
[sources and limitations](../product/source-support.md) for the current boundaries.
Saved strategic analysis, when present, appears with the report and Evidence.
Start with the key findings and their conditions, then follow the analysis links
for rationale and numbered supporting or contrasting evidence. AI review notes
are available separately; they are not human verification. **AI-suggested
priority** is a model-assigned suggestion, not a comparison of tasks or a
calculated urgency score. Decide whether to act using the recommendation's
conditions and evidence. Price-chart lines help follow observed changes but do
not estimate prices between observations.

Library saved/generated times follow your browser's system time zone and selected
interface language, with an explicit UTC offset. Expanded dates include seconds;
the date tooltip preserves the original precise UTC value. Report-body and
source-collection times use explicit UTC, normally to seconds; PDF times use UTC
to minutes. Date-only source values remain dates. Display formatting does not
change stored evidence, sorting or daily quota resets.

## Interface preferences

Choose English / Simplified Chinese / Traditional Chinese in the header, or in
**Menu** on a narrow screen. The initial choice follows your browser preference;
a manual choice is remembered. Theme offers **Light**, **Dark** and **Follow system**.

Interface language and report language are separate. Changing the interface or
theme does not generate research or translate the report. Evidence originals keep
their source language. PDFs use a light research layout.

## Report language

Choose the first report language before generation. The report's **Report
language** panel then shows which saved versions are available.

- Select an existing version to read it without a model call.
- Choose **Add language version** to translate saved, permitted text. This can
  call a model and uses the applicable attempt, fee and queue allowances.
- Use **Check translation status** for an uncertain result. Use **Retry
  translation** only when offered; retries are explicit model operations.
- Expand **Saved translations and retranslation** to read earlier revisions or
  explicitly retranslate. A failed new attempt preserves earlier complete text.

A complete original already in the selected language can be reused without
translation. Source comments whose saved language matches the report language
are shown once, exactly as saved, without an AI-translation label or duplicate
original. New translations exclude those comments from model input. Unknown
language and Simplified/Traditional conversion still use the translation path.

For translated passages, use **Read original text** when precision matters.
Text without permission for model use remains untranslated. Older incomplete
translations disclose missing coverage; opening them does not silently repair
them or start a new call. A translation adds no evidence and does not turn an
insufficient-evidence chapter into a verified conclusion.

Versions share one report slot and the same saved research; adding a language
does not recollect sources or update the research date. Reopening and switching
saved versions do not retry a failed translation. PDF uses the selected saved
language and revision. See the [language record](../project/report-language-translations.md)
for detailed behavior and earlier acceptance.

## Save, reopen and delete

Only a confirmed **Saved** message means the report is in your history.
Open **Library** to search your saved reports and choose **Open report**.
Reopening reads the saved result; it does not refresh facts, repeat research or
call a model. **Return to report library** takes you back to the list; use the
global **Research** navigation to start something new.

To delete, choose **Manage saved reports**, then **Delete** beside the intended
report. Check the named report in the confirmation before proceeding.
**Done managing** hides the deletion controls. There is no in-app undo.

Deletion removes the active saved report and its associated saved images, subject
to the system's retention duties. It does not securely erase independent backups,
remove files already downloaded to your device, refund fees or close your account.
Security, fee and audit records have separate retention rules; see
[data custody](../project/custody.md). Starting new research is a separate action,
not a way to recover a deleted report.

## Download PDF and originals

For a saved current research report, choose **Download PDF** after its saved
language and content are available. A partial report or missing artwork can still
produce a complete no-image PDF with the saved limitations. If a saved analysis
exists, it is included with that report's version.

PDF exports the selected saved language and revision. For an older original
without a recorded language or saved translation, **Download original PDF**
preserves its original content and source languages. Translated passages retain
access to exact originals in the PDF appendix. Hosted PDFs shorten eligible long
entries to labelled opening excerpts and link to the same saved report's
**Evidence** view, including its language and saved translation revision.
Counterevidence, translated originals and qualifications remain available in the
PDF. Source links identify the original publisher; their current page may differ
from the retained snapshot. Saved Evidence requires normal owner sign-in and is
unavailable after the report is deleted. Canonical exports retain exact fields.
An offline export without a valid saved-report link keeps the full appendix.
Changing interface language alone does not translate the download.

Export does not rerun research, refresh facts, call a model or use another report
slot. On the durable-artwork runtime, the report task prepares permitted Web/PDF
images after saving the original, even if the first result page is closed. Reading
and PDF export reuse saved images. If preparation has not started and an unused
allowance is still valid, the report offers an explicit preparation action; it
does not regenerate the report. Older runtimes retain their existing acquisition
rules. A missing image does not change research coverage.

**Advanced downloads · Canonical originals** provides original JSON/Markdown.
Older report families retain their available original formats; PDF is supported
for the current combined research report.

Wait for preparation, then check your browser's download list for the actual file.
A “download requested” message is not proof that it reached disk. Sign-out can
cancel pending delivery, but cannot remove files already saved to your device.
See the [PDF guide and evidence](../project/reader-facing-research-pdf.md) for
format and acceptance details.

## Optional Steam page supplement

A verified Steam identity does not prove the Store page was readable. When the
site offers an extension supplement, open the matching **English Steam product
page**, complete any age check yourself, and explicitly check/send the permitted
page content. Do not submit cookies, credentials or account/payment pages.

Finish or cancel an active supplement before using the main Generate action.
A receipt for page content is separate from generating and saving a report.
Steam Store content and Steam Reviews remain separate evidence streams.
Use the [extension guide](../../webextension/README.md) for setup and local targets.

## Waiting, failures and missing images

| Message or situation | What to do |
| --- | --- |
| Research is running or capacity is busy | Wait and follow the status controls. Storage availability does not guarantee an execution slot. Avoid repeated submissions. |
| Connection lost or outcome unknown | Use **Retry status read** for the existing request. Reload/status reads do not resubmit it. A timeout does not prove remote work stopped or cost is zero. |
| Report saved with reading notes | Start reading, then open **View explanation** for omitted analysis or original-language passages. Reopening does not regenerate or translate missing content. |
| Processing ended before all requested work was ready | Read the available saved report and its limitations. A saved original does not mean every requested stage succeeded; no automatic retry is scheduled. |
| Translation failed or is uncertain | Earlier saved versions remain available. Check status first; an offered retry/new translation is an explicit operation, not an automatic repair. |
| Library refresh failed | Previously verified rows may remain with a stale-list notice. Use **Refresh**; the old list does not confirm current capacity or authorization. |
| Reading saved artwork | Wait for that image. The report remains readable. |
| Artwork temporarily unreadable | Use **Retry artwork reading** if offered. It only rereads saved bytes; it cannot fetch replacements, reset allowances or extend display permission. |
| Artwork not yet prepared | If **Prepare Web artwork** or **Prepare PDF artwork** is offered, it uses that report's unused allowance once. Ordinary reopening does not start collection. |
| Artwork preparation in progress | The report remains readable. **Check artwork status** reads the saved state; it does not start another attempt. |
| No suitable artwork, retrieval/save failure or uncertain outcome | Read the saved report and its explanation. A consumed or uncertain attempt is not automatically retried; missing images do not require regenerating the report. |
| Artwork permission ended or was withdrawn | Read the report or no-image PDF. Reopening cannot renew old permission or extend a finite historical retention period. New saved artwork follows the report's approved retention and deletion rules. |
| Saved content or PDF preparation could not be confirmed | Use the affected area's read-only retry where offered. Do not regenerate the report just to clear a loading error. |
| Login check failed or session expired | Follow the specific sign-in message. A password safety-check failure does not itself mean your password is wrong or needs resetting. |

A new explicit research submission is a new request, even after reloading.
Closing a notice only dismisses that notice. Automatic status checking is bounded;
it can pause after a failure. Saved reports remain subject to valid access, and
private content is cleared when identity or permission is lost.

## Get help

Share the displayed diagnostic reference and the action that failed with the
site operator, without passwords, verification codes or private source material.
Unconfirmed model usage or paused execution may require operator review;
repeated clicks do not clear it.

For specific recovery details, see [login errors](../project/callback-password-recovery.md),
[saved-image recovery](../project/saved-image-read-recovery.md) and
[model-cost recovery](../project/model-cost-recovery.md).

## Scope of this guide

This guide explains the controlled website, not public or commercial readiness.
Broader source reuse, full account closure and wider quality, accessibility and
recovery acceptance keep their own open requirements; see
[responsibilities](../project/responsibilities.md). Historical reports demonstrate
only their recorded game, source and time scope.

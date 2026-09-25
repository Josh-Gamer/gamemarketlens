# Account A historical report disposition — 2026-09-25

Status: completed bounded user-requested production report deletion, verified through the normal Chrome product UI. This is the sole operational exception added by the author to the documentation/static-preparation task. The author explicitly requested deletion of all existing A historical reports and personally completed A sign-in.

## Actual observations and actions

The authenticated Recent reports list showed exactly five active reports. Each exact ID was checked in its deletion confirmation before the single corresponding Confirm delete action. Successful list updates showed5→4→3→2→1→0; no uncertain deletion was repeated.

| Deleted ID | Title / family | Result |
| --- | --- | --- |
| report-d84d671fee16 | Hollow Knight / IGDB + OpenCritic | Removed from active history |
| report-a7ae427ed54f | Hollow Knight / ITAD child | Removed from active history |
| report-3a20a9528f03 | Hollow Knight / ITAD parent | Removed from active history |
| report-f9a32bce6da6 | Hades / direct bilingual Reviews | Removed from active history |
| report-dc91b20c3512 | The Witcher 3: Wild Hunt / browser-assisted bilingual Reviews | Removed from active history |

Final Recent reports showed `0 of 5 active reports` and `No recent reports have been saved yet.` An explicit Refresh completed and the capacity banner still showed `Saved reports: 0/5.` Final observation was completed by **2026-09-25T15:59:39Z** (fresh clock after the empty list; refresh read-back immediately afterwards). This is UI/server-list read-back, not an independent SQL/storage audit or an HTTP-status/hash capture.

The product confirmation says deletion removes the saved report and server originals, cannot be undone in the app, and leaves cost/audit/tombstone records, existing downloads and independent backups. The five confirmed actions establish ordinary product deletion and available slots at that observation, not secure erase, full account deletion or deletion of every copy. Parent/child deletion is not cascading; both ITAD entries were explicitly selected.

## Boundaries that remain

No report was generated/regenerated/downloaded; no provider/model/source request, SQL, console, grant/configuration, email/reset/OTP, backup/receipt/local-file deletion, account closure or retention extension was performed. Normal sign-in/session/application traffic was necessary; no separate security GET/token counter or current global configuration was inspected. The task-owned browser tab was closed; unrelated tabs and profile state were preserved.

[Custody](custody.md) still owns original deadlines for independent receipts, backups and copies. B remains disabled/preserve-data at its previous observation; it was not touched. Research/source grants remain separately authorized work; zero occupancy does not establish joint readiness and must be checked afresh before a future run. Original acceptance evidence is historical and is not rewritten because its saved report was later removed.

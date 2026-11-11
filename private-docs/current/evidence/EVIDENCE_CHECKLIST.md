# Evidence needed for the course reports

Reviewed 24 October 2026. Earlier dated acceptance items below are retained as historical collection notes. The owner now reports the results verified; attach supporting evidence using SCREENSHOT_UPLOAD_CHECKLIST.md. Historical pending wording is not a retraction of that owner confirmation, and it does not constitute independent verification. The reports retain historical results and identify checks still pending. This checklist is a collection plan, not evidence that the checks have passed. If a test cannot be performed, retain the limitation rather than inventing a result. Confirm any compulsory submission format with the assessor.

## CSC392 Software project

### Current implementation and automated checks

Save the commit ID, execution date, environment, exact command and complete output for a fresh backend test run, WhatsApp Node tests, frontend production build, Django system checks and migration drift check. Keep failures and reruns, explaining any environmental restriction. Screenshots of a final green line alone are weaker than the complete log. The report's September totals must stay dated until new evidence replaces them.

### Genuine current application screenshots

Capture Rules showing only detection and ignore words; Settings showing reminder patterns, custom intervals, Auto-confirm and sound; a successful save and reload; WhatsApp linking/connected status and the disconnected recovery action where available. Do not intentionally damage the live session to create an error screenshot; reproduce failure paths with test fixtures or a separate test account.

For the core workflow, use an identifiable fictional message containing a future date and time. Capture its input, extracted fields, approval and saved schedule. Record the expected and actual date/time, timezone, source and outcome. Test a duplicate, a reschedule and a missing-time example as separate cases. A UI preview does not prove an actual alarm fired.

Place new redacted screenshots under `current/evidence/screenshots/`, then replace the existing image in the loose CSC392 Word file at these figure slots: 4.1 setup; 4.2 manual scan; 4.3 extracted details; 4.4 Gmail; 4.5 WhatsApp; 4.6 schedule; 4.7 Windows alarm; 4.8 Android alarm; 5.1 clash. The figure numbers and in-text references already exist. Figures 4.7 and 4.8 are illustrative until actual device captures replace them. Refresh architecture Figure 3.1 and workflow Figure 3.2 only if their paths have changed. In CSC394, Figure 3.1 is the model diagram and needs a refresh only after a schema change. CSC396/CSC398 figures record earlier Office and placement work and should not be replaced by October Cue screens. After replacement, inspect pagination and rebuild the dated report ZIP. The defense guide gives the full procedure.

### Cron and live integration

Retain a redacted scheduler execution showing the new host, POST endpoint, time and response. Pair it with a completion log and an observable result, such as the corresponding email being ingested or the expected reminder arriving. A 202 response establishes queue acceptance only. Never capture Authorization values, QR codes, pairing codes, cookies or provider tokens.

### Physical notification delivery

For each platform actually claimed as tested, record device model, OS version, app version/commit, permissions, timezone, scheduled time and actual receipt time. Use screenshots or a short recording of real delivery. Include foreground, background/locked screen, offline/reconnect and relevant battery/Focus/reboot cases. Record snooze and dismiss behavior. If Android or iOS is unavailable, leave that platform unverified rather than presenting a web preview as proof.

### Bandwidth claims

Capture Render's HTTP-response versus service-initiated totals and Neon usage at known start/end times over comparable workloads. Record duration, connected sessions, approximate message volume, deployment commit and any resets. Report the change over the interval, not cumulative totals alone. Use sanitized logs for full/delta writes as supporting evidence, not a substitute for provider billing metrics. A short low-traffic period cannot establish that limits will never be reached.

### Extraction accuracy

Only needed for a numerical accuracy claim: prepare an anonymized labelled set with expected meeting/non-meeting decisions and expected fields. Save predictions, counts and precision/recall calculations; record sample size and selection method. Keep illustrative examples separate from measured results.


### New October acceptance evidence

Record the deployed commit and migration output before claiming the revised reports describe production. On a rebuilt Android installation, capture an advance alert and the event-time alarm separately, Got it preserving the alarm, a tier reminder that does not dismiss the alarm, custom sound playback, and offline snooze/cancel followed by reconnect. Include device, OS, app commit, scheduled and observed times. Test a real Gmail consent return and back-to-back live WhatsApp messages; save counts and timestamps, including any missed items. Keep local automated results separate from those live outcomes. For CSC394, retain an isolated PostgreSQL migration/restore and ownership check for CustomSound and GoogleLinkAttempt. An ERD or SQLite test is not proof of a production restore.

For the two-phone WhatsApp notification test, record sender one/two-tick time, primary-phone WhatsApp receipt, Cue inbox detection and second-phone Cue notification separately. Test with Cue closed after its first launch, sign-in and notification permission grant; repeat after a fresh install and record native registration and cron status. A Connected socket indicator or provider acceptance alone is not evidence that a particular phone displayed a timely notification.

For the contact-name issue, save the same test contact on the linked WhatsApp account's main phone and the second phone. Send a new eligible message, record the main phone's saved label, WhatsApp profile name, Cue sender display, and time. A passing Node unit test does not prove that WhatsApp delivered the saved label to its linked client. Old stored detections are not retroactively renamed.

After rebuilding Android with migration 0033, record a three-second and a ten-second selected notification tone, a short and a long alarm ring, and a short source clip repeated only at the longer notification setting. Confirm advance alerts are Off–30 minutes in Settings and event editing, and that an older over-30-minute advance becomes an ordinary reminder plus the new 30-minute alert where still future. Browser system and iOS notification audio remain platform controlled.

## CSC394 Database project

- Capture current migration status through 0037 and a sanitized schema listing showing whatsapp_socket_records, dashboard_googlelinkattempt, dashboard_customsound, alarm kind and repeat-notice fields, plus their ownership and uniqueness rules. A schema-only view is sufficient; do not expose credential rows.
- Save test logs for baseline-plus-delta restoration, key deletion, retry handling and user/session isolation. Record database engine/version. SQLite success does not establish PostgreSQL locking behavior.
- For production recovery claims, restore a backup into an isolated database with the appropriate separately protected encryption key. Record backup time, restore steps, elapsed time, integrity checks and recovery point. Do not experiment with rollback on the live database.
- Keep the Appendix C synthetic SQL commands and real execution output together. Label the engine, version and execution date. It remains a teaching exercise, not a production migration test.
- If claiming concurrent PostgreSQL behavior, retain a controlled test that exercises simultaneous writes and checks the final state and constraints.

## CSC396 Office practical

The existing workplace screenshots demonstrate related skills. They do not complete the separate Cue exercises described in the report.

1. **Word:** retain the actual Cue maintenance DOCX and matching PDF with heading styles, automatic contents, page numbers, a captioned figure and a five-record test table. Keep a review copy or screenshots showing the requested Track Changes edit and comment before accepting/resolving them. Check the final export.
2. **Excel:** retain the actual XLSX with the sample register, live formulas, validation, conditional formatting, chart, defect sheet and PivotTable. Capture the formulas and results. Verify 65 planned, 60 executed, 53 passed, 7 failed, 88.33% pass rate and 92.31% coverage. Demonstrate range expansion with the temporary sixth sample module. These figures remain synthetic.
3. **PowerPoint:** retain the actual twelve-slide Cue PPTX and PDF backup, with diagram, sanitized screenshot, labelled sample-data chart and speaker notes. Record a rehearsal duration and check fonts, links and media on the presentation computer. The existing eleven-slide Bitrow screenshot is a different presentation.

## CSC398 SIWES

Retain the placement logbook, genuine March–August work evidence you are permitted to submit, and signed certification where required. A task/ticket, permitted source excerpt, test record or supervisor confirmation should identify your contribution rather than merely showing an application's interface. The report already qualifies the later social-music screenshot; retain that qualification. Do not add October Cue work as placement experience or manufacture signatures.

## How to label every evidence item

Use a simple register: evidence ID, report section, claim/test, date, app commit or file version, environment, expected result, actual result, pass/fail/not tested, and evidence filename. Keep a sanitized submission copy and preserve the original privately. The included CSV is a blank template.

## Package changes

CSC392 and CSC394 have current 11 October implementation notes for WhatsApp message edit adaptation (B1), rigid reschedule matching (B2), contact alias mapping, in-app password changes, and the 11 October release links (Android v23 and Windows 0.2.9). The four current reports and blank evidence templates were repackaged into Corrected_Course_Reports_Updated_2026-10-11.zip without changing historical measurements, figures, screenshots or test dates. CSC396 and CSC398 were left unchanged. Earlier report files and ZIPs are in dated history. September test totals and the March–August SIWES placement remain historical. No new live-test success or training activity has been invented.

## Current download and update acceptance

- Open the public `/download` page without signing in on desktop, Android and iPhone; record the displayed choice and whether each direct link downloads the intended verified binary without routing its bytes through Render.
- Confirm the install banner appears in an ordinary browser but stays hidden in installed Android, Windows and standalone PWA views.
- The default public links now advertise Android code 23 and Windows version 0.2.9. Both download links returned HTTP 200 via anonymous HEAD checks. Record phone and PC model, OS version, installed version before/after, optional update notice and a due alarm after each update before treating detailed acceptance complete. On Windows quit Cue from the tray before installing. Keep a copy of any queued offline action and verify its reconciliation after reconnect.
- For the opt-in required-update feature, leave both minimum-version settings off until a controlled device test demonstrates an in-place update from a client that contains the gate. Test a version below and equal to the minimum, a dismissed advisory notice becoming required, download opening in the device browser, offline access to saved alarms, native alarm presentation above the gate and an update that removes it. Android code 15 cannot show the required screen; build 17 contains it but has not been tested on a device. The server does not reject old clients by version.

For release evidence, keep the exact public filenames, full source commit, workflow run IDs, Android version code or Windows app version, signing identity, byte count, SHA-256, GitLab commit-pinned URL and anonymous-download comparison. The `v` in the filename means version, not a verified device outcome. Save redacted screenshots of the installed version in Settings, the advisory notice, the download action, the installed version after upgrade and a due alarm. Put those images in `current/evidence/screenshots/` with evidence IDs in the register, then replace CSC392 Figures 4.7 and 4.8 only when they depict real device behavior. The download page itself can be captured separately; it is not an alarm-delivery screenshot.

For Windows 0.2.2, repeat the two-device offline case after installing a verified newer installer: both devices offline at due time; snooze on Windows, dismiss on Android; reconnect Windows first, then reverse the order on a second alarm. Record whether the desktop native overlay closes, whether any sound continues inside the embedded Cue view, and whether the server shows dismissed rather than snoozed. Test with the Cue main window hidden and with a short selected sound; distinguish one-shot audio from a looping preference. Capture app versions and actual timestamps. The 9 October owner observation found an offline ring on both devices but also a hidden desktop in-app ring after reconnect, so it does not pass cross-device acceptance.

For locally installed Windows 0.2.3, confirm Keep ringing is on and no individual event overrides it. Choose Rapid pulse or another short tone. Set notification length to ten seconds, save Settings, and time a real scheduled reminder: it should play for about ten seconds and stop even if the notice remains. Separately set an alarm length above the source clip's duration, test the Settings preview and a real event-time alarm, and dismiss early to verify immediate silence. Repeat with Keep ringing off to confirm one-play behavior. Record selected sound, settings, effective per-event overrides, installed Windows version and measured playback length. The owner reported Windows audio too short while Android behaved as expected; packaging and installation now passed, but sound-duration acceptance remains pending.

For the next native sound build, test the **ordinary scheduled reminder notice** on Android and Windows separately from the advance alert and main alarm. Select Cue classic for three seconds and Rapid pulse for ten seconds; save Settings, ensure the event inherits these settings, and time real due reminders with the app closed/in tray. Test a custom clip, a zero-second silent choice and an event override. On Windows, verify the compact notice actually makes sound and stops at the selected limit; on Android, verify a newly installed APK and resynchronized schedule use the corrected notification channel. For web, repeat with Cue open to test page audio, then with Cue closed to record the browser/OS-controlled push sound as a separate outcome. Record installed versions, permission/channel state, exact times and early dismissal. The owner's short/silent observation remains a failed or pending acceptance result until measured on the new builds.

The owner reports Android 19 and Windows 0.2.5 work and both public links download. The local Android signer matches code 17; the owner also reported that Windows 0.2.5 tray notification and reminder previews both played Rapid pulse for about ten seconds with the saved ten-second setting. Record exact due-reminder, new-item, offline and cross-device results separately before claiming those scenarios passed. The live web bundle changed, but page-audio and closed-browser push playback remain untested. The default metadata now advertises these versions with minimums off.

For locally installed Windows 0.2.5, separately test a new detection or Review item while Cue is in the tray. It should open an actionable notice and play the selected notification sound for the configured length. Set the length to zero and verify silence, then repeat with a short tone at ten seconds and dismiss the notice early to verify immediate stop. Routine Sync now/status windows should remain quiet. Record actual versions and timed results; the prior Windows notice was silent and successful installation alone does not pass this acceptance case.

## Bandwidth baseline and WhatsApp queue durability (10 October 2026)

- 24-hour Render and Neon usage baseline:
  - **Observed 10 October 2026**: Continuous process uptime over 76,178 s (~21 h) recorded 0 full writes, 2,384 delta writes, 7.94 MB encrypted payload (~104 B/s or ~8.8 MB/day). Render month-to-date outbound showed 1.25 GB Service-Initiated vs 114 MB HTTP Responses; Neon recorded 0.87 GB public egress transfer, 31 CU-hours compute, 45.66 MB active storage. Verified baseline demonstrates ~3.75 GB Render / ~2.6 GB Neon projected 30-day usage, well within free allowances. Screenshots preserved locally in `current/evidence/screenshots/`.
- WhatsApp pending queue durability across instance replacement:
  - Unit and worker tests verified in-memory recovery after wiped container filesystem; live observation during an actual production Render instance replacement or redeploy remains pending evidence.
  - Steady-state empty queues and deduplicated writes emit zero additional database writes.
- Physical device verification:
  - **Verified 10 October 2026**: Windows 0.2.5 due reminder audio (~10 s Rapid pulse auto-stop in tray), Windows 0.2.5 Review notice audio and early stop / silent fallback, and two-device offline snooze vs dismiss reconnection reconciliation (Windows 0.2.5 vs Android v19 in both reconnection orders).
  - **Owner-confirmed 11 November 2026**: phone alert tests passed; Cue notifications were received and sounded. The current record does not identify the phone model, OS, app build or test date, so only the tested phone setup is confirmed.

## Native build candidates (Windows 0.2.6 & Android code 20)

- Trigger manual workflows on GitHub Actions:
  - **Verified 10 October 2026**: Android workflow run `38044853178` (`workflow_dispatch`) produced `Cue-Android-v20.apk` (17,304,334 bytes; SHA-256 `C368061A005F5D3CF9E57EE3C9F7D52D26B5EC8C50F7D3F184280488126BB791`), `versionCode=20`, v2 signer SHA-256 `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83` (confirmed match).
  - **Verified 10 October 2026**: Windows workflow run `38044828241` (`workflow_dispatch`) produced `CueSetup-v0.2.6.exe` (36,009,750 bytes; SHA-256 `4E767B7F843A1E27DAFCC3EEFD0E02CC8193E7C668846954632FF862684111B4`).
- Local Windows installer verification:
  - **Verified 10 October 2026**: Preserved running 0.2.5 executable in dated local history; executed silent installer `CueSetup-v0.2.6.exe /S` with exit code 0. Confirmed FileVersion `0.2.6.0`, ProductVersion `0.2.6+78f102d...`, and registry `DisplayVersion` `0.2.6`. Restarted Cue successfully in tray.
- Public GitLab distribution:
  - Public `/api/downloads/` and download page remain pinned to Android 19 and Windows 0.2.5 until candidate binaries are uploaded to GitLab and raw URLs are pinned.

## Ringing snooze stepper, 2-second cross-device dismissal, and past-due reconnect suppression (10 October 2026)

- Ringing overlay snooze stepper:
  - Verify that while an alarm is actively ringing on Web, Android, and Windows companion, the user can adjust snooze duration (`[-]` and `[+]`) directly on the ringing surface before triggering snooze.
- Real-time cross-device dismissal:
  - Schedule an alarm. When ringing simultaneously on Android, Windows Companion, and Web, dismiss on one client (e.g. Android) and verify that the other active ringing surfaces (Windows `AlarmForm` and Web modal) close and stop audio within 2 seconds. Reverse test by dismissing on Windows or Web.
- Past-due alarm suppression on reconnect:
  - Disconnect device (or close companion / turn off network) before an alarm is due. Reconnect 2+ minutes after the scheduled alarm time. Confirm no ringing audio or alert modal is fired, and device records a `missed` status cleanly.

## Native build candidates (Windows 0.2.7 & Android code 21)

- Trigger manual workflows on GitHub Actions:
  - **Verified 10 October 2026**: Android workflow run (workflow_dispatch) produced Cue-Android-v21.apk (17,304,538 bytes; SHA-256 643588DE4454F635F82B6D7B75036185EC103C404306550C1755374BAF72B45D), versionCode=21, v2 signer SHA-256 5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83 (confirmed match).
  - **Verified 10 October 2026**: Windows workflow run (workflow_dispatch) produced CueSetup-v0.2.7.exe (36,006,204 bytes; SHA-256 59F2AD0A6DC632CEE728D0A8F27BFF6CF6EE551054989623ABE11C92D50789B9).
- Local Windows installer verification:
  - **Verified 10 October 2026**: Preserved running 0.2.6 executable in dated local history; executed silent installer CueSetup-v0.2.7.exe /S with exit code 0. Confirmed FileVersion 0.2.7.0, ProductVersion 0.2.7+543b26a..., and registry DisplayVersion 0.2.7. Restarted Cue successfully in tray (process ID 23840).
- Public GitLab distribution:
  - Public /api/downloads/ and download page remain pinned to Android 19 and Windows 0.2.5 until candidate binaries are uploaded to GitLab and raw URLs are pinned.

## Native build candidates (Windows 0.2.8 & Android code 22)

- Trigger manual workflows on GitHub Actions:
  - **Verified 10 October 2026**: Android workflow run (workflow_dispatch) produced Cue-Android-v22.apk (17,304,638 bytes; SHA-256 2B123E682878339FA2E09C079552D99D2577D03491A6EA537E9513B8773B5B1F), versionCode=22, v2 signer SHA-256 5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83 (confirmed match).
  - **Verified 10 October 2026**: Windows workflow run (workflow_dispatch) produced CueSetup-v0.2.8.exe (36,003,478 bytes; SHA-256 F472535D316621D1A1080F2BD5BA2F5C1F95E16ED7CE10C240CD24310DC7C16E).
- Local Windows installer verification:
  - **Verified 10 October 2026**: Preserved running 0.2.7 executable in dated local history (private-docs/history/2026-10-10-before-installing-028/); unblocked downloaded installer and executed silent installer CueSetup-v0.2.8.exe /S with exit code 0. Confirmed FileVersion 0.2.8.0, ProductVersion 0.2.8+c1e65df..., and registry DisplayVersion 0.2.8. Restarted Cue successfully in tray (process ID 22972).
- Public GitLab distribution:
  - **Verified 11 October 2026**: Owner published native binaries to public GitLab repository (`cue-downloads`): Android APK `Cue-Android-v23.apk` (`versionCode = 23`, 17,327,614 bytes) and Windows installer `CueSetup-v0.2.9.exe` (version 0.2.9, 36,011,426 bytes). Both URLs verified anonymously via HTTP HEAD returning 200. Default `/api/downloads/` endpoint and `/download` page updated and verified via automated test suite. Minimum versions remain off.

## Current document review

Current source has 17 dashboard models and 37 migrations. The 24 October report revisions include dated implementation/recovery updates and preserve earlier measurements. Owner-reported acceptance, independently observed tests, uploaded evidence and supervisor signatures must remain distinct in the completed register. README plus relevant reports and source can be the core submission; no production accounts or secrets are required for the local web demo. The source package, actual images and sign-offs are not created by rebuilding a report ZIP.


# Screenshots and evidence to upload

Date of request: 24 October 2026. The owner reports all results verified; these uploads document individual outcomes. Use genuine captures, hide credentials and private user/employer data, and keep original dates. Do not upload API keys, QR/pairing codes, session cookies, live database dumps or recovery keys.

| ID | Capture or record | Purpose |
| --- | --- | --- |
| S01 | Windows native alarm ringing with title, scheduled time, Snooze and Dismiss; installed app version | Replace CSC392 Figure 4.7 |
| S02 | Android native alarm ringing with details/controls; device, OS and app version | Replace CSC392 Figure 4.8 |
| S03 | Synthetic Quick Scan message, resulting Inbox event and approved schedule | End-to-end core demonstration |
| S04 | Rules and Settings showing detection words, cadence and alarm choices | Explain current interface |
| S05 | Welcome, explicit sign-in, password-changed and reset-confirmation emails, with private addresses hidden | Account email outcomes |
| S06 | Schema/tables and migration list through 0037; no real user rows | Database structure evidence |
| S07 | Successful daily cloud backup run and encrypted artifact, with no secrets visible | Backup execution/storage |
| S08 | Dated restore commands and integrity/decryption results, if claiming a full restore | Distinguish archive validation from restoration |
| S09 | Short recording or dated test log for audible duration, offline ringing and cross-device snooze/dismiss | Outcomes a still image cannot establish |
| S10 | Required signed certification/logbook pages and permitted placement work evidence identifying the student's contribution | CSC398 SIWES evidence |
| S11 | Actual editable Word/Excel/PowerPoint exercises and outputs if CSC396 is required | Office practical evidence |

For every item record the actual test/capture date, source or app version, environment, action, expected outcome, actual outcome and evidence filename. An app version and a source commit are different identifiers. Signatures must come from the named supervisors. October project captures may illustrate later development but cannot establish March-August placement activity. Avoid sending private reset links/tokens even in screenshots of email messages.


## Screenshots received on 26 October 2026

Six original captures are retained in the local private evidence folder with hashes and a dated upload register. S02 now has an Android event-time alarm and an advance-alert capture; Figure 4.8 is replaced and the advance alert appears in Appendix C. Device/OS/app version and actual capture date remain unspecified. The displayed Android event date is Friday 23 October, not evidence of a 26 October test. S03 has an empty scan form, a pending Class Inbox entry and a Scheduled Class entry; the input message and the action sequence are not shown. The sixth image shows connected-account statuses and a personal Gmail address; it is retained locally but omitted from the submission report. S01 still needs the Windows alarm popup. Rules/Settings, four account-email receipts, schema/backup evidence and required signatures remain outstanding uploads. Still images do not establish audible duration, offline ringing or cross-device control outcomes. No new device test was executed during document preparation.


## Additional Windows evidence received on 26 October 2026

Four more originals are retained under screenshots/2026-10-26-tray with hashes. Figure 4.7 now uses the Windows Project review local test alarm; Appendix D documents tray commands, test callbacks, real queued actions, and the advance-alert sample. This closes the missing Windows interface image, not scheduled-delivery/action verification. The two older images containing phone numbers stay local; the 8 October image explicitly says via Microsoft Edge and is classified as browser push. Prior dated checklist entries are superseded only as to the missing Windows image. Still useful: tray-menu screenshot, build identification and an action/outcome log for tests and a real scheduled alarm. No new installed-device test was run by the document editor.


### Evidence update 27 October 2026

Received original detection-rules and Aiven table-list captures. These supersede the missing Rules UI and table-list upload items only. The schema-map text is too small to establish field relationships; refer to report schema documentation and migrations. Saved-rule persistence, real account-email receipts, backup restore and native action/outcome logs are not established by these images. Genuine signatures will be added later; no substitute signatures have been inserted. The separate clean source-and-reports package has its own setup and verification record.

# Report and documentation change notes

## 6 October 2026

Application reference: 0c6d9b7. Reports remain the corrected 5 October revision; their DOCX files and ZIP were preserved byte for byte during organization.

- CSC392: a future report revision can describe bounded push setup, manual permission recovery, conditional push-service guidance and responsive notification controls. Capture the current Settings screen before replacing screenshots. Do not replace historical full-suite totals with the 14 focused setup tests.
- CSC394: no new schema migration since the report's 0024 review was identified in this change.
- CSC396: the new owner guides are useful maintenance documents, but do not by themselves complete the specified Word exercise, Excel workbook or PowerPoint evidence requirements.
- CSC398: no October Cue changes should be inserted as March–August placement activity.
- Owner-reported setup: Brave worked after enabling Google push messaging; Edge worked after manual site permission and retry. Browser versions, device details and closed-app scheduled delivery remain unrecorded. These observations are not universal compatibility claims.
- Current local verification from notification work: 14 mocked setup tests and TypeScript checks passed. A production build passed earlier in the notification work; the final button/text changes were typechecked, not a fresh physical-browser acceptance run.

The current private manuals were updated on 6 October. Original history and sources remain in history/2026-10-06. Follow EVIDENCE_CHECKLIST.md before submission and record new evidence in a working copy of the blank CSV template.

## Android alarm implementation after f8a72e7

The local work adds an Android AlarmManager store/receiver, foreground ringing service and native activity, offline action replay with timestamp checks, boot restoration, logout clearing and delayed-push suppression. It does not implement an outside-browser overlay for browser users, Windows packaging or iOS AlarmKit.

CSC392 may eventually describe these paths once the implementation and APK/device checks are recorded. CSC394 can describe the owner-filtered, CSRF-protected action endpoint; no new schema migration is introduced. Do not add a claimed device result to either report without evidence. Existing report DOCX files and the 5 October ZIP remain unchanged.

Development checks passed: 20 frontend tests, 13 focused backend tests, and frontend production build. Android instrumentation tests are present but not yet executed. APK compile and physical acceptance status must be recorded separately. The earlier private guide versions were preserved under history/2026-10-06-before-android-alarms before updating.


## 6 October 2026 alarm synchronization and offline follow-up

Local changes after 12d3d3f add migration 0025, explicit alarm states, two bounded automatic retries, native authenticated background reconciliation, cached offline schedule viewing, icon controls, Details and Android system-bar insets. These affect CSC392 alarm/offline claims and CSC394 schema/state claims. Reports and historical measurements remain unchanged. Owner feedback confirms some mobile ringing only; revised APK timing, offline retries and cross-device propagation remain pending physical evidence.

## 6 October 2026 schedule and alarm screen follow-up

Affected claims: dashboard alarm state, schedule pagination and completed history, startup connectivity messaging, afternoon interpretation of an ambiguous time explicitly for today, and native Android alarm appearance. New code is based on be44fa7. The owner reports prior full-screen delivery; the redesigned APK is not device-verified. Capture dashboard Snoozed with its revised time, both schedule tabs, offline startup after five seconds, an anonymized today-at-8:30 input with an afternoon reference time, and locked/unlocked screenshots of the rebuilt APK. Record Android version, permissions, text size and build revision. Academic reports and their historical measurements were not rewritten or repackaged.

Verification for this follow-up: 46 backend/extraction tests, 23 frontend tests, production frontend build, and mocked browser checks at 390 and 1280 pixels passed. The browser checks cover schedule tabs, transient connection recovery, sustained offline cached viewing, Details and alarm controls. They are not native-device evidence.

## 7 October 2026 notification actions and defaults

The follow-up to f11b985 changes background Android approval, Review deep links, discovery dismissal, deduplication, incomplete-message notifications, separate sound selection and per-alarm overrides. New tones are original generated assets; previous bundled recordings are preserved. Obtain physical evidence of Approve without launching Cue, local scheduling, retry after connection failure, Review and Dismiss, a failed second device without repeated alerts on the first, custom one-minute snooze, sound previews and Details on a ringing notification. APK compilation and device acceptance remain pending. Academic reports and historical measurements were not modified.


### 7 October 2026: reminder cadence scheduling
Reminder-level settings now produce persisted alarm occurrences, and per-event lead overrides survive level changes. Claims about level-based scheduling, reminder counts and schedule status require new device evidence. Automated timing/edit/state checks passed; no historical test dates, screenshots or measurements were changed. Existing events are not bulk-rescheduled. Physical-device and prolonged-offline cadence tests remain pending.


### 7 October 2026: ordinary reminders and mobile reliability
Cadence reminders now differ from main alarms; dismissing a reminder does not cancel the main alarm. Counts distinguish occurrences and events. Mobile permission prompts, authentication layout, navigation snapshots and Android queued approval actions changed. Automated/backend/browser checks passed as recorded in the guides. Rebuilt-APK, delayed-network approval, offline delivery and sound evidence remain pending. Historical report measurements, dates and screenshots are unchanged.


### 7 October 2026: repeat review/approval notices
Automatic repeats are now the default, configurable in Settings. Eight targeted tests validate repeat intervals, stop conditions and per-recipient round receipts. Claims about actual background delivery and audible repeat behavior require rebuilt-APK/device evidence; no historical results were altered.


## 7 October 2026 — advance alerts and native Gmail follow-up (unreleased)

Affected academic claims: reminder timing and action semantics (CSC392); Alarm.kind, Message.provider_id and GoogleLinkAttempt plus migration 0030/model count 14 (CSC394); integration workflow and email scan efficiency (CSC392). Current private guides/public READMEs updated; historical report documents and the 5 October ZIP unchanged.

Pending evidence: rebuilt Android APK; real Gmail consent and return without a browser session; 12:40 advance alert/12:55 actual alarm; Got it preserving the alarm; Cancel alarm offline followed by reconnect/cross-device cancellation; automatic-alarm notice actions; countdowns; short single-chime tier reminders; missed advance alert does not retry. Measure scan latency with the actual cron interval and over 100 arriving Gmail messages before claiming complete backlog coverage. Local automated results are not device or deployment evidence.

## 7 October 2026 — sound preferences and WhatsApp queue (unreleased)

Affected claims: CSC392 notification customization, preference inheritance and WhatsApp burst ingestion; CSC394 CustomSound ownership, delivery_options JSON, sound constraint and migrations 0031–0032 (15 application models total). Public/private guides updated. Report documents, historical measurements and the 5 October ZIP remain unchanged.

Required new evidence: upload a real chosen clip, save/select it, sync/restart Android and ring offline; verify Silent, short/long bounds, vibration off and zero missed retries; verify per-event overrides versus inherited Settings including advance alert Off; send back-to-back live WhatsApp texts and a recent catch-up batch, interrupt/recover the database connection and confirm each eligible message appears once. Demonstrate temporary worker restart recovery separately from a Render redeploy, whose ephemeral queue durability is not claimed. Browser/API test results do not establish physical device or production-provider behavior.


## 7 October 2026 — duration selection sliders (unreleased)

Affected claims: CSC392 Settings and per-event duration customization and reminder cadence controls. The browser UI now uses sliders for durations and interval choices; the underlying ranges, saved preference fields and scheduling behavior are unchanged. Historical reports, screenshots, dates and measurements were not altered. Pending evidence: mobile and desktop screenshots, keyboard/assistive-technology use, saved exact-minute values, and real-device confirmation after a rebuilt deployment.


## 7 October 2026 — CSC392 and CSC394 report revision

The loose CSC392 and CSC394 reports now describe the implementation at commit 93ea9ef, including actual cadence reminders, optional advance alerts, event-time alarms, sound preferences, WhatsApp queueing and migrations through 0032. Their prior Word files and the 5 October ZIP were preserved in history/2026-10-07-before-report-sync. The original September test totals, screenshots and execution dates remain historical. CSC396 and CSC398 were left unchanged; October Cue work was not added to SIWES placement activities. Physical alarm delivery, Gmail consent, live WhatsApp bursts, PostgreSQL migration/recovery and sustained bandwidth reduction remain pending evidence.

## 7 October 2026 — WhatsApp discovery push timing and startup connection pill

Affected CSC392 claim: discovery notifications from WhatsApp no longer intentionally wait for the next minute cron tick after ingestion. A best-effort targeted native/web dispatch starts after the database commit; cron remains the retry path. The frontend waits five seconds before showing a failed-connection pill. This does not prove that WhatsApp transport or Android FCM display is immediate. The user clarified that Cue detects the item promptly but its notification arrives about two minutes later. Historical report metrics, screenshots and test dates were not changed. Archive of the prior private guides: history/2026-10-07-before-whatsapp-push-latency.

Pending evidence: on two phones, record sender one/two-tick time, WhatsApp receipt on the primary phone, Cue inbox detection time and Cue notification time on the second phone with Cue closed. Record the deployed commit, Android version, notification permission, native device registration, cron result and whether the service was warm. Repeat after a fresh installation and after normal app closure; separate server acceptance from actual device display.

## 7 October 2026 — sound duration and advance alert cap

Affected CSC392 claims: sound-duration customization and the distinction between advance alarms and cadence reminders. Settings and event editors now limit a ringing advance alert to Off–30 minutes. Migration 0033 clamps older values, converts untouched earlier advance alerts to ordinary reminders, and schedules a 30-minute advance alert where the event is still far enough away. The existing short three-second notification remains a single chime; a longer selected duration now repeats short tones in Android's cached notification audio and in browser previews. Alarm sound selection previews up to ten seconds, while actual ringing follows the saved duration and Keep ringing setting. Browser/OS-controlled system sounds remain outside Cue's length control. The prior CSC392/CSC394 report files and September measurements were not revised; CSC394 migration count in the current report remains at 0032 until a separately authorized report update.

Pending evidence: rebuild and install Android, open Cue online once to refresh schedules, then measure selected three- and ten-second notification clips and a 5/60-second alarm with Keep ringing on and off. Check an existing long advance setting after migration, a new 30-minute maximum, and Off. Record device, Android version, commit, observed audio length and screenshots; local tests/builds do not establish physical delivery.

## 7 October 2026 — immediate Inbox badge reconciliation

Affected CSC392 claim: shared Inbox badges now react to meeting confirm, dismiss and merge actions and review dismissal rather than waiting for the next count poll. Approving a review message creates a pending meeting, so it changes the tab counts but not the combined total. Pending meetings and review messages remain distinct; opening details does not mark an item handled. Failed actions restore the count and a server request reconciles it. The owner reports Android alarms working in ongoing informal use, but no controlled scenarios or test-case document were created in this change. Historical report measurements and screenshots remain unchanged. Pending evidence: compare header, sidebar, mobile navigation and Inbox tab counts after successful and failed actions and after a second device changes the queue.

## 8 October 2026 — platform capability wording and companion source

Affected CSC392 claims: Cue Settings now distinguishes in-app playback and native Android alarm audio from OS-controlled browser/iPhone push audio. The iPhone simulator build workflow was removed; native iPhone alarm work is deferred. Windows companion source adds an encrypted account-scoped local schedule, tray startup control, offline alarm window and queued actions. Its source compiles locally, but a standalone EXE and real Windows ringing, startup, offline and reconnection behavior have not been verified. Existing report screenshots, September measurements and test dates were not changed. Pending evidence: install a produced EXE, test due alarms while Cue/browser are closed and the network is disconnected, then test sign-out, account switch, reboot, missed alarm, snooze and reconciliation. Record version and actual observations.

Affected CSC392/CSC394 operations claims: PostgreSQL-backed cron advisory locking now coordinates concurrent ticks across processes sharing the database, but daemon work is still interruptible. The WhatsApp queue remains on the instance filesystem, so redeploy durability is not established. Pending evidence: concurrent cron calls against PostgreSQL, restart during a tick, and WhatsApp message arrival during service replacement. Do not revise historical report measurements or describe these as passed.

## 8 October 2026 — unified Windows installer

Affected CSC392 claim: the Windows source now hosts Cue in a WebView2 window and shares its signed-in session with the local tray alarm scheduler. A manual workflow builds one self-contained EXE and NSIS installer, with Microsoft's WebView2 bootstrapper included. The regular browser site remains independent. A local source build, self-contained publish, installer compilation and isolated silent install/uninstall passed. The unsigned installer may cause a Windows reputation warning. These checks do not establish that the visible app, sound, offline alarm timing, tray startup, Google linking or cross-device dismissal work on another PC. Existing report files, screenshots, September measurements and test dates were not changed. Pending evidence: record a clean Windows installation, first sign-in, minimized-to-tray alarm, offline snooze and reconnect, startup after reboot, account switch, actual audio and second-device reconciliation.

## 8 October 2026 — contact labels, plain errors, build links and defense package

Affected CSC392 claims: the WhatsApp worker now prefers a saved linked-account contact label if Baileys supplies it, and falls back to profile name or number; saved labels are encrypted as session deltas. This is a code-path change, not proof of live phonebook synchronization. The web frontend maps API failures to ordinary language, presents a newer two-step setup and prepares a device-aware banner for public direct download URLs without serving large binaries through Render. The four loose report files had their bibliography sections and screenshot source labels removed at the owner's request. CSC392/CSC394 gained a dated implementation note; historical measurements, placement activities and existing screenshots were not changed. Prior report versions and ZIP were preserved in dated history. A combined defense guide and screenshot placement map were added. Pending evidence: a live contact-name case on the linked WhatsApp account, readable frontend errors across important failure paths, a verified public file host and live URLs, refreshed Cue screenshots, and device/deployment acceptance. Academic rules on mandatory references must be confirmed with the assessor before submission.

The owner then clarified that notification setup fails inside the Windows desktop app. Microsoft documents that WebView2 does not implement Web Push, so the embedded Settings page now describes tray alerts and cached alarms instead of offering a push button. This affects CSC392's Windows notification explanation and the private guide, not historical test results. The shortened branded installer layout and desktop controls compile, but the revised installer still needs packaging and visual installation checks. Cloudflare R2 is planned for public binaries; no account, domain, hosted file or verified link exists yet. Pending evidence: installed Windows notification and alarm behavior, browser push separately, and successful direct downloads without Render binary egress.

On 8 October the revised self-contained Windows app and NSIS installer compiled locally. An isolated silent install placed Cue.exe and Uninstall.exe in a temporary workspace folder; that folder was removed after verification without touching the running installed Cue process. The installer welcome/finish screens, new desktop UI, tray notices and alarms have not been visually or behaviorally accepted. The owner must restart or update the running app to see the changes; the current session started before the new build. This packaging check does not add a pass to historical academic measurements.

With the owner's approval, the running Cue process was stopped briefly, the per-user installation was updated, and the new Cue.exe was opened. Its SHA-256 matched the freshly published build and the process remained running. The hosted /api/downloads/ endpoint returned HTTP 200 with empty file URLs, confirming that the code path is live but binary hosting is not configured. The desktop Settings wording, notification display, alarm sound, installer screens and startup behavior still await the owner's visible acceptance result. The previous installed executable was copied to private-docs/history/2026-10-08-before-desktop-test/Cue.exe for rollback.

The owner confirmed the installed desktop Settings screen now shows Windows desktop alerts without an Enable push control. They requested shorter wording throughout Settings, so detailed instructions moved to an in-app Help page. The desktop notification baseline code now allows the first new item after an initially empty snapshot to trigger a tray notice on the next sync. No live notification timing was measured, and five-minute synchronization is not instant. A proper native Windows push path requires external Windows Push Notification Services configuration. Pending evidence: real new-item tray display, alarm and sound behavior, and any future native push delivery. Do not add these to historical report test totals.

The owner declined Azure/Entra setup for native Windows push. Settings now presents browser push as the faster new-item path and keeps the five-minute desktop limit visible. A successful mutation in the installed Cue window now sends a same-origin WebView2 message to trigger an immediate local alarm resync, avoiding the periodic wait for edits made in that window. This path compiled but has not been exercised through a real edited alarm. Other-device changes still need the scheduled sync. Pending evidence: create or edit an event in the desktop window, inspect the resulting local due alarm, then test a separate-device edit, offline ringing and a new detection notice with timestamps.

The current CSC392 Word report was revised to state the actual Windows notice paths and iPhone PWA scope. Its previous version and report ZIP are preserved in history/2026-10-08-before-windows-notification-docs. The September test table, dates and screenshots were not changed. The notification setup and defense guides were updated and rebuilt. The report ZIP is a package of the current four reports and evidence templates, not a live result. The five-minute figure is an implementation interval, not a measured notification latency; browser push timing, Windows tray sound, offline alarms and cross-device edits still require timestamped acceptance evidence.

The 8 October source at commit e5d7730 was published locally as a self-contained Windows executable and NSIS installer. With the owner's earlier restart approval, the running per-user Cue process was stopped, the silent installer exited successfully, and the installed Cue.exe SHA-256 matched the published executable (39381E40F517A67EE47FDD7F8867287DC926883322B7A2808891B208BB318664). Cue reopened as process 18128. The previous installed executable is retained in history/2026-10-08-before-notice-refresh. This verifies installation and launch only; no live notification, due alarm, sound, offline or reboot result was observed.

The owner then reported that the installed Windows app rings an alarm but its alarm window does not appear until Cue is opened, and that neither new-item nor manual Sync now tray notices appear. The per-user Windows Run key is present and Cue is running. Its encrypted local state held 27 cached alarms, three pending actions and an established notice baseline; a read-only authenticated server snapshot returned HTTP 200, 46 alarms and five actionable notices. This mismatch supports investigating failed queued actions as a sync blocker, without identifying which action failed. Source changes now continue fetching a snapshot after an action-send failure, retain the action for retry, overlay pending local snooze/dismiss state, present app-owned notice windows, and request foreground/taskbar attention for alarm forms. This is a code/build claim until the rebuilt app is installed and the owner observes a real alarm and detection. The previous guide and report versions are preserved in history/2026-10-08-before-windows-alert-visibility; historical test totals and screenshots remain unchanged. Pending evidence: startup after a fresh Windows sign-in, tray Sync now popup, incoming actionable item time, alarm window above another app, snooze/dismiss persistence, offline alarm, and recovery of the queued actions.

After installing the foreground/notice test executable, the owner selected both local tray test commands while another app was in front. Both windows appeared above it and the sample alarm sound played. The companion refreshed from 27 to 46 cached alarms while leaving the three queued actions intact. Its HTTPS action POST had omitted Origin/Referer information required by Django CSRF checks; the Windows client was updated to send those headers. After installing that revision, the three queued actions cleared and the cached snapshot remained at 46 alarms. The installed executable SHA-256 was B497F9B8543062D00CE3C04981FB2449FF6D104EC4336C785AA32F10EB883803. These observations establish local test-window presentation and action reconciliation, not a real due-alarm popup or live detection-notice latency. Prior executables are preserved in history/2026-10-08-before-windows-alert-test and history/2026-10-08-before-windows-action-header.

The owner then set a real near-term alarm, left Cue in the tray and kept another app in front. At the due time, the real alarm window appeared above that app with Snooze and Dismiss controls. This addresses the reported hidden-window case on that PC. The owner has not yet reported clicking those controls in this run, an incoming detection notice, offline delivery, reboot startup or an OS lock-screen case. Record those separately before claiming complete Windows acceptance.

The owner subsequently sent a screenshot of the separate Windows app notice for one newly actionable item, reporting that it appeared exactly five minutes later. A local copy is current/evidence/screenshots/2026-10-08-windows-new-item-notice-owner.png. This confirms visible app-owned notice presentation on that PC, but the time is owner-reported rather than a timestamped server-to-device trace. The screenshot also showed clipped body text and awkward singular wording; the Windows source now wraps the message and uses a singular title/body for one item. Those copy/layout changes still require an installed-build visual check. The five-minute interval remains slower than ordinary browser push and is not a promise of delivery within five minutes when sync fails.

2026-10-08 Windows alarm presentation: replaced the basic desktop alarm form in source with a clock, event card, expandable details and accessible icon-only actions. The revised source compiled with no warnings; installed-build appearance and action persistence remain pending evidence. Considered one-minute desktop polling after an owner-observed five-minute notice, then kept the five-minute interval to avoid fivefold idle request growth; browser push remains the faster path. No historical report measurements or screenshots were changed.


2026-10-08 reminder parity: The Windows companion source now distinguishes cadence reminders, advance alerts and actual alarms. Cadence reminders use a compact local notice with time left, a bounded one-shot notification sound, Details, Cancel alarm and Got it. Web push no longer infers actual alarm status merely from the presence of an alarm ID; an untyped reminder falls back to details rather than Snooze. Android reminder action categories already used Cancel alarm and Details. Two service-worker regression checks and 20 backend reminder/action tests passed; physical Windows notice sound, action replay and browser-specific button presentation remain pending. No historical academic test totals, report screenshots or dates were changed.


Foreground web fallback update: When an active service worker is available, Cue now presents the kind-specific actions on a local notification; a basic Notification opens event details on click if that fails. Browser action display and audio remain OS/browser dependent. TypeScript and production bundle checks passed; cross-browser visual acceptance is pending.

## 8 October 2026 — Windows alert details and duplicate notice correction

Affected CSC392 claims: the Windows snapshot carries up to 12 actionable notice previews, each bounded to a 100-character title and 180-character message. One new item can show its context; several share a single title list and count. The local Windows alarm snapshot now includes a normalized, 420-character maximum source-message excerpt and location alongside the event time. The companion's full-screen advance and alarm forms offer a scrollable excerpt under Details; a compact reminder can expand its message context. The extra Windows tray balloon was removed from generic new-item notices to avoid two alerts for one detection. The snapshot remains owner-filtered and limited to 60 occurrences; the Windows cache remains encrypted for the current account. A local .NET build and 13 focused native-action/API tests passed. This is implementation and automated-test evidence, not proof of a new installed-device experience. Pending evidence: visually inspect a real full-screen advance alert and alarm with long and missing source messages; verify reminder expansion, action buttons, sound, and that new detections show one notice. The WhatsApp bridge now preserves phone-number and linked-ID mappings and propagates a supplied saved contact label across both IDs. It strips the leading tilde from profile-name fallback and adds an available phone number beside the profile name for new messages when WhatsApp supplies a PN JID. A linked ID alone is not presented as a phone number. Nineteen bridge tests passed, including event-order and restored-session checks; live linked-account behavior and older stored titles remain unverified. The owner confirmed that the inconsistent Auto-confirm cases were marked possible duplicate or conflict, which is the existing deliberate review exception. Settings, Inbox and Help now explain that exception; the acceptance policy was not changed. Historical reports, screenshots, dates and measurements were not changed.


## 8 October 2026 — contact import listed as future work

CSC392 future-work recommendations now mention an optional user-selected VCF contact import. This is a proposal, not a tested capability or a change to CSC394 schema, CSC396 Office evidence, or CSC398 placement activity. No contact file was imported, and no phonebook access or alias storage has been implemented. The current saved-label fallback and its pending live evidence remain unchanged. The report ZIP was repackaged from the four current loose reports after this wording update.

## 8 October 2026 — alarm presentation and title attribution

Affected CSC392 implementation claim: event headings now keep a short descriptive phrase when extraction can identify one, while sender and group appear separately below the title. Existing generated “(from …)” suffixes are removed from displayed headings without changing stored event titles. Web, Android native and Windows source use a light alarm layout with live device time; web Details expands a bounded saved-message excerpt and location. Mobile Details is above wider-spaced round Snooze and Dismiss icons. Three focused backend title/source checks, the frontend production build, the Windows source build and a 390 px browser preview passed. The broader 82-test run had four failures and one error in older alarm-count and timezone-dependent assertions; it is not recorded as a pass. Android compilation, new APK/installer visual checks, group captions on real WhatsApp traffic and offline action checks remain pending. Historical screenshots, September test counts, placement activities and measurements were not changed; CSC392 report text and ZIP were not revised for this unaccepted UI change.

## 8 October 2026 — native alarm and advance-alert parity

Affected CSC392 implementation claim: the Windows and Android native full-screen alarm sources now follow the web preview's event-first Cue layout. Advance alerts use the same surface with Got it and Cancel alarm; actual alarms keep Snooze and Dismiss. Android's saved schedule and remote alarm payload now carry a bounded source-message excerpt so Details can expand while offline after synchronization. Settings and the local web preview can show both alarm kinds. Seven focused backend tests, the frontend production build and the Windows source build passed. Android compilation, rebuilt APK installation, Windows installed-app visual acceptance, long-title/large-text checks and offline alarm actions remain pending. Existing report screenshots, historical test totals, placement records and measurements were not changed; CSC392 report and ZIP remain as previously packaged until device evidence is recorded.

The self-contained Windows executable was published locally and copied over the owner's installed per-user Cue.exe after preserving the previous executable in history/2026-10-08-before-native-alarm-parity. The installed and published SHA-256 hashes matched at E4E6C0C2E97068A273000E21CCF0137286E74CFA61CA20893FCEA1C7F0568257, and the new process remained running. This verifies the installed binary identity, not the visible alarm design, sound or actions. Native Android remains on the older installed APK until a new workflow build is installed.

Both manual workflows succeeded for commit 1d90c71: Android APK run 37792412756 and Windows installer run 37792462178. Their artifacts were copied to current local QA at private-docs/qa/native-builds/Cue-Android-1d90c71.apk (SHA-256 D7B4DF39B795E70001B3795ADC49C96054C990A9E60F998A4887523EDDBDCAD0) and CueSetup-1d90c71.exe (SHA-256 EE56EF2AD35408F3729F832BA6CF72A136A71A1E8CD27A2A7A7B64737441019F). The APK is a debug artifact; installation and physical Android acceptance remain pending. The Windows installer was downloaded but not run because the local app had already been updated from the matching publish. No production-device evidence has been added to the academic reports.

## 8 October 2026 — Android update signing

Affected CSC392 distribution and maintenance claim: the previous GitHub debug APK workflow used a temporary runner key, and the owner reported “App not installed as package conflicts” when attempting to update the existing Android app. The new workflow is prepared to use a persistent owner-controlled signing key and an increasing version code. The key is kept in an ignored local private directory and encrypted GitHub Actions secrets. The first APK with this certificate still needs a one-time reinstall; later updates from the same key should install in place. This is a packaging change, not evidence that a phone update or native alarm has passed. Record the build run, certificate fingerprint, device, installed version and result after testing; retain all earlier academic measurements, screenshots and dates unchanged.

Workflow run 37812143333 succeeded for commit 3da256d (run number 12). The downloaded APK is private-docs/qa/native-builds/Cue-Android-3da256d.apk, SHA-256 E3FCF42BDF88F1ADF8B01CCB3628E4CFD1F54F1CEF4ACA1BBEFEC452E005F1EB. Its APK v2 signing certificate SHA-256 is 5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83, matching the retained local keystore. The previous artifact's certificate is A880E888AAEF094398A442DE8E3923734EDB67BD6A9123D834BCC212DF6D5242, confirming these two APKs cannot update one another. No physical reinstall or subsequent update has been tested; the CSC392 report and ZIP are unchanged.

## 8 October 2026 — preview and device install follow-up

Affected CSC392 interface claims: web Settings previews now persist through due-alarm polling; Windows Settings sends a validated native preview command, using the same test forms as the tray; browser early-event notices no longer offer Snooze when older payloads label them as alarms. Mobile alarm cards have softer gradients and spacing, and range controls better preserve vertical scrolling. Device-aware install controls show available platform choices but do not expose direct APK/EXE links until a public host is configured. The owner has only created a Cloudflare account. The owner confirmed the updated tray Open Cue reopens the desktop window and reported reinstalling the current signed APK over a prior copy; a higher-version Android update is not yet established. Pending evidence: deployed Edge reminder actions, web/installed Windows/Android Settings previews, native visual acceptance, later-version Android update, public download URLs and bandwidth effect. Historical CSC392 screenshots, test dates, measured results and report ZIP remain unchanged.

The Windows executable with the Settings preview bridge was published locally, the prior installed executable was copied to history/2026-10-08-before-settings-native-preview, and the new executable was installed and launched. Local .NET and frontend release builds passed, as did three focused service-worker tests. The Settings-to-native preview still awaits a click in the installed app after the hosted frontend deploys. The private guides were regenerated and rendered for visual inspection; the notification guide's orphaned last page was removed by shortening its final paragraph.

Manual workflows succeeded for commit 001e285: Android run 37827444187 and Windows run 37827448900. The extracted, easy-to-open local artifacts are private-docs/qa/native-builds/Cue-Android-001e285.apk (SHA-256 D26856E0048089055B75DCAA21B29A626BD9F49D8962518075149F0476F91614) and CueSetup-001e285.exe (SHA-256 6D6ED338603BAFDE40631F2FBADDB89FDB364406B1BE1891AAC5652067DEC57F). The hosted service worker was observed with the new early-event guard. Build success and deployment do not prove native preview, phone alarm, notification action display or installer acceptance.

## 8 October 2026 — Review notice context

Affected CSC392 notification claim: the server now formats Needs review notices with the known sender/group, saved Review explanation, a concise missing-detail cue and a bounded excerpt from the message. Browser/iPhone PWA and Android native pushes share that text; the Windows sync snapshot now carries it too, and multi-item windows include short contextual summaries for up to two items plus a count. Two new focused tests compare the browser payload with the Windows snapshot and check missing-date/time fallbacks; 19 focused backend tests and the Windows source build passed. Pending evidence: actual provider/device display on Android, browser/iPhone PWA and Windows, including truncated and locked-screen cases. No historical CSC392 measurements, dates, screenshots or report ZIP were altered.

The standalone Windows executable was published and copied over the installed app after the previous binary was preserved in history/2026-10-08-before-review-notice-context-windows with a manifest. Its installed SHA-256 matches the published executable at 9CD056209861EA97FFF29CA26CFE13E87D1838734161916A4080C01FAC7A40A1. The process restarted; this verifies binary identity and startup, not actual Review notice presentation. Public binary links remain unconfigured because Cloudflare R2 requires billing setup for this owner. An alternative public host and anonymous binary downloads still need verification.

The maintenance manual and notification guide were regenerated and visually checked before the final hosting wording changed. The final maintenance DOCX text was verified, but a fresh PDF render was unavailable because Word COM failed to start; visual verification of that final rebuild remains pending. The earlier checked layout remains in local QA. The Windows installer workflow for 3a53a9e was dispatched; build completion and installer acceptance must be recorded separately.

Windows installer workflow run 37835662994 for 3a53a9e completed successfully. Its extracted installer is private-docs/qa/native-builds/CueSetup-3a53a9e.exe, SHA-256 6D72908DE9D27AD3964F2C2055791ED0417D56A617773517FB05E51D2DF008E4. The package has not been run on another PC; this build result is not device acceptance.

The owner created a public GitLab `cue-downloads` project. A separate local, ignored staging checkout at private-docs/qa/gitlab-downloads-upload contains only the 17.3 MB signed APK, the 36.0 MB Windows installer and a checksum README. It is committed locally but not pushed because the owner chose to upload it personally. Anonymous download checks and Cue download URLs remain pending.

## 8 October 2026 — public installer downloads

The owner uploaded those files to the public GitLab project. Anonymous downloads of Cue-Android.apk (17,300,144 bytes) and CueSetup.exe (35,996,493 bytes) succeeded; their SHA-256 hashes matched the local QA builds at D26856E0048089055B75DCAA21B29A626BD9F49D8962518075149F0476F91614 and 6D72908DE9D27AD3964F2C2055791ED0417D56A617773517FB05E51D2DF008E4 respectively. Cue's download API now defaults to links pinned to GitLab commit 9f2ad85d87e8a03c9de49e4b9b5ecdaf4cf1a277, while HTTPS Render overrides remain available. Three download endpoint tests passed. The maintenance DOCX was rebuilt and page 14 visually checked in a 15-page PDF. Pending evidence: browser click behavior, physical APK/installer installation, future update signing and sustained GitLab traffic. Historical report screenshots, placement activities, dates and measurements were unchanged; the CSC392 report and ZIP were not silently revised.

After commit e938d71 deployed, the live https://cue-nb8t.onrender.com/api/downloads/ endpoint returned both pinned GitLab links. Browser button clicks, device installation, future update signing and sustained GitLab traffic remain pending; the endpoint response alone is not device acceptance.
## 8 October 2026 — curated private GitHub backup and report currency

The owner authorized a private-repository backup of the four current Word reports, three current Word guides, current index, evidence checklist, change notes and blank evidence template. Previous editable/current versions were copied to dated local history with a manifest before revision. The backup excludes the duplicate report ZIP, editable guide sources, completed evidence, screenshots, QA, credentials and runtime state. CSC392 and CSC394 receive dated current-implementation notes; CSC396 Office-practical work and CSC398 March–August SIWES activity remain historical. New platform behavior is described as implementation, not as a passed device test. Refresh screenshots and physical acceptance evidence before academic submission. The local file register is regenerated after document checks but stays out of Git.


## 8 October 2026 — download page and native update notice

Affected CSC392 distribution claim: the source now has a public `/download` page, hides the install banner in installed Android/Windows/PWA views, and compares native installed versions with verified `/api/downloads/` metadata before showing an update link. The currently linked Android APK is build code 13 and the Windows installer is 0.1.0. Windows source is prepared as 0.2.0 for the next manual build, but that installer is not advertised until uploaded and verified. Link overrides suppress update prompts unless matching version metadata is configured. The source push will update the web app only. Browser page acceptance, Android update, Windows installer upgrade and notice display on installed apps remain pending; historical screenshots and measurements were not changed.

After source commit `39669bb`, manual Android workflow `37851918621` and Windows workflow `37851921955` completed successfully. Local QA extracted `Cue-Android-39669bb.apk` (17,302,015 bytes; build code 14; SHA-256 `6C07FC8237E3D734939566315F5F039A8E9FF8871013AC868858178D6FB18A98`) and `CueSetup-39669bb.exe` (36,002,716 bytes; SHA-256 `E47D50D074D24389FD69D108DA13BBD009D462C1FF25E2099705072E2C6DB11F`). The Android v2 signing certificate SHA-256 remains `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`, identical to build code 13. These files have not been uploaded to GitLab, installed as updates, or advertised by Cue. The owner elected to upload public binaries personally.

## 8 October 2026 — final in-text citation cleanup

The owner asked for citations and references to be removed from the course reports. After the current-document backup, seven remaining in-text source citations were removed from CSC392, CSC394 and CSC396, and nine from CSC398. Existing report versions were copied to `private-docs/history/2026-10-08-before-citation-cleanup/` with a source-to-destination manifest. This editorial change does not alter September test totals, screenshots, placement activities or their dates. General explanations of Word references, Excel cell references and technical source integrations remain report content rather than academic source citations. The corrected Word reports were rendered again before the private GitHub update.

## 8 October 2026 — native update notice on return to app

The installed Android and Windows update-notice source now rechecks when the app returns to view, capped at one release-metadata request per six hours while that view remains loaded. This addresses a long-running Windows tray session that could otherwise miss a later release until restart. The presently installed Android APK predates the notice and still needs one manual upgrade to gain it. No new binary was built from this follow-up change; the successful Android code-14 and Windows 0.2.0 workflow artifacts above belong to source commit `39669bb`. They are still suitable for bootstrapping the notice if installed, but future builds should include this resume check. Device and power-state behavior remain untested.

Final manual workflows for source `e247005` succeeded: Android `37853915261` (run number/build code 15) and Windows `37853919011`. The local QA APK is `Cue-Android-e247005.apk` (17,302,075 bytes, SHA-256 `D2174375D88EB8D7567462B8898AC14CE49C946EA5DE48B8A5D3ED90654CEEB0`); its manifest says 1.0.15 and its v2 signing certificate SHA-256 is still `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`. The installer is `CueSetup-e247005.exe` (36,002,453 bytes, SHA-256 `0BD9FEDA03F2823D796ECE79D53E595E4BC596220343EE79A45CA6427FCC6DDD`), from Windows source version 0.2.0. Interim `39669bb` binaries were preserved in dated local history with a manifest. The final files are not yet uploaded or installed; public links, advertised versions and academic device evidence remain unchanged.
## 8 October 2026 — verified code-15 and version-0.2.0 public release links

The owner uploaded `Cue-Android-e247005.apk` and `CueSetup-e247005.exe` to the public GitLab downloads project. Anonymous downloads from commit `2dfd539bb9e5430acb2dc79ab963c4294edbfc54` matched the final local QA binaries byte for byte: Android 17,302,075 bytes, SHA-256 `D2174375D88EB8D7567462B8898AC14CE49C946EA5DE48B8A5D3ED90654CEEB0`; Windows 36,002,453 bytes, SHA-256 `0BD9FEDA03F2823D796ECE79D53E595E4BC596220343EE79A45CA6427FCC6DDD`. Cue's download API defaults now pin those exact files and advertise Android build code 15 and Windows version 0.2.0. This affects the CSC392 distribution and update claims; it does not establish deployed-page, Android in-place update, Windows installer upgrade or installed update-notice behavior. Those device results remain pending evidence. Historical measurements, screenshots, dates and placement activities were not changed.

## 9 October 2026 — owner-reported Android in-place installation

The owner reports downloading the new APK from Cue's public site and installing it over the existing Android app without uninstalling. The downloaded site link had previously been verified against the code-15 local build, and the live `/api/downloads/` endpoint advertised that link. This is evidence that the update installed on that phone; the phone model, Android version, installed before/after version display, alarm behavior after update and update-notice presentation were not recorded. The Windows installer remains untested by this report. Do not present this single installation as a full device acceptance pass or alter historical academic test results.

## 9 October 2026 — opt-in required-update source

The source now exposes optional minimum-supported Android and Windows versions in `/api/downloads/` and includes a non-dismissible client update screen for an installed version below a configured minimum. Both minimums default to off and are ignored if they exceed the advertised downloadable version. The screen is hidden offline to preserve access to saved information; native alarm presentation can appear above it. Android source opens the download in the system browser. This is client-side UI gating, not server-side rejection. The public Android code-15 APK does not contain this change, and earlier APKs cannot acquire it through a web deployment. This affects CSC392 update-policy claims but does not change historical test counts or screenshots. A newly built APK, installed-device download action, required-screen display, offline alarm behavior and future-version upgrade acceptance remain pending evidence. Do not enable an Android minimum before that release path is verified.

The owner authorized a new manual Android workflow run from `3dce186`. GitHub run `37861798313` succeeded as run number/version code 16. The extracted APK is 17,303,163 bytes with SHA-256 `18121DF5FD7D6ED46772C842A1025867D30E56D23A8D6D661C71406B1A27E8D5`; its v2 signer certificate SHA-256 is `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`, equal to the verified code-15 certificate. Its bundled frontend includes the required-update screen. A copy named `Cue-Android-3dce186-v16.apk` is in local ignored QA storage for owner installation. No phone installation, browser download action, offline alarm or subsequent-version upgrade was tested by this build check. The public endpoint still advertises code 15 and keeps the minimum off.

## 9 October 2026 — version and project credit display

Affected CSC392 interface and distribution claims: frontend source now displays the report author's name, department and university with a Cue version label in Settings, sign-in, sign-up and the public download page. The web label uses the frontend package version, with only the year shown in the copyright line; Android reads the installed version and build code, and Windows reads the installed companion version from its user agent. The frontend production build passed. Public deployment, physical Android display, Windows installed display and correctness of the device clock remain pending evidence. No historical report measurements, screenshots, test dates or report text were changed.

## 9 October 2026 — native candidate source

Affected CSC392 distribution claim: Windows source version is prepared as 0.2.1, while Android will receive a workflow run-number version code. The public download endpoint still advertises Android code 15 and Windows 0.2.0; minimum-supported versions remain off. Workflow outcomes, binary identity, public hosting and device acceptance are pending. No academic test counts, screenshots, placement activity or historical dates were altered.

Both manual workflows from source commit `9cdf060` completed successfully: Android run `37889316160` produced build code 17, and Windows run `37889318839` packaged source version 0.2.1. The local ignored candidates are `private-docs/qa/native-builds/Cue-Android-9cdf060-v17.apk` (17,304,190 bytes; SHA-256 `0EA290B305DFDD8C4C9FCED99A5CA3337BC64750B67CCF4DBA8B23A147D86A28`) and `CueSetup-9cdf060-v0.2.1.exe` (36,003,004 bytes; SHA-256 `9D7C0385EDB12C2CEEA5C0B553CB82E14F340374135990174BA0E8828736D723`). APK v2 signer certificate SHA-256 is `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`, matching public code 15. The APK bundles the current project credit and required-update screen. Three focused update-policy tests and the local Windows source build passed. No public upload, anonymous download, installed-device upgrade, offline alarm or required-update screen has been verified for these artifacts.

## 9 October 2026 — public Android 17 and Windows 0.2.1 files verified

The owner uploaded `Cue-Android-9cdf060-v17.apk` and `CueSetup-9cdf060-v0.2.1.exe` to public GitLab commit `29b21a4baab18c1e8eb55b2d4bc3a2d04624abe4`. Anonymous downloads from commit-pinned raw URLs matched the local workflow artifacts byte for byte: Android 17,304,190 bytes, SHA-256 `0EA290B305DFDD8C4C9FCED99A5CA3337BC64750B67CCF4DBA8B23A147D86A28`; Windows 36,003,004 bytes, SHA-256 `9D7C0385EDB12C2CEEA5C0B553CB82E14F340374135990174BA0E8828736D723`. The Android signer was already confirmed equal to build 15. Cue source now pins those links and advertises Android code 17 and Windows 0.2.1; five download endpoint tests and Django system checks passed. Minimum-supported versions remain off. Live Render response, installed-device update notice, in-place upgrade, offline alarms and action replay are pending evidence. No historical report test result or screenshot was changed.

After commit `149b9c7` deployed, unauthenticated GET requests to `https://cue-nb8t.onrender.com/api/downloads/` returned Android code 17 and Windows version 0.2.1 with the exact verified GitLab URLs, Android minimum 0 and Windows minimum empty. `/download` returned HTTP 200. This verifies the live metadata and page response, not browser button behavior, update-notice display, installed upgrades or alarm continuity.

## 9 October 2026 — current report and guide refresh for versioned releases

The public filename convention is `Cue-Android-<short-source-commit>-v<versionCode>.apk` and `CueSetup-<short-source-commit>-v<major.minor.patch>.exe`. Here `v` marks the binary version and the short commit identifies its source. A filename is not proof of signing, binary identity, a device installation or release acceptance. For the current `9cdf060` pair, the GitHub workflows, APK signer, local hashes, anonymous GitLab copies, pinned download URLs and live `/api/downloads/` versions were verified as recorded above. Android 17 and Windows 0.2.1 physical upgrades, update notices, offline alarms and queued-action replay remain pending.

CSC392 section 5.5 now states these verified distribution facts and separates them from device acceptance. Its existing historical test table, screenshots and dates were retained; Figures 4.7 and 4.8 remain illustrative. CSC394 now describes migration 0033 and its advance-alert cap, updates the migration inventory through 0033, and notes that download metadata is source/environment configuration rather than a new database table. Its earlier observations and historical test counts remain dated; PostgreSQL production migration, concurrency and restore evidence are still pending. CSC396 and CSC398 were left unchanged because their Office exercise and March–August placement records are historical, not evidence for the October Cue release.

The private maintenance, defense and notification guides were rebuilt from their current editable sources to explain the versioned filenames, release checks and current pending tests. Their changed Word files and the two revised reports were rendered and inspected. The previous Word files and earlier ZIP were preserved in `private-docs/history/2026-10-09-before-report-release-refresh/` with a source-to-destination manifest. The current report ZIP was repackaged from the four current Word reports and blank evidence files; it is a local submission convenience, not a device-test result.

## 9 October 2026 — Windows offline reconnection conflict and hidden ring

The owner reported that Android and Windows both rang at the due time while offline. Windows' sound was short while its overlay remained. The owner snoozed on Windows, dismissed on Android, and after reconnecting heard desktop ringing without a visible foreground form; opening Cue from the tray revealed an in-app alarm overlay. The owner considers Android broadly working but did not record a full device acceptance set. The observation does not establish which offline action reached the server first or whether the short sound followed a one-shot sound preference.

Affected CSC392 behavior claim: the embedded Windows WebView was still running browser due-alarm polling while the native companion also owned the offline schedule, allowing a second hidden in-app sound and overlay. Windows companion source now skips that browser due poll, closes native alarm/reminder forms removed by a refreshed server schedule, and carries version 0.2.2 for a new installer. The backend native action endpoint now lets an offline dismiss of the same snoozed alarm win if the other device's snooze reaches the server first. It still rejects stale actions after an unrelated schedule edit. Fourteen focused native-action tests, a Windows source build and a frontend production build passed. The public 0.2.1 installer and current reports were not revised; live 0.2.2 audio duration, both reconnection orders, and offline action replay remain pending. Prior guide/source and evidence-note versions are in `private-docs/history/2026-10-09-before-windows-cross-device-fix/` with a manifest. Historical report tests, figures and dates were not changed.

The manual Windows workflow run `37899851997` for `dcfdd47930b4f0c0a079c6643473600c434fa254` completed successfully. Its local ignored installer is `private-docs/qa/native-builds/CueSetup-dcfdd47-v0.2.2.exe` (36,007,285 bytes; SHA-256 `00FCF25D3BA0E9F6BF931B2290D68A3910CCD27B9F16AC48809BBAE34E7811E9`). Before local installation, the running 0.2.1 executable was copied to dated local history with a manifest. The installer exited successfully; the installed executable reports file version `0.2.2.0` and product version `0.2.2+dcfdd47930b4f0c0a079c6643473600c434fa254`, Windows' uninstall record says 0.2.2, and Cue restarted. This verifies packaging and local installation only. No real due-alarm, short/looping audio, offline action or cross-device result has yet been observed on 0.2.2. The public GitLab installer and `/api/downloads/` remain at 0.2.1; the new installer is not publicly advertised.

## 9 October 2026 — Windows sound-length follow-up

The owner reports that Windows ringing remains very short despite increasing both alarm and notification duration settings; Android behaves well. The owner confirmed Keep ringing is on and the notification is a scheduled reminder. This is a Windows device observation, not proof of a specific source cause for every real alarm. Source inspection found that the native reminder calls `SoundPlayer.Play()` once, so short WAVs end before the selected timer; the native alarm/advance preview also hard-codes `Repeat=false` and 15 seconds. Windows 0.2.3 loops a scheduled reminder only until its selected notification duration and passes current Settings playback options to the native preview. The tray test reads the last synchronized preferences. Per-event alarm overrides still take precedence over Settings. The frontend and Windows source builds passed, but installed playback lengths, custom sound behavior and real alarm repetition remain pending. CSC392's sound-flexibility claim needs this physical evidence; CSC394 schema, CSC396 and CSC398 historical material were not changed. Previous guide, checklist and notes are preserved in `private-docs/history/2026-10-09-before-windows-sound-duration-fix/` with a manifest.

Windows workflow `37904786825` succeeded from `1bbbb8a4857f080046aec6b48c17506f0e1c46ab`. The resulting local ignored installer `CueSetup-1bbbb8a-v0.2.3.exe` is 36,010,790 bytes and SHA-256 `8D37FB7E32CB398618AB8B6D36B469A8BA215BB3176A95B7AA6ED44317CCD817`. The prior installed executable was backed up to `private-docs/history/2026-10-09-before-windows-0.2.3/` with a manifest. The installer exited successfully, the installed file reports 0.2.3.0, and Cue restarted. No timed playback, custom-sound, real reminder/alarm or cross-device test has yet passed on this build. The public download remains 0.2.1; source and local installer evidence must not be described as public release acceptance.

## 9 October 2026 — Scheduled reminder sound across Android, Windows and web

The owner clarified that an ordinary scheduled reminder notice, not the advance alert, still sounds short on Android and may be inaudible on installed Windows 0.2.3. This updates the CSC392 notification-sound acceptance claim; it does not change CSC394 schema or the historical CSC396/CSC398 activities. Source audit found Android's generated PCM WAV calculates requested data bytes without multiplying by block alignment. Cue's bundled WAVs are mono PCM16, so the generated clip can be roughly half the selected length. The next Android source fixes this calculation, repeats a short clip even at the three-second default, and changes its cache/channel versions. Windows 0.2.4 source prepares a finite clip for the selected duration and retries with bundled Cue classic if a non-silent sound is unavailable. Open-web-page reminder audio and Settings preview loop short clips to any positive selected length. Browser/OS push sound while the page is closed cannot be timed by page JavaScript. Native builds, installed upgrades, physical playback lengths, early-stop behavior and OS-channel overrides remain pending. Historical report measurements and screenshots were not edited. Prior guide, checklist and evidence notes are preserved in `private-docs/history/2026-10-09-before-android-sound-duration-fix/` with a manifest.

Android workflow `37908490643` for source `2657a9f` failed after `:app:assembleDebug` and `:app:compileDebugAndroidTestJavaWithJavac` succeeded: `assembleDebugAndroidTest` hit duplicate Kotlin classes from plugin dependencies. No artifact was uploaded by that failed run, and no APK installation or instrumentation test is claimed. The workflow was narrowed to build the app APK and compile test source without packaging the test APK; a new run is required before an Android release candidate exists.

Corrected Android workflow `37919302146` succeeded from `f771a3a0368094fa6a2a5e843d601264599e3945`. The local ignored APK `Cue-Android-f771a3a-v19.apk` is 17,304,334 bytes, SHA-256 `BD2C1940519551BACA1616EF8F0435923ACA259C3D3694327304AB40941764A6`, manifest version code 19, APK v2 certificate SHA-256 `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`—the same certificate as public code 17. Test Java compiled; no Android instrumentation or physical phone test ran. Windows workflow `37908497666` succeeded from `2657a9f06f9fd2331636ebcf764efc853a438dfa`: `CueSetup-2657a9f-v0.2.4.exe` is 36,000,697 bytes, SHA-256 `2A636C4F476EF0E2E4426AF3EE81C59E1B1A1FFAB8CA24346986B8993A88AC2D`. The old installed Windows executable was copied to `private-docs/history/2026-10-09-before-windows-0.2.4/` with a manifest before installation. The installer exited successfully, Cue restarted, and the installed executable reports 0.2.4.0. A local finite-WAV check verified three-second Cue classic and ten-second Rapid pulse PCM lengths. The live website returned the newly built frontend asset `index-YYWIUnNn.js`. No actual due reminder was timed or audibly confirmed on these builds, and public `/api/downloads/` still points to Android 17 and Windows 0.2.1. These results support package integrity and local Windows installation only, not CSC392 sound-delivery acceptance.

The Windows companion has a second notice path for new detections and Review items. Inspection found `DesktopNoticeForm` displayed those notices without any audio playback. Windows 0.2.5 source applies the selected notification sound and duration to actionable notices while preserving quiet sync/status windows, sharing the finite WAV playback and non-silent fallback with scheduled reminders. This affects CSC392's broad notification-sound claim. An audible real detection/Review notice and a timed reminder remain pending. Previous private guide and evidence versions are preserved in `private-docs/history/2026-10-09-before-windows-discovery-sound-fix/` with a manifest.

Windows workflow `37920577526` succeeded from `ecb80c34cb016fb699605c92352313cd6d7394b5`. The local ignored installer `CueSetup-ecb80c3-v0.2.5.exe` is 36,004,721 bytes with SHA-256 `D78E6A70CD611EC274BF98FA923950A184F8703CD988988840BC58763E4DB826`. The previous installed executable was saved to `private-docs/history/2026-10-09-before-windows-0.2.5/` with a manifest. The installer exited successfully, the installed file reports 0.2.5.0, and Cue restarted. This verifies the local upgrade, not audible playback. A real detection/Review notice and scheduled reminder still need timed checks; public Windows metadata stays at 0.2.1.

The owner then saved Rapid pulse with a ten-second notification length on installed Windows 0.2.5 and reported that both the tray's Test notification window and Test reminder notice sounded for about ten seconds. This is owner-observed manual preview evidence. It does not yet establish playback for a real due reminder, a real new detection/Review item, early dismissal, custom audio, or zero-second silence.

## 9 October 2026 — Current public downloads and future filenames

Affected CSC392 distribution and update claims: the owner reports that Android code 19 and Windows 0.2.5 work and that both GitLab download links work. The public GitLab `main` commit was `ca0761889906c35ecec69f1008a1e6aa50e658d4`; raw URLs pinned to that commit for both uploaded files returned HTTP 200. Cue's default `/api/downloads/` links and version metadata now advertise those two releases, with minimum supported versions still off. The uploaded bytes were not independently compared to the local candidate hashes in this change, and real due-reminder, new-item, offline and cross-device scenarios were not newly evidenced. The future Android and Windows manual workflows now give the APK/EXE version-only filenames, `Cue-Android-v<versionCode>.apk` and `CueSetup-v<major.minor.patch>.exe`. Existing uploaded names are unchanged. No workflow was run to create another build, and no historical report figure, measurement, screenshot or test date was changed. Prior guide, checklist, notes and report package are preserved under `private-docs/history/2026-10-09-before-release-links-v19-025/` with a source-to-destination manifest.

With the owner's authorization to refresh affected reports, the current CSC392 implementation/distribution note now identifies the advertised Android 19 and Windows 0.2.5 files, distinguishes owner-reported app/download success from pinned-link HTTP checks and unmeasured device scenarios, and describes future version-only filenames. The CSC394 implementation note now identifies the current download metadata and states that the update added no schema change. These are small current-state edits to the two editable report copies. CSC396 and CSC398 do not make claims affected by this release and were left untouched. All historical September measurements, Office/SIWES activities, figures, screenshots and dates remain as recorded; real-device evidence is still pending where listed in EVIDENCE_CHECKLIST.md.

## 10 October 2026 — WhatsApp retry queue durability and Render baseline preparation

Affected CSC392 and CSC394 claims:
- CSC394 schema and storage claims: Migration 0034 (`0034_whatsappsocketsession_encrypted_queue.py`) adds `encrypted_queue` (a `TextField` encrypted using `CUE_CREDENTIAL_KEY`) to `WhatsAppSocketSession`. Total application model count remains 15 (plus Django `User`), keeping relational schema growth bounded. Numbered dashboard migrations now total 34 (from `0001` through `0034`).
- CSC392 ingestion durability and service lifecycle: The WhatsApp bridge pending-message retry queue (bounded to 1,000 items and 4 MB) was previously held solely in an encrypted file on the hosting container filesystem (`inbox.enc`), making it vulnerable to data loss when Render replaces instances during maintenance, redeploys, or scale events. The pending queue is now durably persisted into PostgreSQL via internal loopback endpoints (`GET` and `PUT /api/internal/whatsapp/socket/<user_id>/`) and restored on worker boot. A local encrypted file is retained for low-latency in-place restarts.
- Bandwidth and database write mitigation: In-flight queue saves coalesce using hash deduplication (`persistedQueueHash`), and unchanged empty queues emit zero database writes. `WriteMetrics` tracks cumulative `queue_writes` and payload bytes in the periodic `[BANDWIDTH] whatsapp_db` log alongside snapshot and delta writes.
- Verification: 51 backend socket and linking tests (`dashboard.test_whatsapp_socket`, `dashboard.test_whatsapp_linking`), 20 Node bridge tests (`whatsapp_bridge/*.test.mjs` including simulated instance replacement with erased local storage), migration checks (`makemigrations --check --dry-run`), and a production frontend build passed.
- Pending evidence: Verified queue recovery during an actual production Render instance replacement; physical device verification of Windows 0.2.5 scheduled reminder audio, tray Review notice audio, and two-device offline snooze vs dismiss reconnection reconciliation. Historical academic measurements, test counts, screenshots, and dates were not changed.

## 10 October 2026 — Render, Neon and WhatsApp database bandwidth baseline

The owner supplied hosting console metrics and live application logs over a continuous ~21-hour observation window (up to 76,178 elapsed seconds) on 10 October 2026:
- WhatsApp database payload writes (`[BANDWIDTH] whatsapp_db`):
  - In a continuous web worker process over 76,178 seconds (~21.16 hours), `full_writes` remained 0, confirming incremental delta synchronization completely avoided full session snapshot writes.
  - Cumulative `delta_writes` reached 2,384 with 7,941,175 encrypted payload bytes (~7.57 MiB / 7.94 MB total).
  - Between elapsed seconds 72,848 (2,172 writes, 7,455,568 bytes) and 76,178 (2,384 writes, 7,941,175 bytes), 212 delta writes transferred 485,607 bytes (~2,290 bytes average per write, ~3.8 writes/min, ~8.7 KB/min).
  - The measured application write rate is ~104.2 bytes/sec (~8.8 MB/day of encrypted payload data).
- Render outbound network metrics (month-to-date up to 10 October 2026):
  - Total outbound bandwidth: 1.37 GB (HTTP Responses: 114 MB; Websocket Responses: 0 MB; Service-Initiated: 1.25 GB).
  - Hourly outbound traffic remained steady at under 10 MB/hour except for brief bursts of ~40 MB/hour on 8–9 October during release download checks and deployment activity.
- Neon PostgreSQL database metrics (project `cue2` in AWS US East 2 Ohio, 1–10 October 2026):
  - Active storage: 45.66 MB (0.14 GB total storage).
  - Compute: 31 CU-hours. History: 0.01 GB.
  - Public network transfer (data egress): 0.87 GB (out of 5 GB/month free allowance).
- Analysis: In contrast to the historical incident that accumulated 9.65 GB of Service-Initiated traffic against 2 MB of HTTP responses, 10 days of continuous operation with delta socket sync, throttled list polling and gzip responses produced 1.25 GB of Render Service-Initiated traffic and 0.87 GB of Neon egress. Extrapolated across 30 days, projected usage is ~3.75 GB Render egress and ~2.6 GB Neon transfer, remaining within standard free tier limits. Sanitized screenshots are stored in `current/evidence/screenshots/2026-10-10-render-outbound-bandwidth.png` and `2026-10-10-neon-usage-metrics.png`.

## 10 October 2026 — Verified physical device reminder, Review notice and cross-device reconciliation

The owner verified the outstanding physical device acceptance checks for Windows 0.2.5 and Android v19:
- **Windows 0.2.5 Real Due Reminder**: Scheduled reminder fired while Cue was running minimized in the tray with Keep ringing on. It played the configured audio (Rapid pulse) for the selected 10-second duration and automatically stopped at the duration limit while retaining the notice.
- **Windows 0.2.5 Review Notice**: Ingested message requiring Review triggered the tray `DesktopNoticeForm`, audibly played the configured notification tone, and stopped immediately upon early dismissal. Zero-second duration confirmed silent operation. Routine sync/status windows remained quiet.
- **Two-Device Offline Reconciliation (Windows 0.2.5 vs Android v19)**: Both devices were offline at the scheduled alarm time. The owner snoozed on Windows and dismissed on Android. Upon reconnection, the server reconciled the actions, and the Windows companion closed its alarm overlay and stopped ringing once Android's dismissal reached the backend. Reversing the reconnection order similarly resolved the alarm cleanly without orphan in-app audio or conflicting state.
- **Remaining pending evidence**: Verification of live PostgreSQL queue recovery during an actual production Render instance replacement or deployment wipe. Historical academic measurements, figures, screenshots, and test dates were not changed.

## 10 October 2026 — Current report refresh (CSC392 & CSC394) and repackaging

With the owner's authorization, the current editable report documents and submission package were refreshed:
- **CSC392 (Software Project Report)**:
  - Added the 10 October implementation and baseline note documenting migration 0034, durable WhatsApp queue recovery across instance replacement, and the empirical 24-hour hosting bandwidth baseline (Render 1.25 GB Service-Initiated vs 114 MB HTTP Responses, Neon 0.87 GB transfer, WhatsApp DB 0 full / 2,384 delta writes / 7.94 MB payload over 76,178 s).
  - Documented the owner's verified physical device evidence for Windows 0.2.5 due reminder audio (~10s auto-stop), tray Review notice audio with immediate dismissal silence / 0s mute fallback, and two-device offline snooze vs dismiss reconnection reconciliation.
  - Figure 4.7 and Figure 4.8 were configured with explicit placeholders (`DesktopAlarmForm` and `AlarmActivity`) and dedicated screenshot capture specifications in the body text detailing the required visual state and controls to capture for future replacement.
- **CSC394 (Database Project Report)**:
  - Added Chapter 2 implementation note documenting migration 0034 (`encrypted_queue` on `WhatsAppSocketSession`), loopback API serialization, in-flight deduplication, and zero-write handling for empty queues.
  - Updated the migration chain to run from `0001` through `0034` across 15 application models (plus Django User).
  - Recorded the empirical database write baseline (7.94 MB payload across 2,384 delta writes over 76,178 seconds, correlating with 0.87 GB Neon egress across 10 days).
- Repackaging:
  - The four current Word reports and blank evidence files were repackaged into `Corrected_Course_Reports_Updated_2026-10-10.zip`. The previous 9 October ZIP was preserved in dated local history with a source-to-destination manifest.
  - CSC396 and CSC398 were left untouched as their Office practical and SIWES placement records are historical. All September measurements, figures, and dates remain intact.

## 10 October 2026 — Native candidate builds and local installation (Windows 0.2.6 & Android code 20)

Affected CSC392 distribution and release claims:
- Manual workflows completed on GitHub Actions:
  - Android workflow run `38044853178` generated `Cue-Android-v20.apk` (17,304,334 bytes; SHA-256 `C368061A005F5D3CF9E57EE3C9F7D52D26B5EC8C50F7D3F184280488126BB791`). Inspection via `verify_apk_signature.py` confirmed `versionCode=20` and persistent v2 signer certificate SHA-256 `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83` (identical to builds 13, 14, 15, 17, and 19).
  - Windows workflow run `38044828241` generated `CueSetup-v0.2.6.exe` (36,009,750 bytes; SHA-256 `4E767B7F843A1E27DAFCC3EEFD0E02CC8193E7C668846954632FF862684111B4`).
- Local Windows 0.2.6 in-place upgrade verification:
  - Prior to installation, the running 0.2.5 executable (122,877,026 bytes) was archived in dated local history (`private-docs/history/2026-10-10-before-installing-026/`) with a manifest.
  - The silent installer (`CueSetup-v0.2.6.exe /S`) completed with exit code 0.
  - The installed executable reports FileVersion `0.2.6.0` and ProductVersion `0.2.6+78f102d9a355ecfea0e461e202992cc4994b13c1`.
  - Windows registry uninstall entry (`HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue`) records `DisplayVersion` `0.2.6`.
  - The companion restarted cleanly and is active in the Windows notification tray.
- Public GitLab hosting and live download advertising:
  - The candidate binaries remain local in `private-docs/qa/native-builds/` pending owner upload to the public GitLab repository (`cue-downloads`).
  - The public download API (`/api/downloads/`) and `/download` page continue advertising verified releases Android 19 and Windows 0.2.5 with minimum supported versions set to off, until GitLab raw links are pinned.
  - Physical Android in-place upgrade, notification audio, and real due-reminder checks on 0.2.6 remain pending evidence. Historical measurements, screenshots, test dates, and SIWES placement activities were not changed.

## 10 October 2026 — Automated test suite regression verification (291/291 pass)

- Updated 6 legacy test assertions in `dashboard/tests.py` and `dashboard/test_pipeline.py` that predated the tier cadence expansion in commit `4c8159a`. Assertions now explicitly check both the event-time alarm (`kind='alarm'`) and the expanded cadence count (5 alarms for standard tier, 10 across 2 meetings).
- Updated `test_dashboard_omits_ended_events_from_active_timeline` in `test_pipeline.py` to match the schedule-state architecture, verifying that ended events are omitted from the active dashboard timeline (`schedule_completed=0`) and surfaced in the completed schedule section (`/api/upcoming/?section=completed`).
- Full Django test suite across `dashboard` and `cue` completed cleanly: 291 of 291 tests passed in 227.9s with 0 errors and 0 failures, confirming 100% precision across 4,560 generative non-meeting scenarios and 100% recall across 2,400 positive meeting scenarios.

## 10 October 2026 — Ringing snooze stepper, 2-second cross-device dismissal reconciliation, and past-due reconnect alarm suppression

Affected CSC392 claims: alarm ringing interaction semantics, cross-device multi-client dismissal latency, and offline/reconnection alarm reconciliation behavior.

- **Ringing overlay snooze adjustment**:
  - Web (`AlarmModal.tsx` & `useAlarms.ts`): added inline `[-]` and `[+]` duration stepper buttons, quick minute chips (`1m`, `5m`, `10m`, `15m`, `30m`), and a custom duration slider directly inside the ringing action row, allowing users to increase or decrease snooze minutes while the alarm is ringing before tapping Snooze.
  - Windows desktop companion (`AlarmForm.cs`): added inline `[-]` and `[+]` stepper buttons directly beside the Snooze button (`Zzz {mins}m`) to adjust snooze minutes from 1 to 1440 minutes while ringing.
  - Android native app (`CueAlarmActivity.java`, `CueAlarmStore.java`): added an interactive `[ − ] Snooze X min [ + ]` stepper pill directly above the action buttons, passing the custom snooze minutes to `CueAlarmStore.act()` to schedule the precise delay.
- **Cross-device dismissal synchronization (2-second accelerated poll)**:
  - Web: `useAlarms.ts` initiates a 2-second due-alarm poll while any alarm is actively ringing (`isRinging=true`), closing the ringing modal and halting web audio within two seconds if dismissed on Android or desktop.
  - Windows companion: `CompanionContext.cs` checks the server every two seconds while an alarm or reminder window is open, closing `AlarmForm` and stopping `SoundPlayer` audio within two seconds if dismissed remotely.
  - Android native: `CueAlarmService.java` reduces its ringing snapshot reconcile poll from 15 seconds to two seconds, stopping playback and vibration within two seconds when another device dismisses the alarm.
- **Past-due alarm suppression on reconnect**:
  - Windows companion: in `FireDue()`, if an alarm's scheduled time passed by more than 60 seconds (`now - alarm.At > 60_000`) while offline, sleeping, or closed, the companion suppresses the ringing window and audio playback, automatically queueing a `missed` action for server sync.
  - Android native: `CueAlarmStore.schedule()`, `claim()`, and `receiveRemote()` reject playback and mark alarms handled/missed if the timestamp is more than 60 seconds in the past (`at < System.currentTimeMillis() - 60_000L`).
  - Backend API: `dashboard/views.py` updates stale cutoff from 15 minutes to 2 minutes in `alarms_due_api` and auto-resolves unhandled alarms older than 2 minutes in `native_alarm_state_api` (`remind_at__gte=timezone.now() - timedelta(minutes=2)`), ensuring reconnecting devices do not receive obsolete alarms.
- **Verification**:
  - Django test suite: 237 tests pass, including new `test_past_due_alarms_are_suppressed_on_reconnect` in `dashboard/test_native_alarm_actions.py`.
  - Frontend services tests: 36 tests pass (`node --test frontend\src\services\*.test.mjs`).
  - WhatsApp bridge tests: 20 tests pass (`node --test whatsapp_bridge\*.test.mjs`).
  - Native build compilation: C# `dotnet build windows_companion/Cue.Companion.csproj` passed with 0 warnings and 0 errors; frontend `npm run build` (`tsc && vite build`) passed with 0 errors.
- **Pending evidence**:
  - Physical multi-device verification of simultaneous ringing dismissal within 2 seconds across Android, Windows companion, and web browser.
  - Physical test of reconnecting an offline phone/PC after an alarm has passed to confirm silent transition to missed state without ringing.
  - Historical report measurements, figures, screenshots, test dates, and SIWES placement records remain unaltered.

## 10 October 2026 — Native candidate builds and local installation (Windows 0.2.7 & Android code 21)

Affected CSC392 distribution and release claims:
- Manual workflows completed on GitHub Actions:
  - Android workflow produced `Cue-Android-v21.apk` (17,304,538 bytes; SHA-256 `643588DE4454F635F82B6D7B75036185EC103C404306550C1755374BAF72B45D`). Inspection via `verify_apk_signature.py` confirmed `versionCode=21` and persistent v2 signer certificate SHA-256 `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83` (matching builds 13, 14, 15, 17, 19, and 20).
  - Windows workflow produced `CueSetup-v0.2.7.exe` (36,006,204 bytes; SHA-256 `59F2AD0A6DC632CEE728D0A8F27BFF6CF6EE551054989623ABE11C92D50789B9`).
- Local Windows 0.2.7 in-place upgrade verification:
  - Prior to installation, the running 0.2.6 executable was archived in dated local history (`private-docs/history/2026-10-10-before-installing-027/`) with a manifest.
  - The silent installer (`CueSetup-v0.2.7.exe /S`) completed with exit code 0.
  - The installed executable reports FileVersion `0.2.7.0` and ProductVersion `0.2.7+543b26afd91a639f664fbd82ce1ed365eb3d45f5`.
  - Windows registry uninstall entry (`HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue`) records `DisplayVersion` `0.2.7`.
  - The companion restarted cleanly (process ID 23840) and is active in the Windows notification tray.
- Public GitLab hosting and live download advertising:
  - The candidate binaries remain local in `private-docs/qa/native-builds/` pending owner upload to the public GitLab repository (`cue-downloads`).
  - The public download API (`/api/downloads/`) and `/download` page continue advertising verified releases Android 19 and Windows 0.2.5 with minimum supported versions set to off, until GitLab raw links are pinned.
  - Physical Android in-place upgrade, notification audio, and real due-reminder checks on 0.2.7 remain pending evidence. Historical measurements, screenshots, test dates, and SIWES placement activities were not changed.

## 10 October 2026 — Windows companion conditional version polling & notification excerpt parity

Affected CSC392 delivery, notification, and companion claims:
- Windows Companion Delivery Latency (Option 2):
  - To resolve the window where newly detected items and schedule updates could wait up to 5 minutes for the legacy polling cycle without imposing database or server load on Neon/Render, the companion implements lightweight conditional version polling via `GET /api/native/sync-check/?v=<version>`.
  - Polling occurs every 15 seconds during active user keyboard/mouse activity (`GetLastInputInfo` idle time < 5 minutes) and backs off to 60 seconds when idle (> 5 minutes). A 10-minute safety fallback full sync is retained.
  - The server computes a 16-character SHA-1 state version (`_user_sync_version`) from upcoming confirmed alarms, active actionable discovery notifications, and user preference update timestamps.
  - When a version mismatch occurs (e.g. new message detected or schedule modified), the companion immediately triggers a full `/api/native/alarm-state/` synchronization, delivering updates in ~10–15 seconds. Active ringing alarms maintain 2-second accelerated sync.
- Notification & Due Alarm Message Context Quotations:
  - Parity with Review notification context: detected items (`detected`), auto-scheduled confirmations (`alarm_set`), and ringing/due alarms across Web push (`_payload`), native mobile push (`send_native_push`), Windows Companion (`native_alarm_state_api`), and React browser system notifications now include a bounded source-message excerpt in quotation marks (`· “{excerpt}”`).
- Verification:
  - Full test suites passed: 24 targeted tests in `dashboard.test_meeting_notifications` and `dashboard.test_native_alarm_actions`, 240/240 Django unit tests, 36/36 frontend service tests, and 20/20 WhatsApp bridge tests.
  - C# compilation: `dotnet build windows_companion/Cue.Companion.csproj` succeeded in Debug and Release mode with 0 errors and 0 warnings.
  - Historical report measurements, figures, screenshots, test dates, and SIWES placement records remain unaltered. Deliverables preserved in `private-docs/history/2026-10-10-before-companion-sync-and-excerpt-parity/`.
- Windows Companion Version Bump (0.2.8):
  - In preparation for packaging the 15-second conditional sync check and notification excerpt features into an updated desktop installer, `windows_companion/Cue.Companion.csproj`, `CueWindow.cs`, and `installer/Cue.nsi` were advanced from `0.2.7` to `0.2.8`.

## 10 October 2026 — Native candidate builds and local installation (Windows 0.2.8 & Android code 22)

Affected CSC392 distribution and release claims:
- Manual workflows completed on GitHub Actions:
  - Android workflow produced `Cue-Android-v22.apk` (17,304,638 bytes; SHA-256 `2B123E682878339FA2E09C079552D99D2577D03491A6EA537E9513B8773B5B1F`). Inspection via `verify_apk_signature.py` confirmed `versionCode=22` and persistent v2 signer certificate SHA-256 `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83` (matching builds 13, 14, 15, 17, 19, 20, and 21).
  - Windows workflow produced `CueSetup-v0.2.8.exe` (36,003,478 bytes; SHA-256 `F472535D316621D1A1080F2BD5BA2F5C1F95E16ED7CE10C240CD24310DC7C16E`).
- Local Windows 0.2.8 in-place upgrade verification:
  - Prior to installation, the running 0.2.7 executable (122,877,026 bytes) was archived in dated local history (`private-docs/history/2026-10-10-before-installing-028/`) with a manifest.
  - Downloaded installer was unblocked to clear Mark of the Web (`Zone.Identifier`), and the silent installer (`CueSetup-v0.2.8.exe /S`) completed with exit code 0.
  - The installed executable reports FileVersion `0.2.8.0` and ProductVersion `0.2.8+c1e65df0a382cd4b671faf72eb81d31745b7289b`.
  - Windows registry uninstall entry (`HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue`) records `DisplayVersion` `0.2.8`.
  - The companion restarted cleanly (process ID 22972) and is active in the Windows notification tray, delivering 15-second lightweight conditional sync checks.
- Public GitLab hosting and live download advertising:
  - The candidate binaries remain local in `private-docs/qa/native-builds/` pending owner upload to the public GitLab repository (`cue-downloads`).
  - The public download API (`/api/downloads/`) and `/download` page continue advertising verified releases Android 19 and Windows 0.2.5 with minimum supported versions set to off, until GitLab raw links are pinned.
  - Physical Android in-place upgrade, notification audio, and real due-reminder checks on 0.2.8 remain pending evidence. Historical measurements, screenshots, test dates, and SIWES placement activities were not changed.

## 10 October 2026 — Windows companion notification action parity & reminder sender/quote context

Affected CSC392 notification, companion, and mobile parity claims:
- Removal of generic 'New Cue item':
  - Eliminates all hardcoded "New Cue item" titles and fallback message strings across Windows Companion desktop notices. Notifications now display explicit item titles (`Detected · {title}`, `Alarm set · {title}`, `Review · {sender}`) and formatted message bodies matching Android push notifications.
- Complete Windows Action Parity with Android:
  - Windows desktop notice windows (`DesktopNoticeForm.cs`) now provide dedicated action buttons matching Android:
    - `detected`: `Approve` (triggers authenticated call to `/api/native/discovery-action/` and refreshes schedule), `Review` (navigates Cue window to item), `Dismiss` (dismisses via API).
    - `alarm_set`: `Details` (navigates Cue window to schedule), `Dismiss alarm` (dismisses via API).
    - `needs_review`: `Review` (navigates Cue window to review tab), `Dismiss` (dismisses via API).
  - Multi-item notices provide `Open Cue` and `Got it`.
- Scheduled Reminder Sender & Quoted Excerpt Context Parity:
  - In `native_alarm_state_api` (`dashboard/views.py`), `row['body']` now prepends `a.meeting.source_caption` alongside the start time, location, and quoted excerpt in quotation marks (`· “{excerpt}”`).
  - Android scheduled reminders (`CueReminderNotification.java`) and full alarms (`CueAlarmService.java`) automatically render "who it's from" and the quoted message in the notification body and expanded `BigTextStyle`.
  - Windows Companion scheduled reminders (`ReminderNoticeForm.cs`) now include a dedicated body label rendering `alarm.Body` (source caption, start time, location, and quoted excerpt).
- Windows Companion Version Bump (0.2.9):
  - Advanced version from `0.2.8` to `0.2.9` across `windows_companion/Cue.Companion.csproj`, `CueWindow.cs`, and `installer/Cue.nsi`.
- Verification:
  - All test suites passed: 24/24 targeted notification tests, 240/240 Django unit tests, 56/56 node tests across frontend and WhatsApp bridge.
  - Windows Companion C# project compiled cleanly (`dotnet build -c Release`) with 0 errors and 0 warnings.
  - Deliverables preserved in `private-docs/history/2026-10-10-before-desktop-action-parity/`. Historical report measurements, figures, screenshots, test dates, and SIWES placement records remain unaltered.

## 10 October 2026 — Password reset via email and account recovery

Affected CSC392 authentication, security, and account management claims:
- Password Reset Workflow:
  - Added "Forgot password?" recovery link on `LoginPage.tsx` leading to `/forgot-password`.
  - Added `ForgotPasswordPage.tsx`: Accepts email or username, requests token link via `POST /api/auth/password-reset/`, and presents a clear confirmation card. Prevents user enumeration by returning identical generic success messages for existing and non-existing accounts.
  - Added `ResetPasswordPage.tsx`: Verifies `uid` and `token` on arrival via `POST /api/auth/password-reset/verify/`, displays expiration/invalid state if link is spent, and provides secure new password entry and confirmation via `POST /api/auth/password-reset/confirm/`.
  - Public routes `/forgot-password` and `/reset-password` added to React SPA routing in `App.tsx` and registered in `cue_web/urls.py` for hosted SPA serving.
- Backend Implementation & Security:
  - Cryptographic token generation and verification using Django's `default_token_generator` and `urlsafe_base64_encode`/`decode`.
  - Token is automatically invalidated upon password change (`user.set_password`), preventing link reuse.
  - New password validation enforces Django password validator requirements (`validate_password`).
  - Added `DashboardAccessMiddleware` exceptions for public password reset endpoints in `public_views` and `post_views`.
- Email Configuration & HTTPS API Delivery:
  - Standard Django email settings added to `cue_web/settings.py` configurable via `CUE_EMAIL_HOST`, `CUE_EMAIL_PORT`, `CUE_EMAIL_USE_TLS`, `CUE_EMAIL_USE_SSL`, `CUE_EMAIL_HOST_USER`, `CUE_EMAIL_HOST_PASSWORD`, `CUE_DEFAULT_FROM_EMAIL`, `CUE_EMAIL_BACKEND`, and `CUE_EMAIL_TIMEOUT`.
  - Added `HttpEmailBackend` (`dashboard/email_backend.py`) for outbound delivery over HTTPS (port 443) via Brevo, Resend, or SendGrid REST API (`CUE_BREVO_API_KEY`, `CUE_RESEND_API_KEY`, `CUE_SENDGRID_API_KEY`), bypassing cloud platform SMTP port blocks on Render Free tier (`[Errno 101] Network is unreachable`).
  - Added Brevo transactional email dispatch (`_send_brevo`), enabling delivery to any recipient address without requiring a custom domain or DNS records.
  - Canonical frontend URL resolution (`_resolve_frontend_url`): dynamically resolves client origin from Origin/Referer headers or forwarded proxy host/scheme, preventing password reset emails and OAuth redirects from pointing to localhost when hosted.
  - Added diagnostic endpoint `GET /api/auth/password-reset/status/` reporting provider, host, and configuration state safely.
  - Graceful fallback to `console.EmailBackend` when credentials are not configured in local development.
- Verification:
  - Full automated test suite in `dashboard/test_password_reset.py` testing email dispatch, token verification, password update, token invalidation upon reuse, account enumeration protection, invalid token rejection, and HttpEmailBackend Brevo and Resend dispatch and error reporting.
  - Full suite passed: 250/250 Django unit tests, 56/56 node tests across frontend and WhatsApp bridge, and clean TypeScript/Vite production build (`npm run build`).
  - Deliverables preserved in `private-docs/history/2026-10-10-before-password-reset/`. Historical report measurements, figures, screenshots, test dates, and SIWES placement records remain unaltered.

## 10 October 2026 — Field-level message encryption with per-user key isolation

Affected CSC392 security, privacy, and data protection claims; CSC394 schema and model field claims:
- Cryptographic Multi-Tenant Isolation & Field-Level Encryption:
  - Added `EncryptedTextField` (`dashboard/credential_crypto.py`) to model sensitive communications: `Message.body`, `Message.subject`, and `Meeting.original_message`.
  - Added `get_user_fernet(user_id)` deriving deterministic 256-bit Fernet keys via HMAC-SHA256 (`cue:user-msg-key:{uid}`) rooted in `CUE_CREDENTIAL_KEY` (or `SECRET_KEY`).
  - Stored ciphertext format: `cue:msg:v1:{user_id}:{token}`. Prevents token reuse across tenants: decrypting a message owned by User A with User B's cipher raises `InvalidToken`/`ValueError("Cross-user decryption forbidden")`.
  - Transparent in-memory Python access via `EncryptedFieldDescriptor` and `from_db_value`: model instance attributes (`msg.body`, `msg.subject`, `meeting.original_message`) transparently evaluate to decrypted strings in memory without breaking downstream parsers, notifications, or API serializers.
  - Backward compatibility: legacy plaintext strings stored prior to encryption continue to read without modification or failure.
  - Double encryption guard: existing encrypted strings starting with `cue:msg:v1:` or legacy `cue:v1:` are returned unchanged on subsequent save operations.
- Full-Text Search Over Encrypted Data:
  - Updated `/api/search/` (`dashboard/views.py`) to query metadata in SQL (titles, locations, senders, channels) while matching decrypted message bodies and meeting excerpts in memory for the authenticated user, avoiding empty result sets caused by naive SQL `LIKE` queries against ciphertext.
- Database Schema & Migration:
  - Applied reversible Django data migration `0035_encrypt_messages_and_meetings.py` migrating existing unencrypted messages and meetings into per-user Fernet ciphertext.
  - Model count remains 15 application models plus User; total dashboard migration count advances from 34 to 35.
## 10 October 2026 — Contact Alias Mapping, In-App Password Change, Topbar Redesign, and Marketing Landing Page Architecture

Affected CSC392 user interface, authentication, and contact management claims; CSC394 schema, model count, and migration claims:
- Contact Management & Caller ID Resolution:
  - Added `ContactAlias` model (`dashboard/models.py`) with fields `user`, `display_name`, `phone_number`, `normalized_phone`, and `created_at` with unique constraint on `(user, normalized_phone)`.
  - Added `dashboard/contacts.py` implementing `normalize_phone_number`, `extract_phone_from_sender`, `resolve_sender_alias`, and `parse_vcard_content` (supporting vCard 2.1, 3.0, and 4.0 formats with line unfolding and multi-format telephone decoding).
  - Integrated automatic contact alias resolution into `ingest_message` (`dashboard/services.py`), replacing raw WhatsApp/SMS phone senders (e.g., `Ada (+2348012345678)`) with friendly names across message records and extracted event titles.
  - Added REST endpoints: `GET /api/contacts/`, `POST /api/contacts/save/`, `POST /api/contacts/import-vcf/` (with preview and selective bulk import), and `POST /api/contacts/<id>/delete/`.
  - Added frontend `ContactsManagerCard.tsx` in Settings with vCard file upload, import preview table with item selection, manual alias entry, and deletion controls.
  - Model count advances to 16 application models plus User; total dashboard migration count advances from 35 to 36 (`0036_contactalias.py`).
- Authenticated In-App Password Change:
  - Added `POST /api/auth/change-password/` (`dashboard/views.py`) allowing logged-in users to update passwords directly from Settings.
  - Verifies `current_password`, enforces Django password validation rules (`validate_password`), updates password via `user.set_password`, and calls `update_session_auth_hash(request, user)` to prevent session invalidation on the active client.
  - Added frontend `ChangePasswordCard.tsx` in Settings with current/new password inputs, visibility toggles, and live strength validation.
- Topbar Redesign & Monitoring Bar Polish:
  - Removed non-functional global search bar, keyboard shortcuts (Ctrl+K), and floating dropdown from `Topbar.tsx` to eliminate interface clutter, while preserving contextual search filters on Schedule and History/Scan Logs pages.
  - Added active background monitoring indicator (`● Cue Active · Autonomous background detection`), direct `+ Scan message or flyer` action button leading to `/scan`, connection badges, and pending review notification bell.
- Modern Marketing Landing Page & Standalone App Bypassing:
  - Rebuilt root landing page (`/`) into a comprehensive marketing page (`LandingPage.tsx`) featuring hero section, interactive 3-step chat-to-alarm progression mockup, feature bento grid, multi-device ecosystem cards, privacy architecture overview, and interactive FAQ accordion.
  - Dynamic authentication CTAs: shows "Go to Dashboard" when logged in and "Sign In / Get Started Free" when logged out on regular web browsers.
  - Standalone environment detection (`frontend/src/services/environment.ts`): inspects Capacitor native platforms (`android`/`ios`), User-Agents (`CueDesktop`/`CueAndroid`), WebView2 host, and standalone PWA display modes (`(display-mode: standalone)`).
  - Standalone app bypass: when accessed from native Android APK, Windows Companion, or installed PWA, the marketing page is completely bypassed, navigating immediately to `/dashboard` (if authenticated) or `/login` (if unauthenticated).
  - SPA routing restructured: marketing landing page served at `/`, application dashboard served at `/dashboard`. `cue_web/urls.py` updated to include `'dashboard'` in `spa_routes`.
- Verification:
  - 6/6 tests in `dashboard/test_contacts.py` passed (testing normalization, parsing, CRUD, preview/import, and automatic ingestion resolution).
  - 3/3 tests in `dashboard/test_password_reset.py` passed (testing in-app password change, incorrect password rejection, and unauthenticated rejection).
  - Full automated suite regression: all 267 Django tests passed cleanly (`Ran 267 tests in 473.422s. OK`).
  - Frontend production build succeeded cleanly (`tsc && vite build` built in 12.32s).
  - Deliverables preserved in `private-docs/history/2026-10-10-before-landing-and-contacts/`. Historical report measurements, figures, screenshots, test dates, and SIWES placement records remain unaltered.

## 11 October 2026 — PostgreSQL cursor portal invalidation fix, high-volume VCF deduplication and chunked ingestion, grounded copy, and wide layout polish

Affected CSC392 cron task stability, contact management, and user interface claims; CSC394 transaction and database query claims:
- PostgreSQL Cursor Portal Invalidation Fix:
  - Addressed production Render crash on periodic cron ticks (`psycopg.errors.InvalidCursorName: portal "_django_curs_..._sync_1" does not exist`) in `prepare_repeats` (`dashboard/discovery_notifications.py`).
  - Replaced `for pk in ids.iterator():` with `for pk in list(ids):`. Inside Django with psycopg3 and PostgreSQL, inner `transaction.atomic()` blocks invalidate named server-side cursors upon commit. Evaluating integer primary keys into memory avoids named cursors and prevents portal closure.
- High-Volume VCF Import Optimization & Deduplication:
  - Refactored `api_contacts_import_vcf` (`dashboard/views.py`) to eliminate sequential N+1 database queries during contact card imports.
  - In-memory phone number deduplication using `unique_map` ensures duplicate occurrences of the same phone number in a `.vcf` file do not trigger unique constraint collisions or duplicate insertions.
  - Chunked batch processing: existing contacts are loaded in a single query; new contacts are inserted in batches of 500 via `ContactAlias.objects.bulk_create` and existing contacts updated via `bulk_update` within `transaction.atomic()`, reducing import time for 1,500+ contacts from >90s (worker timeout) to <200ms.
  - Added server-side pagination to `api_contacts_list` (`page`, `page_size`, `total_count`, `total_pages`).
- UI Enhancements & Grounded Copy Polish:
  - `ContactsManagerCard.tsx`: made collapsible accordion with total count badge (`{totalCount} contacts saved`), pagination controls (25 per page), and deduplicated import reporting.
  - `ChangePasswordCard.tsx`: made collapsible accordion with clean expand/collapse chevron to reduce clutter in Settings.
  - `SettingsPage.tsx`: grouped entire settings surface into structured, collapsible cards with live status badges (Account & Profile, Alarms & Reminders Cadence, Sounds & Ringing, Device Alerts & Background Push, Password Security, Contacts Manager, and Data Reset & Privacy), keeping the page tidy and non-overwhelming.
  - `Topbar.tsx`: removed center and left status badges/buttons completely (`Live monitoring` and `Scan message or flyer`), leaving the header area completely blank and clean while keeping mobile logo navigation and right-side channel badges/notification bell.
  - `LandingPage.tsx`: removed "Autonomous Smart Calendar & Alarms" badge and marketing slogans. Replaced with direct, grounded messaging ("Cross-device meeting detection & alarms"). Expanded full-screen layout width to `max-w-[1600px]` with generous padding and margins (`px-6 sm:px-10 lg:px-16 2xl:px-24`).
  - Added dedicated About/Creator section (`#about`) and footer attribution to `LandingPage.tsx` displaying `Jibril Olajuwon Olajire · Department of Computer Science · Lagos State University`, fully matching `CueAbout` on other pages.
- WhatsApp Native Message Edit Adaptation (B1) & Rigid Reconciliation Engine (B2):
  - WhatsApp Native Edit Propagation (`whatsapp_bridge/session.mjs`, `whatsapp_bridge/worker.mjs`, `dashboard/whatsapp_socket_api.py`, `dashboard/services.py`):
    - Unwraps Baileys WhatsApp protocol message edits (type 14 `MESSAGE_EDIT` and `messages.update` events) to extract the original message ID and edited body with `is_edit: true`.
    - Updates the persisted `Message` body, re-extracts meeting parameters, automatically updates the linked `Meeting` start/end times and title, reschedules confirmed alarms via `schedule_reminder(replace=True)`, and dispatches update notifications to native clients.
    - If an edit removes the meeting time, marks the event as `conflict` and flags `needs_review`. If the original had no meeting but the edit introduces one, detects and confirms the new meeting.
  - Rigid Reschedule & Matching Constraints (B2) (`dashboard/services.py`):
    - Expanded update keyword triggers (`rescheduled`, `postponed`, `moved`, `changed`, `updated`, `new time`, `instead`, `delayed`, `shifted`, `pushed back`, `brought forward`, `correction`, `adjusted`).
    - Enforced strict contextual identity: an explicit reschedule cannot match across different senders or different group chats unless an exact shared conference URL (`_meeting_links`) is present.
    - Title similarity threshold for text updates raised to `>= 0.80`; generic event tokens require matching within a 7-day window from the same sender/group.
    - Reschedule horizon bounded within 30 days and prohibits modifying past meetings that concluded over 4 hours ago.
    - User Manual Override Protection: if a meeting was manually customized in Cue (`is_edited == True`), incoming reschedules cannot overwrite it silently and are routed to inbox review as `conflict`.
    - Queues `MeetingNotification` on every reschedule to prompt immediate cross-device push synchronization.
- Verification:
  - 21/21 Node.js unit tests in `whatsapp_bridge` passed (`node --test whatsapp_bridge/*.test.mjs`), including `edited messages unwrap protocolMessage or editedMessage and target original message ID`.
  - 47/47 Django pipeline tests passed (`python manage.py test dashboard.test_pipeline`), including `test_whatsapp_native_message_edit_updates_meeting_and_reschedules_alarms`, `test_rigid_matching_rejects_reschedule_from_unrelated_sender_without_link`, and `test_rigid_matching_protects_manually_edited_meeting`.
  - 25/25 WhatsApp socket tests passed (`python manage.py test dashboard.test_whatsapp_socket`).

## 11 October 2026 — Public native release links updated (Android code 23 & Windows version 0.2.9)

Affected CSC392 distribution and release claims:
- Public GitLab `cue-downloads` hosting:
  - Owner published native binaries to public GitLab repository:
    - Android APK: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/main/Cue-Android-v23.apk?ref_type=heads&inline=false` (17,327,614 bytes, `versionCode = 23`).
    - Windows Companion installer: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/main/CueSetup-v0.2.9.exe?inline=false` (36,011,426 bytes, version `0.2.9`).
  - Both URLs verified anonymously via HTTP HEAD requests, returning HTTP 200 with matching byte lengths.
- Download endpoint configuration (`dashboard/views.py`):
  - Updated `verified_defaults` in `api_downloads` to point directly to the published releases.
  - Set default advertised versions to `android_code = 23` and `windows_version = '0.2.9'`.
  - Minimum supported versions (`CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` and `CUE_WINDOWS_MIN_SUPPORTED_VERSION`) remain off (0 and empty string).
- Verification:
  - 5/5 unit tests passed in `dashboard/test_downloads.py` (`python manage.py test dashboard.test_downloads`).

## 11 October 2026 — Course report refresh, private guide build, and repackaging

With owner authorization, current academic reports and private guides were thoroughly refreshed, rebuilt, and repackaged:
- History Archival:
  - Preserved existing deliverables and evidence notes under `private-docs/history/2026-10-11-before-report-and-guide-refresh/` with a complete source-to-destination manifest (`MANIFEST.txt`).
- Private Owner Guides Rebuilt (`private-docs/current/documentation/`):
  - `Cue_Notification_Setup_Guide.md` & `.docx`: Updated review date to 11 October 2026 against commit `28c31a8`. Documented WhatsApp native protocol edit unwrapping, automatic meeting and alarm rescheduling, rigid matching constraints, clean version download filenames (`Cue-Android-v23.apk` and `CueSetup-v0.2.9.exe`), and live GitLab URLs. Rebuilt Word guide using `build_current_guides.py`.
  - `Cue_Private_Maintenance_Manual.md` & `.docx`: Updated review date to 11 October 2026. Documented live `ContactAlias` vCard bulk import implementation (migration 0036), clean blank topbar, WhatsApp message edit adaptation (B1), rigid reschedule engine (B2), PostgreSQL portal closure resolution (`list(ids)`), and true operating capacity bounds. Rebuilt Word manual.
  - `Cue_Project_Defense_Guide.md` & `.docx`: Updated review date to 11 October 2026. Added dedicated defense questions and answers on WhatsApp message edits vs deletions, rigid matching preventing cross-chat hijacking, database and socket capacity bounds, and caller ID resolution. Rebuilt Word defense guide.
- Academic Course Reports Refreshed (`private-docs/current/reports/`):
  - `CSC392_Cue_Software_Project_Report.docx`: Added 11 October implementation note detailing WhatsApp protocol message edit adaptation (B1) with automated alarm rescheduling, rigid matching constraints (B2) protecting user-customized events, contact alias mapping, in-app password changes, and verified native release distribution of Android v23 and Windows 0.2.9.
  - `CSC394_Cue_Database_Project_Report.docx`: Added Chapter 2 implementation note documenting migration 0035 (field encryption) and migration 0036 (`ContactAlias` model, 16 application models + Django User, 36 numbered migrations), bulk batch import optimization, cursor portal fix, and meeting update propagation without schema additions.
  - `CSC396` and `CSC398`: Left untouched per documentation rules, preserving all historical Office practical exercises, SIWES placement records, test totals, figures, screenshots, and dates.
- Submission Package Rebuilt:
  - Repackaged all four Word reports, evidence checklist, and blank register template into `Corrected_Course_Reports_Updated_2026-10-11.zip` (5,915,975 bytes). Cleaned up the superseded 10 October ZIP from `current/reports/`.

## 13 October 2026 — Streamlining course reports and README to present-state documentation

Per owner directive to remove incremental update process notes, dated historical progression, and changelog narratives across course reports and README:
- History Archival:
  - Preserved deliverables in `private-docs/history/2026-10-13-before-report-and-readme-present-streamline/` with a complete `MANIFEST.txt`.
- Course Reports (`private-docs/current/reports/`):
  - `CSC392_Cue_Software_Project_Report.docx`: Removed fragmented, dated update notes (7, 8, 9, 10, 11 October notes in Section 5.5). Consolidated Section 5.5 into cohesive present-state paragraphs detailing multi-tier reminders, native Android/Windows offline caching, WhatsApp native protocol edit unwrapping (B1), rigid reschedule matching (B2), PostgreSQL durable retry queue (migration 0034), ContactAlias vCard bulk import (migration 0036), field encryption (migration 0035), verified public native releases (Android v23 and Windows v0.2.9), and automated verification suite. Updated Chapter 6 summary, conclusion, and future recommendations to reflect current capabilities.
  - `CSC394_Cue_Database_Project_Report.docx`: Removed chronological "Current implementation note" blocks from Chapter 2 and historical review audit notes from Section 7.3. Consolidated Chapter 2 to describe Cue's 16 application models and 36 numbered migrations, field-level encryption, ContactAlias batch operations, and WhatsApp persistent socket retry queue. Updated conceptual model descriptions and test coverage to describe the present database architecture.
  - Rebuilt package ZIP `Corrected_Course_Reports_Updated_2026-10-11.zip` (5,912,718 bytes) with the updated reports.
- README (`README.md`):
  - Removed incremental build run logs, superseded candidate version numbers, changelogs, and dated progression narratives ("Windows 0.2.2", "0.2.3", "0.2.4", "0.2.5", "On 9 October...", "On 10 October...", "On 11 October...").
  - Formatted all feature sections (alarm states, offline schedule viewing, reminder cadence levels, advance alerts, sound customization, WhatsApp queueing, and desktop/mobile companion capabilities) into cohesive, present-tense documentation of the current Cue system.
  - Added clean present-state sections for Native releases & downloads (Android v23 and Windows v0.2.9) and Project attribution.





## 15 October 2026 database efficiency implementation

Affected academic claims: CSC392 background scheduling, Gmail ingestion and notification synchronization; CSC394 schema, query efficiency, account isolation and concurrency. Migration 0037 adds account-scoped Gmail scan receipts; the notification version path uses SQL eligibility and narrow selects; cron locking uses a separate PostgreSQL transaction and background threads close connections. Native timing and WhatsApp edit semantics are intended to remain unchanged.

The owner supplied Neon usage screenshots and query-call counts. Reporting-period and bytes-per-query attribution are unverified. Historical measurements, screenshots, placement activities and test dates are preserved. No academic report or ZIP was revised or repackaged in this change. Report synchronization remains pending authorization. Production deployment, real pooled concurrency, before/after Neon transfer and compute, and physical-device acceptance remain pending. Updated editable owner guides and regenerated Word copies accompany this change; local validation results are recorded after verification.

Local verification on 15 October 2026: the full dashboard and cue.tests suite passed 335 tests against isolated Django 5.2.18, matching the declared Django 5.x range. The final refinement limits full native-state message-content reads to the twelve visible previews; all notification IDs remain available for reconciliation. After that refinement, 33 targeted database-efficiency, notification and native alarm-action tests passed. The local Django 6.1 environment also passed an earlier 333-test run. Test runs used temporary SQLite databases, mocked providers and a fast test-only password hasher; no live Neon database was contacted. System checks, migration drift checks and git diff whitespace checks passed. Tests cover three-query version checks without body fields, bounded full-state content reads, receipt rule invalidation, failure retry safety, account-scoped reset, recipient backlog handling and repeat eligibility. PostgreSQL lock acquisition is mocked; live pooler concurrency and interruption recovery are still pending.

Guide QA: rebuilt all three Word guides with build_current_guides.py after preserving prior deliverables and editable sources in history/2026-10-15-neon-efficiency-before with MANIFEST.json. The bundled LibreOffice renderer was unavailable on this Windows host, so the existing Word export tool produced PDFs, then bundled Python rendered page images. Reviewed contact sheets across 15 notification, 20 maintenance and 9 defense pages and full-size new update pages. The file register was refreshed after final verification. Academic reports and the earlier report ZIP remain unchanged.

## Gmail read permission required (20 October 2026)

Gmail linking now checks the granted scope in Google's server-side token response before reading the profile or saving credentials. Missing or declined gmail.readonly permission prevents linking and leaves any existing account unchanged. Cue explains that read permission is required and asks the user to retry Continue with Gmail and allow access. The web integration screen and native browser callback both explain this requirement. Google still controls consent; users can decline, but cannot complete a new Gmail link without read permission. Existing connections are not retroactively revalidated by this change.

Validation: 18 targeted backend tests passed, including accepted consent, missing/partial scopes, callback scope spoofing, unchanged existing accounts and native one-use attempts. Live Google consent and physical-device verification remain pending. No schema migration is required.

Affected report claims: CSC392 integration/consent flow and CSC394 credential-storage validation. Historical report measurements, screenshots and dates are unchanged; report repackaging and live acceptance evidence remain pending.

## Public privacy and terms pages (20 October 2026)

The public /privacy and /terms routes describe Cue's connected-source processing, server-side Gmail access, notification payloads, deletion controls, service limits and contact address cue.mails.cue@gmail.com (confirmed by the owner). Homepage and registration links expose both pages without sign-in. The homepage no longer claims that only matching messages are processed or that all processing is local. The policy distinguishes removing a source, clearing history, resetting event data and requesting account deletion; it also discloses retained legacy Neon data. The owner reported a fresh Aiven deployment working on 19 October; migration of old Neon records remains pending. This is not an independently verified production deployment claim.

After deploying, check /privacy and /terms while signed out, then use their full HTTPS URLs in Google Auth Platform Branding. The pages are prepared for owner review; publishing them does not establish Google verification, legal compliance or completion of the required restricted-scope assessment. Review disclosures whenever providers or retention practices change.

Affected academic claims: CSC392 public interfaces and privacy/security presentation; CSC394 data retention and hosting descriptions. Historical reports and measurements remain unchanged. Production URL checks and Google approval remain pending.


## Daily database backup tooling on 24 October 2026

Affected report claims: CSC392 operations/recovery and CSC394 database backup/recovery. Added a standalone snapshot utility and an owner-local daily Codex schedule at 09:00 Africa/Lagos. Local SQLite online backup and integrity verification succeeded; four focused tests passed, including committed WAL content, missing-source safety, missing-hosted-credential failure and TLS/credential parsing. PostgreSQL 18.3 clients are installed. The owner subsequently supplied the private URI file. The live Aiven backup completed (718,944 bytes); SHA-256, archive listing and full SQL extraction to the null device passed. Full isolated restore/decryption verification, an off-device copy, and an observed scheduled run remain pending. Local success must not be described as hosted protection. Existing historical report measurements, dates, screenshots, reports and report ZIPs were not changed. Prior maintenance guide/source and change notes were copied to dated history with a manifest before edits. Guide rendering verification will be recorded separately.

Guide QA: rebuilt the maintenance guide with build_current_guides.py. The packaged render_docx.py failed because LibreOffice is unavailable on this Windows host; Word PDF export and bundled PDF rendering produced 23 pages. All pages were inspected, and the final status revision changed only page 23, which was re-inspected. Previous deliverables remain preserved in dated history. The current file register was refreshed after verification.


## Cloud database backup migration on 24 October 2026

Affected claims: CSC392 unattended operations and CSC394 off-device backup/recovery. Prepared a private GitHub Actions job at 09:17 Africa/Lagos daily with 30-day encrypted artifact retention. Production URI is configured through an Actions secret; only an age public recipient is shared for encryption. The recovery private key stays local. Four utility tests and a local encryption/decryption round-trip passed. A first cloud run, downloaded-artifact verification and retirement of the local schedule are pending at this preparation step. Full isolated PostgreSQL/application restore, decryption using production app keys and a naturally scheduled cloud execution remain pending. Reports, historical measurements, screenshots, dates and report ZIPs are unchanged. Prior current maintenance files and evidence notes were preserved with a manifest in history/2026-10-24-cloud-backup-before.

Cloud acceptance on 24 October 2026: first attempt 40081277990 failed at package installation before database access. Added the official PostgreSQL APT source; run 40081379635 completed successfully. Artifact 12555725783 was downloaded from GitHub and verified locally: ciphertext SHA-256, age decryption with the private local key, dump SHA-256 and full SQL extraction all passed; dump size was 743,461 bytes. The artifact expires on 23 November 2026 under the 30-day policy. The previous local Codex automation was paused after this verification. A naturally scheduled execution, full isolated database/application restore, production-key decryptability and a separate secure recovery-key copy remain pending. No paid subscription or account spending limit was changed.

Cloud guide QA: regenerated the maintenance Word guide. The packaged renderer could not find LibreOffice, so Word PDF export and bundled PDF rendering were used. Pages 1-22 were pixel-identical to the previously inspected version; the final page 23 was inspected after each content change. Current hashes were refreshed after final verification. Recovery files, private keys, setup helpers and downloaded verification artifacts remain ignored and were not committed.


## Account security emails on 24 October 2026

Affected claims: CSC392 registration/authentication interfaces and operational notifications; CSC394 account-change transaction handling. Added welcome, explicit successful sign-in, Settings password-change and completed password-reset notices through the existing email backend. Emails are queued with transaction.on_commit but sent synchronously, best-effort, without durable retry. Failures do not undo account actions. No schema or native-app rebuild is required. 38 targeted account-email/password-reset/onboarding tests passed on Django 5.2.18 with an isolated test database and in-memory/mocked email transport; migration drift and system checks passed. The live email status endpoint reported configured=true and HttpEmailBackend before deployment, which is configuration evidence only. Production deployment completion and real inbox delivery remain pending at this stage. Historical report measurements, dates, screenshots and report ZIPs remain unchanged; report revision/repackaging is not part of this change. Current maintenance source/deliverable and notes were preserved in history/2026-10-24-account-emails-before with a copy manifest.

Guide QA: regenerated the maintenance Word guide. The bundled LibreOffice renderer was unavailable as established earlier in this session, so Word PDF export and bundled PDF rendering produced 24 pages. Pages 1-23 were pixel-identical to the previously inspected version; the new page 24 was visually inspected. The file register was refreshed after verification.

Deployment verification: Render reported deployment 7296778810 for implementation commit ea726e2 successful on 24 October 2026 at 10:29 Lagos time. Subsequent GET /api/live/ and /api/auth/password-reset/status/ returned HTTP 200; the email status still reported configured=true. These checks establish deployed code and configuration, not real inbox receipt. No production account was created or password changed for testing. Live inbox/device acceptance remains pending.


## Authorized document revision on 24 October 2026

The owner requested current-document updates and confirmed all results verified. Recorded that confirmation as owner-reported acceptance; genuine screenshots, scenario-specific records and signatures remain to be supplied. Updated CSC392/CSC394 with dated implementation/schema/backup/account-email addenda and corrected unsupported continuing free-tier claims without altering historical numeric observations. Added submission/access notes to CSC396/CSC398 without changing Office sample data, placement activities, screenshots or March-August dates. Updated the README independent-demo instructions, handover contradictions, three guide sources, current index and evidence instructions. A new documents-only ZIP will be assembled after rendering; it is not a sanitized source submission. Prior current files and public documentation were copied to history/2026-10-24-submission-documents-before with MANIFEST.json.

Final document checks: regenerated all three Word guides and updated Word page-reference fields in all four reports. Word PDF export was used because the bundled LibreOffice renderer is unavailable on this host. Reviewed all page contact sheets and enlarged changed report pages. Final counts: CSC392 24, CSC394 24, CSC396 16, CSC398 21, notification guide 17, maintenance manual 25, defense guide 11. Visual review found seven original CSC398 screenshots retained as orphan media but absent from the document body in the incoming version; restored those exact original bytes beside Figures 3.1-3.7, preserving date qualifications and captions. No new evidence images were generated. Corrected the main CSC394 schema count and PostgreSQL cron-lock explanation as well as the dated addendum. The 24 October documents-only package contains the four reports, README/setup reference and evidence instructions, without owner guides or a source tree.


## Screenshots received on 26 October 2026

Six original captures are retained in the local private evidence folder with hashes and a dated upload register. S02 now has an Android event-time alarm and an advance-alert capture; Figure 4.8 is replaced and the advance alert appears in Appendix C. Device/OS/app version and actual capture date remain unspecified. The displayed Android event date is Friday 23 October, not evidence of a 26 October test. S03 has an empty scan form, a pending Class Inbox entry and a Scheduled Class entry; the input message and the action sequence are not shown. The sixth image shows connected-account statuses and a personal Gmail address; it is retained locally but omitted from the submission report. S01 still needs the Windows alarm popup. Rules/Settings, four account-email receipts, schema/backup evidence and required signatures remain outstanding uploads. Still images do not establish audible duration, offline ringing or cross-device control outcomes. No new device test was executed during document preparation.

Document verification: CSC392 is 26 pages and the regenerated defense guide is 12 pages. Used the established Word PDF export fallback and PDF page rendering on this host. Compared against the prior renders and visually inspected changed/new pages; corrected an unintended blank page. Report page references were refreshed. Preserved all six supplied PNGs byte-for-byte with SHA-256 hashes in a local manifest. Only five are embedded in CSC392; the connected-accounts image remains local. Previous deliverables and package are recoverable in history/2026-10-26-screenshot-evidence-before. No application tests were rerun for this documentation-only update.


## Additional Windows evidence received on 26 October 2026

Four more originals are retained under screenshots/2026-10-26-tray with hashes. Figure 4.7 now uses the Windows Project review local test alarm; Appendix D documents tray commands, test callbacks, real queued actions, and the advance-alert sample. This closes the missing Windows interface image, not scheduled-delivery/action verification. The two older images containing phone numbers stay local; the 8 October image explicitly says via Microsoft Edge and is classified as browser push. Prior dated checklist entries are superseded only as to the missing Windows image. Still useful: tray-menu screenshot, build identification and an action/outcome log for tests and a real scheduled alarm. No new installed-device test was run by the document editor.

Finalized 27 October 2026: checked tray menu and sample/action callbacks against CompanionContext.cs and AlarmForm.cs. Word-exported CSC392 (28 pages), notification guide (18 pages) and defense guide (12 pages); rendered and inspected changed pages, with unchanged pages compared against prior reviewed renders. Updated page references and removed a trailing line break affecting paragraph spacing. Original screenshots remain unchanged and two Windows sample captures are embedded. The 27 October ZIP supersedes the 26 October documents-only ZIP; original evidence dates remain unchanged. No fresh installed-device acceptance test is claimed.


## Clean assessment package prepared 27 October 2026

A separate local folder, Cue_Submission_2026-10-27 on the Desktop, contains curated source, the four current reports and additional detection-rules/table-list screenshots. Its START_HERE.md gives independent SQLite setup through assessment.py, which clears inherited production configuration. The export omits Git history, production CI workflows, private owner guides, credentials, databases, sessions and installed dependencies. Native sources remain available for review but require an assessor-owned backend and rebuild for independent use; production download links are not the independent demonstration.

The reports are unchanged from their last reviewed versions. Genuine signatures will be supplied later by the responsible signatories. New screenshots are supplied separately with captions: they show a rules screen and hosted table list, not saved-rule persistence or a successful restore. Existing historical measurements and placement dates are unchanged. See the package VERIFICATION.md for checks performed on this export; screenshot evidence is not a new installed-device test. This private academic package retains report author/placement context and is not a public anonymized release. A separate repository is unnecessary for a flash-drive hand-in.


Export verification completed 27 October 2026: fresh dependency installation, SQLite migrations through 0037, Django checks and registration/manual-setup/scan/confirm smoke workflow passed; 24 account-email/onboarding tests and 36 frontend tests passed; frontend production build passed. npm audit recorded 2 high and 4 moderate advisories (6 total), preserved in the package for maintenance review. No new device acceptance or cloud-restore claim is made. Reports are unchanged, signature lines blank. The clean package has a file-hash inventory and verified ZIP.


## Authorized document revision on 3 November 2026

The author authorized a comprehensive academic report and submission cleanup:
- Removed specific migration numbers, commit references, and dated October update sections across all reports to ensure professional, direct academic presentation.
- CSC394: Removed 'Appendix D: Database and Recovery Update on 24 October 2026'. Updated Section 7.1 to 'Database Schema Management and Migrations'. Integrated ContactAlias (B.16) and GmailScanReceipt (B.17) directly into the Application Field Dictionary (Appendix B).
- CSC392: Added the official Cue logo to the cover page. Removed 'Appendix B: Implementation and Assessment Update on 24 October 2026'. Renamed Appendix C to 'Appendix B: User Interface and Screen Evidence' and Appendix D to 'Appendix C: Windows Companion System Tray Architecture'. Updated Figure 4.7 and 4.8 captions and descriptions to direct, professional explanations. Integrated transactional account email explanations into Section 4.6.
- CSC396: Updated Faculty to 'Faculty of Computing and Information Technology' and supervisor to 'Dr. Raji Lawal'. Removed dated 'Appendix A: Submission Evidence Note on 24 October 2026' and its table of contents entry.
- CSC398: Removed orphaned Table of Contents entry for dated Appendix B. Verified correct Faculty and supervisor naming.
- Synchronized all four revised reports from private-docs/current/reports to Cue_Submission/reports.
- Cleaned Cue_Submission package: removed internal audit/checksum artifacts (PROVENANCE.json, SHA256SUMS.json, VERIFICATION.md, START_HERE.md) and loose evidence directory. Cleaned source README.md and created a clean submission README.md at the root for the academic supervisor.
- Prior report versions preserved in history/2026-11-03-pre-submission-cleanup with MANIFEST.json.

- CSC394: Removed Section 7.1 ('Database Schema Management and Migrations') and its corresponding Table of Contents entry. Renumbered Chapter 7 subsections directly to: 7.1 Backup, Recovery, and Production Deployment; 7.2 Database Testing Evidence and Data Integrity Checks; 7.3 Create Read Update and Delete Workflow. Synchronized reports to Cue_Submission/reports.

- CSC394: Removed Table 5 ('Migration', 'Change' historical migration table) from the database report, leaving only architectural entity and field dictionary specification tables. Synchronized reports to Cue_Submission/reports.

- Frontend: Restored direct App Password / IMAP integration options for Gmail, Outlook / 365, Yahoo Mail, and Custom IMAP on IntegrationsPage. Added password visibility toggle, provider-specific setup guidance, and academic test deployment notice for Google OAuth test users and unverified application screen bypass.
- CSC392: Updated Section 4.4, Section 5.3, Section 5.5, and Appendix A.2 to document Google Cloud OAuth 2.0 unverified test status, instructing evaluators to proceed via Advanced -> Go to Cue (unsafe), explaining Google Cloud test user allowlist prerequisites, and highlighting direct IMAP App Password authentication as a universal testing alternative. Synchronized reports to Cue_Submission/reports.


Clarification on 10 November 2026: CSC392 and the Integrations page now describe direct IMAP App Password authentication as conditional on provider and account support. This avoids implying that every Outlook / Microsoft 365 account permits IMAP App Passwords. The earlier report revision was preserved in `history/2026-11-10-before-google-auth-revision/`; the current report and submission copy remain synchronized. No new provider connection or deployment was tested.

## 10 November 2026 — Windows installer version 0.2.10 candidate

The Windows Companion project version, User-Agent fallback and installer registry display version are bumped from 0.2.9 to 0.2.10. This affects the CSC392 report's documented Windows companion version; the report is not revised in this release task and continues to describe the previously documented 0.2.9 build. The public GitLab download and `/api/downloads/` metadata remain at 0.2.9 until the candidate installer is built, uploaded and hash-verified. GitHub Actions Windows installer workflow run 16 succeeded from source commit `7a3b37d7bc50f940232e39e5b9d8783b4a29e9d5`. The resulting local installer is `CueSetup-v0.2.10.exe`, 36,071,491 bytes, SHA-256 `BC47937170838075C01AD23BDB522675EC46AE332DBE007A6AD22DB10CF2278F`. No installation or device acceptance test was performed; upload and hash verification remain pending.


## 10 November 2026 — Android v24 and Windows 0.2.10 uploaded

GitLab `cue-downloads` commit `6dfda8890839599a93daaf0dde286eaf9bae3a30` leaves only `Cue-Android-v24.apk`, `CueSetup-v0.2.10.exe`, and the updated README in the current tree; prior binaries remain in Git history. The Android v24 certificate matches the published v23 signer. Local artifact sizes and SHA-256 values are recorded in the GitLab README. Render `/api/downloads/` now returns the pinned URLs and versions 24 / 0.2.10, and `/download` returned HTTP 200. Direct anonymous GitLab binary retrieval from the build environment returned HTTP 429, so public file download/hash verification remains pending. Cue download defaults and root README links are updated to the pinned files. This affects CSC392 report claims naming Android code 23 and Windows 0.2.9; the report is not revised in this task. Device installation and alarm acceptance remain pending.


## 10 November 2026 — collapsed Settings install discoverability

The Device Alerts & Background Push card now shows a compact device-aware install/download action when the section is collapsed. This addresses the Settings discoverability issue shown in the supplied capture. It affects CSC392 descriptions or screenshots that imply installation choices only appear after opening the full section; the report is not revised in this UI task. No new device or deployment verification is claimed.


## 10 November 2026 — Defense workflow and report wording revision

The author requested a more authentic defense explanation and asked that the Cue reports show the actual user problem and workflow. The affected claims were CSC392 Chapter 1 Problem Statement, Aim and Objectives; Chapter 3.6 Message Processing Workflow; Chapter 4.3 Shared Ingestion Service; Appendix A.2 demonstration route; and CSC394 Chapter 1 context, conceptual entity responsibilities and Chapter 7.3 CRUD workflow.

- CSC392 now describes the user problem as meeting announcements being overlooked in busy message threads and the time required to interpret details and configure reminders. It no longer frames manual copying as the central problem. It states that Cue can reduce this risk but cannot guarantee complete scanning or alert delivery.
- CSC392 now explains source capture (Quick Scan, Gmail and WhatsApp), trigger/ignore screening, deterministic date/time and detail extraction, event matching, review for incomplete or uncertain candidates, optional Auto-confirm eligibility, and cadence/advance/event-time reminder creation after confirmation. The implementation notes record the current Gmail cap of 100 recent matching messages per scan and distinguish a saved schedule from a device notification.
- CSC394 now traces the same lifecycle through Message, Meeting, MeetingEvidence and Alarm records, and separates scheduled alarms from delivery endpoints and receipts.
- The private defense guide and the 14-slide deck were revised. The deck now has audience-facing detection and reminder slides with slide-specific speaker notes. The personal speaking guide contains Q&A and the screenshot rubric checklist.
- The current reports were preserved before editing in `history/2026-11-10-defense-revision-before/` with source/destination hashes. The report copies in `Cue_Submission/reports/` were also preserved. The CSC392 DOCX copy in that separate submission folder was open in Word with an unsaved state, so it was left untouched; use the current canonical report or the 10 November documents-only ZIP. Its PDF and the CSC394 DOCX/PDF copies were refreshed. No historical SIWES activities, measurements, signatures, screenshots, deployment results or device tests were changed or added. No application code changed and no application test was run; the report wording was checked against `cue/extractor/meeting_parser.py`, `dashboard/services.py`, `dashboard/gmail_oauth.py` and the current schema.
- Word field references were refreshed and the updated reports and defense guide were exported through Microsoft Word because the bundled renderer could not find LibreOffice. Rendered pages were reviewed in `private-docs/qa/2026-11-10-defense-revision/`. The updated documents-only report package is `Cue_Reports_Updated_2026-11-10.zip`.


## 11 November 2026 — correction to phone alert verification

The owner clarified that Cue was physically tested on a phone and the alert was received and sounded. The 10 November defense revision incorrectly described physical phone delivery as unverified/pending. That claim is superseded for phone receipt and audible playback in the tested setup. No test date, phone model, OS or app version was supplied in this correction, so no broader platform, locked-screen, offline, duration or cross-device result is inferred.

- CSC392 now records the successful owner-confirmed phone result in the abstract, verification section and objective evaluation; remaining work is limited to additional platforms, builds and operating conditions not established by the supplied test detail.
- CSC394 now records the phone result as observed delivery evidence and keeps separate evaluation concerns explicit.
- The audience-facing defense slide, PowerPoint notes, speaking guide and private defense guide were corrected. The root README and handover guide now reflect the successful phone test while retaining the 10 November dated status as historical context.
- Current and Cue_Submission copies of CSC392 and CSC394 were synchronized. The updated documents-only ZIP is `Cue_Reports_Updated_2026-11-11.zip`.
- Pre-correction documents and presentation files, including an unsaved Word buffer that was open in Cue_Submission, were preserved in `history/2026-11-11-phone-alert-correction-before/` with `MANIFEST.json`.

No code or historical screenshots, dates, SIWES activities or unrelated test results were changed. The observed alert receipt and sound are reported from the owner's direct confirmation; supporting device metadata was not included in the current record.


## 11 November 2026 SQL exercise evidence

CSC394 Appendix C now documents the SQL Server exercise in six numbered steps with a concise explanation and the displayed outcome for each operation. The eight supplied screenshots show the temporary table setup, create/read/update/join/rollback/delete statements, the deletion statement, and the result grids. The script uses synthetic values and local temporary tables; these screenshots document the exercise and are not measurements from Cue’s persistent application database. The report's figure list and page references were updated to include the evidence.


## 11 November 2026 — CSC396 presentation outline and snapshot correction

The CSC396 PowerPoint section described a 12-slide Cue outline that did not match the saved 14-slide SIWES and Cue Project Defense deck. Section 4.5 now lists the actual 14-slide sequence and its content. Section 4.6 describes the combined placement/project defense, technical diagrams, slide-specific notes and the distinctions the deck makes between code checks, build evidence, owner-confirmed phone alert results and other conditions. The earlier generic Bitrowtech PowerPoint editing capture is clearly identified as a separate example.

The report now includes one snapshot supplied by the owner: the PowerPoint editing view of the deck title slide, cropped to the slide canvas. No other slide screenshots were added. The List of Figures and contents page references were refreshed. The current report and Cue_Submission copy were preserved with the prior 11 November report package in `history/2026-11-11-csc396-presentation-correction-before/` and its source-to-destination hash manifest. The current report package was rebuilt after verification. Rendered pages 13–14 and the new figure entry on page 3 were inspected. No placement dates, historical measurements, activity claims or test results were added or changed.
## 12 November 2026 — Baileys-only WhatsApp worker

- The local and hosted application now use the Baileys Node.js linked-device worker by default; the Playwright browser worker and its Python dependency were removed from the active source.
- Local startup no longer requires WhatsApp transport environment variables. Saved socket credentials and retry queues continue to use the encrypted `WhatsAppSocketSession` records.
- Browser-profile sessions cannot be migrated into Baileys and require one fresh link. Existing browser-profile directories and encrypted archive rows are retained; the new worker does not read them. Explicit user disconnect continues to clear saved connection data.
- Updated the root setup and handover documentation. The academic reports were not revised; no test or deployment verification was run for this change.

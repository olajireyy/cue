# Cue

Cue turns meeting and event details in messages into reviewable reminders. It combines a React interface, a Django backend, rule-based text extraction, and WhatsApp and email connections.

**Built by Jibril Olajuwon Olajire.** For architecture, maintenance, deployment, and transfer of ownership, read [README_HANDOVER.md](README_HANDOVER.md).

## What Cue does

- Scan pasted text, connected Gmail mailboxes through read-only OAuth, other supported mailboxes through IMAP, and incoming WhatsApp text through a linked device.
- Extract event titles, dates, times, venues, and meeting links using deterministic rules.
- Keep source evidence, merge strong duplicates, automatically adapt to sender message edits on WhatsApp, recognize explicit reschedules with rigid contextual identity constraints, and route conflicting or uncertain matches to inbox review.
- Approve, edit, dismiss, search, and manage events; optionally enable Auto-confirm for eligible future detections.
- Deliver in-app alarms, browser push, Windows desktop alerts, and supported native Android/iOS notifications.
- Store account-specific rules, onboarding progress, encrypted integration credentials, and delivery state.
- User authentication with registration, session sign-in, authenticated in-app password changes, and secure token-based password reset via email.
- Contact management and caller ID resolution via vCard (.vcf) file import and manual alias mapping, automatically resolving phone numbers to friendly names in message records and event titles.
- Modern marketing landing page at `/` with creator attribution (Jibril Olajuwon Olajire · Department of Computer Science · Lagos State University), comprehensive capabilities showcase, interactive FAQ, and automatic standalone app detection routing native Android APK, Windows companion, and PWA users directly to `/dashboard`.

Cue does not use a trained AI model. A notification accepted by a push provider is not proof that a device displayed it. The WhatsApp integration uses an unofficial linked-device library, not the WhatsApp Business Cloud API.

The web app shows plain-language action errors and has a device-aware Android/Windows download banner on ordinary browser visits. Installed Android, Windows and standalone PWA views hide that banner. The small public `/download` page also lists installation choices without sign-in. Large binaries are hosted outside Render; the browser site remains usable without installing an app. Settings organizes preferences into clean collapsible groups with live status badges (Account, Reminders cadence, Sounds & ringing, Device alerts & push, Password security, Contacts manager, and Data reset), keeping explanations brief and linking to Help for detailed cadence, sounds, and device permissions.

## Stack

| Area | Implementation |
| --- | --- |
| Web interface | React 18, TypeScript, Vite, Tailwind CSS |
| Backend | Python, Django 5.x, Django ORM |
| Database | SQLite locally; PostgreSQL through `CUE_DATABASE_URL` or `DATABASE_URL` |
| WhatsApp | Node.js 22 and Baileys socket worker; legacy local Playwright transport retained |
| Notifications | Web Push, Capacitor local notifications, FCM, APNs, Windows desktop app |
| Hosting | Docker, Gunicorn, WhiteNoise, Render configuration |

## Run locally on Windows

Use Python 3.13 and Node.js 22 to match the container runtimes. These commands use PowerShell from the repository root:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix whatsapp_bridge ci
.\venv\Scripts\python.exe manage.py migrate
$env:CUE_WHATSAPP_TRANSPORT = 'socket'
$env:CUE_WHATSAPP_BROWSER_ENABLED = '0'
.\venv\Scripts\python.exe run_app.py
```

Open `http://localhost:5173`, register, then follow setup. Manual scanning works without connecting a provider. The launcher supervises Django, Vite, and the local worker. Keep it running for local background processing. `run_app.bat` is the Windows shortcut once dependencies are installed.

Environment values must be set in the process environment; Cue does not automatically load a `.env` file. Without a database URL, migrations create local `cue.db`. For the legacy browser transport, install Chromium with `python -m playwright install chromium` using the virtual environment and explicitly enable the browser transport.

## Rules and Settings

**Rules** contains detection words: trigger keywords and ignore keywords. **Settings** contains reminder patterns, custom intervals, Auto-confirm, sound, and snooze preferences. Each page saves its own fields without resetting preferences managed by the other page. Reviewing detection rules is a separate onboarding step.

Auto-confirm approves eligible future detections automatically. Possible duplicates, same-time conflicts and past events still go to Review even when it is enabled; the Inbox and Settings now explain this safety exception. The scheduling path creates the selected reminder cadence, an optional advance alert and an alarm at the event time.

## Verify changes

```powershell
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\venv\Scripts\python.exe manage.py test dashboard cue.tests --noinput
npm --prefix frontend run build
npm --prefix whatsapp_bridge test
node --test frontend/src/services/polling.test.mjs
node --test frontend/src/services/pushSetup.test.mjs
node --test frontend/src/services/nativeAlarms.test.mjs
node --test frontend/src/services/offline.test.mjs
```

Tests exercise application behavior and mocked provider failure paths. Physical device delivery and real provider connectivity need separate acceptance tests.

Android device alarms now have a native implementation for local scheduling, a ringing screen, and offline snooze/dismiss. A rebuilt APK is required; browser push cannot display this screen over other apps. See [Android alarm acceptance checks](frontend/android/ALARM_TESTING.md) for permissions, build commands, and remaining device verification. The implementation is not yet a verified release.

## Deploy

`render.yaml` uses `Dockerfile.render` and `start_render.sh`. The startup script applies migrations, restores saved socket sessions, and starts Gunicorn. WhatsApp socket workers restore both session credentials and any pending retry queue from the database, allowing unsent message bursts to survive Render instance replacement while using an encrypted local file for fast worker restarts. Configure a persistent PostgreSQL database, stable application/encryption keys, allowed hosts, and HTTPS origins. Render's liveness probe uses `/api/live/` without querying the database; `/api/health/` also checks database readiness.

Configure an external scheduler to POST to `/api/internal/cron/tick/` every minute with `Authorization: Bearer <CUE_CRON_TOKEN>`. A `202 queued` response means the process accepted a tick; logs report whether it ran or skipped because another PostgreSQL-connected process held the cron lock. The hosted startup does not launch the general email/push worker, so the scheduler is required.

When moving to a new Render service, follow the handover guide's migration checklist before linking accounts. Preserve the credential-encryption key when reusing the database (it secures both integration credentials and per-user message field encryption at rest), and update the scheduler, OAuth callback, and native app API origin. Bandwidth optimizations reduce usage but do not guarantee staying within provider quotas.

See the handover README for the complete environment checklist, Gmail setup, push credentials, native build instructions, recovery, and operational limits. The Android workflow is manual: pushes do not build or install an APK. It now requires the persistent, private Android signing secrets and increments the APK version code per workflow run, so subsequent APKs signed by that key can update one another. It still produces a debug APK for testing, not a store release. Older APKs signed by disposable runner keys cannot be updated in place; synchronize pending phone actions before a one-time reinstall.

## Repository layout

```text
cue/extractor/             Rule-based parsing and review explanations
cue/watchers/              Email client and legacy WhatsApp browser capture
dashboard/                API, models, ingestion, integrations, notifications
dashboard/migrations/     Versioned database schema
cue_web/                  Django settings, top-level routing, WSGI
frontend/                 React application and Android/iOS projects
whatsapp_bridge/          Socket worker and persistence tests
windows_companion/        Windows desktop app and installer source
.github/workflows/        Android debug APK workflow
```

Academic reports and private guides are organized under `private-docs/current/`. See the [reports and private documentation index](private-docs/README.md) for the current files and archive. The four current Word reports, three current Word guides, current index and blank/current evidence notes are backed up in this **private** repository. Dated history, editable guide sources, completed evidence, screenshots, databases, credentials and generated builds remain local. Keep the repository private.

### Finding files without confusing old copies

| Location | Use |
| --- | --- |
| `dashboard/`, `cue/`, `cue_web/` | Django application, extraction logic, migrations and tests; active source |
| `frontend/src/`, `frontend/public/`, `frontend/android/`, `frontend/ios/` | Web and native client source; iOS source is retained for later work even though a signed iPhone build is not currently available |
| `whatsapp_bridge/`, `windows_companion/` | WhatsApp worker and Windows app source; active source |
| `.github/workflows/`, `Dockerfile.render`, `render.yaml`, `start_render.sh`, `requirements*`, `run_app*` | Build, deployment and local startup instructions; keep with source |
| `private-docs/current/` | Current reports, guides and evidence checklist; start at `private-docs/current/README.md` |
| `private-docs/history/`, `private-docs/qa/` | Dated rollback copies and document-render checks; not current submissions or application source |
| `venv/`, `*/node_modules/`, `frontend/dist/`, `staticfiles/`, native `bin/`, `obj/`, `build/`, `publish/`, `installer-output/`, `.test_tmp/`, `__pycache__/` | Local dependencies, caches or generated builds; reproducible from source/tools but needed until rebuilt or reinstalled |
| `.cue-secrets/`, `.cue-backups/`, `cue.db`, `email_accounts.json`, `whatsapp_session*/`, local locks and diagnostic images | Local credentials, backups, database or session state; keep private and do not treat as spare copies |

The repository currently has no loose untracked source files. Ignored files are intentionally absent from GitHub. The Windows installer in `windows_companion/installer-output/` and older EXEs in `private-docs/history/` are local build artifacts, not separate source versions; use the build workflow for a new release. Do not remove a session, credential, database or backup during documentation cleanup.

## Current boundaries

The common approval and Auto-confirm path expands the selected tier cadence and schedules an event-time alarm. The default application timezone is `Africa/Lagos`. Hosting interruptions, provider changes, phone settings, and connectivity can delay reminders. Production runtime health, capacity, and physical Android/iOS acceptance must be checked at handover.

Alarm presentation now puts the event title first and keeps its sender and WhatsApp group on a separate source line when known. Newly extracted titles can retain a short subject phrase such as “Project review with the team”; old generated “(from …)” suffixes are hidden in display titles. Web, Windows and native Android alarm and advance-alert screens now follow the same light Cue layout with live device time, scheduled time and Details above the actions. Details expands a bounded saved-message excerpt and location when available, including from Android's cached alarm data while offline. Mobile Snooze and Dismiss remain spaced round icons on actual alarms; advance alerts use Got it and Cancel alarm. Settings offers both previews. A rebuilt Android APK and Windows installer are required for those installed surfaces; source builds and a browser preview do not establish device acceptance.

For local layout review, run the frontend development server and open `/alarm-preview.html` for an alarm or `/alarm-preview.html?kind=heads_up` for an advance alert. These pages use fictional event data and are not part of the production build.

No license grant is included in this repository; agree on ownership and redistribution rights with the project owner before reuse.

## Device alarm capability and Windows desktop app

Settings now explains which sound controls apply on each platform. Cue can preview selected sounds and ring while its web page is open. Background browser and iPhone Home Screen push use platform-controlled notification audio; the PWA does not schedule offline device alarms or display the native Android alarm screen. iPhone native alarm work is deferred. Keep observing the existing Android APK on real devices; its device alarm behavior remains subject to permissions and power settings.

`windows_companion/` now contains one Windows app: a WebView2 window for the hosted Cue interface and a tray alarm scheduler in the same process. The manual **Build Cue Windows installer** workflow creates `CueSetup.exe`; its shorter branded flow installs for the current Windows account, opens Cue at finish, and offers optional startup at Windows sign-in. The installer contains the self-contained app and Microsoft's WebView2 bootstrapper, so users do not need Python or a separate .NET installation. WebView2 installation and first sign-in need internet if the runtime is not already present. The ordinary browser version remains available and uses the same Cue account and server data.

Closing the Cue window leaves the tray app running; **Quit** in its tray menu stops it. The optional startup setting opens Cue when that Windows account signs in. It stores a bounded upcoming schedule, clips, session and unsent actions encrypted for the current Windows account. Cached alarms can ring and be snoozed or dismissed while offline if Windows is running and Cue remains in the tray. It sends queued actions and refreshes on reconnection. A failed queued action no longer prevents the companion from fetching newer alarms and notices; the action remains queued for retry. Actual alarm forms request foreground attention and offer Snooze (with inline `[-]` and `[+]` duration adjustment stepper controls), Dismiss and Details. While an alarm or reminder window is active, the companion polls the server every two seconds (accelerated from its steady-state schedule), so dismissing or snoozing the alarm on Android or the web automatically closes the desktop card and silences playback within two seconds. If an alarm's scheduled time passed by more than 60 seconds while the computer was offline, sleeping, or disconnected, the companion suppresses the ringing window and audio playback on reconnect, recording a missed action rather than jarring the user with obsolete alarms. Advance alerts offer Got it, Cancel alarm and Details. The redesigned full-screen card shows time and location, while Details expands to a scrollable excerpt of the source message when one exists. Ordinary reminders use a compact notice showing countdown, title, source sender caption, time, location, quoted excerpt in quotation marks, expandable message details, Cancel alarm and Got it, matching Android reminder notifications; they do not open Cue's main window or snooze the event. Actionable desktop notices provide complete feature parity with Android: detected items offer Approve (posting directly to the native discovery action API), Review (opening the item in Cue), and Dismiss; confirmed alarm notices offer Details and Dismiss alarm; review notices offer Review and Dismiss, replacing generic "New Cue item" labels with exact item titles and formatted bodies. Successful alarm-affecting edits inside the desktop window request an immediate local schedule refresh. The companion uses a 15-second conditional sync-check against `/api/native/sync-check/` to refresh when changes occur without polling the full schedule on every tick. WebView2 does not implement Web Push, so use the ordinary browser site separately for faster Web Push notices. The app's window sign-in currently uses Cue's email/password page; Gmail linking through Google's embedded-browser flow has not been verified, so use the browser version if needed. The installer is unsigned and may show a Windows reputation warning. Source builds pass; the owner previously confirmed a real due alarm window above another app and a new-item notice after a reported five-minute wait. This revised layout, message excerpt, sound behavior, reboot startup, offline action replay and cross-device actions still need controlled acceptance.

Review notices now lead with the sender (and WhatsApp group when known), the saved Review explanation, what still needs checking, and a short source-message excerpt. One server formatter supplies browser/iPhone PWA and Android push; the Windows sync snapshot uses that formatter too. Windows shows one detailed item or two short contextual summaries with a remaining count. Open Cue takes you to Review. The sync response still bounds previews to 12 items. Device lock-screen preview settings control whether message text is visible before unlocking; delivery timing and display remain platform dependent.

Browser push distinguishes cadence reminders from actual alarms using the alert kind. Reminder actions are Details and Cancel alarm; only an actual alarm has Snooze. With Cue open, a service-worker fallback can offer those actions where supported. Browser and OS controls determine visible action buttons and background sound.

Hosted cron ticks now use a PostgreSQL advisory lock across processes; the local SQLite path retains the process lock. This prevents overlapping dispatch by multiple hosted workers, but the tick itself is still an in-memory thread and can be interrupted by a redeploy. WhatsApp's encrypted pending inbox remains on the service filesystem and can be lost when Render replaces the instance. Neither change establishes end-to-end durable processing or a bandwidth guarantee.

When WhatsApp supplies the linked account's saved contact label, the worker uses it for new detections and stores it in encrypted incremental session state. Phone-number and linked-ID mappings now carry that label across both WhatsApp identifiers, even when their events arrive in different orders. If WhatsApp supplies no saved label, Cue shows the sender's profile name (without a leading `~`) beside a phone number when a phone-number ID is available; otherwise it shows the available profile name or identifier. A name saved on a phone is not guaranteed to reach an unofficial linked-device client; this does not rename existing messages or events. Live contact-sync evidence is still needed.

Future work: let users import selected phone contacts from a `.vcf` file to supply their own display names when WhatsApp omits a saved label. Cue does not currently read or import the phone address book. Any import should preview entries, match normalized phone numbers per account, support re-import and deletion, and leave unmatched senders on the existing profile-name/number fallback.


### Alarm states and offline viewing

Migration `0025_alarm_snooze_state` adds snooze history and an automatic retry counter. Schedule/detail views distinguish Scheduled, Ringing, Snoozed, Dismissed and Missed. By default, an unanswered ring lasts one minute and automatically snoozes at most twice; Settings/event overrides can reduce or disable retries and change ringing duration; manual snooze resets that allowance. Android performs these actions locally. Browser automatic retries require connectivity.

Android attempts authenticated synchronization after actions and every two seconds while ringing (accelerated from 15 seconds), using the existing WebView session and CSRF protection, ensuring that dismissing an alarm on Windows or web silences Android ringing and vibration within two seconds. An active browser ringing overlay also polls every two seconds so cross-device dismissals close the web modal and halt audio within two seconds. The server's due-alarm and native state sync endpoints suppress stale alarms past due by more than two minutes, and device stores discard triggered alarms older than 60 seconds on reconnect rather than firing stale alerts. Firebase sends best-effort state invalidations to other Android installations. Open browsers clear obsolete ringing overlays on the next due check (normally ten seconds, accelerated to two seconds while ringing); schedules refresh periodically. Offline or expired-session devices reconcile on reconnect/sign-in. No instantaneous synchronization is promised across disconnected devices. Unchanged native schedules are preserved rather than cancelled and rearmed each sync.

The last loaded schedule, alarm list, preferences and profile are cached locally for up to seven days and cleared on logout/account change. An offline banner distinguishes saved information from live data. Scans, new messages and server edits still require a connection; native ringing controls work offline. No live due-alarm poll or credential is cached. A native APK includes its UI assets; browser offline launch also depends on its cached assets.

Native screens apply system-bar/cutout insets and provide accessible icon controls plus Details. Exact timing and lock-screen permissions still matter; Android can show a heads-up banner while the phone is in use. Deploy the migration and build a new APK before device testing. The revised native compilation and physical acceptance remain pending; frontend and backend checks do not prove Android delivery.

### Schedule and alarm screen follow-up

The schedule opens on Active, with Today and Completed tabs. Completed contains dismissed or missed alarms and ended events; a current snooze stays active even after the original event ends. The server filters before pagination, so old events cannot crowd upcoming events out of the first page. Completed pages show newest events first. Dashboard Next up uses the latest alarm state and the snooze time, and refreshes after local alarm actions or native synchronization.

Connection failures must persist for five seconds before the offline banner appears; a successful connection cancels the warning. This avoids a brief startup failure immediately showing an offline message. The banner still appears for sustained loss of connectivity.

For an explicit "today at 8:30" entered after noon, Cue chooses 8:30 PM when that evening occurrence is still ahead. Explicit AM, a leading-zero 24-hour clock, historical wording and time ranges are not reinterpreted by this rule. If the evening occurrence has also passed, Cue does not move an explicit today to tomorrow.

The Android alarm screen now includes an inline stepper pill (`[ − ] Snooze X min [ + ]`) allowing users to increase or decrease snooze duration directly on the ringing surface before snoozing, alongside the clock, readable saved event information, Details link, and circular snooze/dismiss icons. The web alarm modal similarly includes `[-]` and `[+]` stepper buttons, quick minute chips, and a custom duration slider directly on the ringing dialog. It still renders natively without network access. Rebuild and install the APK to get this screen. The ongoing alarm notification includes expanded event information. Android controls heads-up presentation while unlocked; Cue does not request general draw-over-other-apps access. Full-screen permission supports persistent heads-up alarms on Android 14, but device settings and implementation still matter. The one-minute ringing limit and automatic snoozes remain in effect.

The owner reports that the prior APK's full-screen alarm works. This revised screen still requires APK compilation and physical-device checks, including large text, a locked and unlocked phone, and opening event details. That report is not verification of this new UI.

## Notification actions and individual alarm settings

Migration 0026 adds a separate notification sound, per-event alarm overrides, review-message notifications and per-device discovery delivery receipts. Deploy the backend migration before installing a rebuilt Android APK. New incomplete detections now queue Needs review alerts; historical review messages are not replayed in bulk.

Android detection notifications offer Approve, Review and Dismiss. Approve uses an authenticated, CSRF-protected background request and saves the returned local alarm schedule without launching Cue. Review opens the matching event or incomplete message details, even outside the first loaded page. Incomplete messages require review before approval; they offer Review and Dismiss. A failed action keeps the original Android notification available and shows a retry message. The connection and signed-in session must be available for approval. Alarm notifications also have Details.

Discovery delivery records each successful native device separately so one failing device does not make successful phones ring again. Handled or expired detections stop retrying. Android deduplicates received update IDs locally, and state synchronization removes obsolete notifications. Cross-device cleanup is best-effort while online; an offline device cannot immediately learn that another device handled an item.

Settings has separate notification and alarm sound selections with an immediate preview. Radar, Siren and Rapid pulse are additional original tones; existing bundled sounds and persistent alarm behavior are preserved. Snooze accepts whole minutes from 1 to 1440. Edit an event to override its alarm sound, notification sound, snooze, sound-enabled, repeat or full-screen settings, or reset individual options to Settings defaults. Lead time is editable too. Preference-only edits preserve the current snooze or dismissal. Saved native schedules, browser alarms and push payloads resolve the same defaults. Browser system notifications use sounds controlled by the browser/OS; custom sound selection applies to native notifications and in-app alarm audio.

Dashboard Next up excludes alarms that have begun and events whose start has passed, except currently snoozed alarms. The active ringing controls remain available separately. The one-minute ring window and up to two automatic snoozes remain unchanged.

Focused verification covers ten new backend cases, the existing 23 alarm/notification backend cases, nine frontend sync/cache cases and the production frontend build. Native APK compilation, background action execution and audible comparison on a physical phone remain pending. Record the APK commit, Android version, permissions, locked/unlocked state and connection for the acceptance evidence. No historical report measurements were changed.


## Reminder levels now schedule alarms

Migration 0027 stores each event's optional lead-time override. Standard schedules reminders 7, 3 and 1 days and 2 hours before; Gentle uses 1 day; Intensive uses 30, 14, 7, 3 and 1 days and 6, 3 and 1 hours. Every level also includes the 30-minute reminder, optional advance alert and event-time alarm. Duplicate times are combined and elapsed times are skipped. If the advance time has already passed, that alert is skipped; the actual alarm is always at the event time.

Custom cadence repeats the selected advance interval and uses 1-hour steps through 11 hours before, 2-hour steps through 10 hours before, 5-hour steps through 10 hours before, or no additional hourly reminders. Cadence points use ordinary reminder notifications and the notification sound. The optional advance alert may ring/full-screen once; only the event-time alarm offers snooze and missed-alarm retries.

Changing an event's level, custom cadence, lead time or start time rebuilds only future untouched reminders. Snoozed, ringing and acknowledged occurrences are retained. Dismissing one occurrence does not cancel later reminders for that event; use Cancel alarm to stop its remaining reminders. The dashboard and schedule prefer a live snooze, then the next live occurrence. Repeated confirmation does not recreate an existing schedule. Existing schedules are not bulk-expanded: newly confirmed events and explicit schedule edits use the new cadence.

Focused automated checks cover level timing, custom intervals, deduplication, editing with an active snooze, retained lead overrides, invalid levels and dashboard selection. Physical-device cadence delivery remains pending. Native devices cache a bounded upcoming schedule (currently up to 60 alarms); prolonged offline use cannot replenish that cache. Apply all pending migrations before deploying this revision.

## Reminder notifications and mobile setup

Migration 0028 separates cadence reminders from the main alarm. Cadence points use one notification chime and a Details action, with no full-screen alarm activity, looping sound or snooze controls. Migration 0030 subsequently separates the lead-time advance alert from the event-time full alarm. Dismissing a reminder leaves that main alarm active. Event cards reflect the main alarm's status. The dashboard distinguishes scheduled alert occurrences from the number of events.

The upgrade classifies existing untouched cadence occurrences while retaining a main alarm, single legacy alarms, history and active snoozes. Deploy the migration, install a rebuilt Android APK and open Cue to synchronize before testing the new reminder behavior. An older installed APK can still use its previously cached full-alarm behavior. Normal Android reminder notifications can appear on the lock screen or as a heads-up banner according to device settings; they do not force a full-screen overlay.

Permission setup shows one missing permission at a time: notifications, precise timing, then full-screen alarms when that feature is enabled. Dismissing a prompt hides it for a day; occasional in-app nudges are limited to once a week per permission. Browser setup uses browser capabilities and existing push registration guidance. OS permission prompts require the user's Enable action.

Android Approve and Dismiss actions are stored locally before networking. A network-constrained job retries uncertain results with backoff, using the idempotent server endpoint; an HTTP timeout no longer immediately claims the action was lost. Expired authentication requires signing in again. Queued actions are account-scoped and cleared at logout. Background job timing is controlled by Android and requires device evidence; an approval is not confirmed locally until the server response is reconciled.

Connection failures are checked against the small health endpoint. A transient GET failure retries once if Cue is reachable. Compact connection and recovery pills replace the large connection banner. Dashboard, inbox, schedule and history navigation reuse account-scoped in-memory snapshots while refreshing. Saved offline schedule/rules data remain separately bounded; new source messages are not added to persistent browser storage. Mobile login and signup have safe-area spacing, larger inputs and a scrolling page layout.

Unresolved review/approval notices repeat according to the user’s preference; Automatic is the default. Failed provider deliveries retry within each round; approved or dismissed notices stop. An offline phone cannot immediately receive new remote scan results. The configured discovery push expiry is six hours, so reconnecting may deliver a queued notice before expiry, subject to provider and device behavior. Already synchronized local reminders and alarms can fire offline; cloud scanning requires the server and source connection to remain available.

Automated checks cover reminder/main-alarm separation, migration classification, notification sound selection, cached navigation, account isolation and connectivity verification. Browser checks at 320px and 390px confirmed readable auth layouts, no horizontal overflow, cached schedule navigation and connection pills. Android APK compilation, background approval execution, notification audio and physical-device delivery remain unverified for this revision. Report evidence must not describe those as passed.

## Repeat review and approval notices

Migration 0029 adds the notice-repeat preference and delivery-round tracking. Automatic is enabled by default for both existing and new users. Settings also offers Off, every 30 minutes, hourly, every 6 hours, every 12 hours, daily and weekly. These notices are ordinary notifications using the notification sound, not full alarms.

Automatic chooses weekly when the event is more than 7 days away, daily within 7 days, every 12 hours within 2 days, every 6 hours within a day, hourly within 6 hours and every 30 minutes in the final hour. Review messages without a reliable event time repeat daily in Automatic mode. Repeats stop after approval, dismissal, or the known event start; alarm-set confirmations never repeat. Switching Off prevents further repeat delivery, including a queued repeat round that has not yet been sent.

The existing server notification dispatch job checks repeat eligibility; no extra browser polling is added. Delivery occurs on the next dispatcher run at or after the interval, subject to connectivity. Only one new round is created after a gap, without replaying every missed interval. Enabling the preference or deploying its default can make an older unresolved notice immediately eligible for one repeat. Web and native delivery receipts are retained per recipient per round so a failed recipient does not repeatedly alert successful recipients. Android uses the round sequence to reject duplicate or older deliveries; a rebuilt APK is required for this behavior.

Eight focused automated tests cover interval selection, default settings, stop conditions, unknown event times, per-round deduplication, browser retry receipts and preference validation. Existing notification regression tests and TypeScript checks pass. Physical-device timing, repeat sound and notification replacement remain pending acceptance evidence; historical report results are unchanged.


## Advance alerts, event-time alarms and Gmail linking (7 October 2026)

Migration 0030 separates the configurable advance alert from the actual event-time alarm. A 12:55 event with a 15-minute advance alert gets “Event in 15 minutes” at 12:40 and its actual alarm at 12:55. Settings > Advance alert and each event's lead override control the advance time; zero disables that extra alert. Tier cadence reminders remain separate ordinary notifications.

Advance alerts may use full-screen presentation and the alarm sound for the selected ringing duration (one minute by default). Got it acknowledges only that alert. They have no snooze control or automatic missed-alert retries. Actual alarms retain snooze, dismiss and the existing two missed-alarm retries. Reminder titles show remaining days, hours or minutes. Cancel alarm is a separate action on reminders and advance alerts: it cancels that event's remaining alerts without deleting the event. Android saves this cancellation offline and synchronizes it when connected; other devices cannot learn it while disconnected. Automatic-alarm notices provide Dismiss alarm and Details. Notification action availability remains OS/browser dependent.

Android Gmail linking uses the system browser and a signed, expiring, one-use server link attempt, then a Return to Cue link. No Google refresh token enters the app. Install a rebuilt APK for the browser plugin; a web deployment alone is insufficient. Keep the Google redirect URI set to https://cue-nb8t.onrender.com/api/email/google/callback/ for the current service.

Gmail scans skip message bodies already recorded by provider ID. Cron delivers newly detected review/approval notices in the same scan run. The HTTP cron email interval remains 300 seconds by default (CUE_EMAIL_SCAN_INTERVAL_SECONDS, minimum 60), avoiding an automatic increase in polling costs. Scan now remains available. A working scheduler, active service and provider connection are still required. The Gmail scan currently considers at most the latest 100 matching messages; larger backlogs need pagination work.

Verification: focused backend checks, TypeScript and the frontend production build cover this revision. Live Google consent/return, native APK compilation, lock-screen delivery, timing on physical devices and cancellation between disconnected devices still need device acceptance. Apply migrations, rebuild/install Android and synchronize before testing; old APK caches can retain the old lead-time alarm behavior. Migration 0030 splits future untouched lead-time alarms only, preserving handled, ringing and snoozed legacy rows.

## Sound preferences, uploads and WhatsApp bursts (7 October 2026)

Settings offers an optional advance alert: 0 turns that extra alert off while cadence reminders and the event-time alarm remain active. Changes update future active events that use the Settings lead time; event overrides and cancelled alarms are preserved. The event editor can explicitly return its advance time to Settings. Audio and delivery options inherit Settings unless overridden on the event; resetting those overrides restores inheritance. Reminder patterns are stored on each event when created and remain editable per event.

Notification audio defaults to a maximum of 3 seconds; a slider selects any whole second from Silent (0) through 10 seconds. Alarm ringing is configurable from 5 to 120 seconds (default 60). Missed actual-alarm retries can be off, once or twice (default twice). Vibration is independently selectable. Advance alerts still never auto-snooze. Event overrides support the same ranges. Duration sliders also set default and per-alarm snooze (1–1440 minutes), and the optional advance alert (Off through 30 minutes). The long-range snooze slider uses a curved scale; adjacent buttons and arrow keys adjust exact minutes. Discrete sliders select custom reminder cadence and review/approval notice repeat intervals. An event can keep each Settings default or enable its own duration override. The next Android source build corrects PCM byte-length calculation so notification clips fill the selected length, repeating short tones even at the three-second default. Its new cache files and notification-channel IDs let updated installs adopt the corrected audio. Android uses the selected alarm ring duration/retry count. Open-browser audio also stops at the selected limit. The optional Windows desktop helper uses the same inherited sounds, duration and retries, and suppresses a duplicate system tone; its physical playback remains unverified. Browser system notifications and iOS retain platform-controlled sound length, vibration and available sounds; these controls cannot override OS policy.

Your sounds accepts audio files up to 15 MB that the browser can decode. Cue normalizes the first 10 seconds to mono PCM16 WAV at 16 kHz before uploading; the server validates format, duration and size. Each account can retain five clips (about 1.6 MB total audio). CustomSound is account-owned database storage, avoiding dependence on Render's temporary media filesystem. The API lists metadata without audio bodies; authenticated immutable clip responses and Android's local files reduce repeat downloads. Select the uploaded sound under Alarm sound or Notification sound and save Settings. Used sounds cannot be deleted until their references are changed. Custom playback is implemented in Cue and Android; iOS and browser system notifications use supported system/bundled sounds.

Migrations 0031 and 0032 add custom sound storage, flexible delivery preferences and the updated sound constraint. Migration 0033 caps Settings and event advance alerts at 30 minutes and converts untouched earlier advance alerts to ordinary reminders; open the rebuilt Android app online to refresh saved schedules. There are now 15 application models plus Django User and 33 dashboard migrations. Android must be rebuilt and synchronized online to cache uploaded clips before offline alarm testing. Cache/download errors remain failures to synchronize, rather than reported successful saves.

WhatsApp now accepts live batches and catch-up messages since its stored listening cutoff. An encrypted local inbox queues up to 1,000 messages or 4 MB, processes them in order and retains later messages while temporary ingestion failures retry. Permanent failures retain the queue for repair/restart. Worker restarts on the same filesystem can recover it; Render filesystem replacement/redeploys cannot be claimed durable. Historical synchronization remains disabled. Trigger/ignore rules and extraction still determine which messages become events or review items.

When the WhatsApp worker saves a newly detected item, Cue now attempts its native and browser discovery pushes immediately in a background task; the minute cron remains the retry path. This removes a scheduler wait after ingestion but cannot speed up WhatsApp delivery or guarantee when Android displays an accepted push. A phone running Cue needs to open the app and grant notification permission after installation so its device token can register; it does not need to stay open for later FCM delivery. The WhatsApp Connected indicator confirms the worker socket is open, not that a particular sender's message was delivered. A brief failed startup health check no longer shows the connection pill unless the failure persists for five seconds. Live two-phone timing and delivery after app closure remain to be verified.

Focused automated checks cover upload validation/ownership, inherited and overridden preferences, preserved cancellations, ordered message bursts, duplicate IDs, temporary failures and catch-up filtering. Browser checks cover decoding/upload selection and saving controls. Physical Android audio, offline playback, OS channel behavior and live WhatsApp/provider delivery are pending evidence. No new deployment or production-device pass is claimed.

Inbox badges count pending meetings and messages needing review, rather than opened messages. Confirming, dismissing or merging a meeting, and dismissing a review message, now updates the shared badge without waiting for the next minute poll. Approving a review message moves it into pending meetings, so the combined badge may stay the same until that meeting is confirmed or dismissed. Optimistic removals restore the count if a request fails, and server reconciliation picks up changes made on other devices.

Settings alarm previews now stay open during due-alarm polling. Inside the Windows app, the Settings buttons request the same native alarm and advance-alert test windows as the tray menu; this requires an updated desktop executable. Browser early-event notifications avoid Snooze even if an older payload calls them alarms, so future early alerts offer Details and Cancel alarm. The mobile alarm card has softer rounding, a mint/cream gradient and more spacing; duration sliders permit vertical page scrolling with a smaller drag target. Test these surfaces on installed devices after deployment.

Install choices follow the device: Android APK, Windows installer, or a web-app install path, with other devices behind a toggle. The APK and installer are served from the separate public GitLab `cue-downloads` project, pinned to a verified repository commit so a later file replacement cannot silently change the advertised build. Both files were downloaded without sign-in and matched their local SHA-256 hashes. The small `/api/downloads/` response uses these URLs by default; `CUE_ANDROID_DOWNLOAD_URL` and `CUE_WINDOWS_DOWNLOAD_URL` can override or disable either one. Keep large binaries off Render to protect bandwidth. Device installation and long-term GitLab traffic capacity still need acceptance checks.

Native update notices compare the installed Android build code or Windows companion version with version metadata in `/api/downloads/` on startup and when the app returns to view, at most once every six hours. The advertised files are Android build code 23 (`Cue-Android-v23.apk`) and Windows companion version 0.2.9 (`CueSetup-v0.2.9.exe`) served from the public GitLab `cue-downloads` project. Anonymous downloads returned HTTP 200 with matching file lengths. An overridden URL suppresses update prompts until its matching `CUE_ANDROID_VERSION_CODE` or `CUE_WINDOWS_VERSION` is configured. Upload and verify a new binary before advancing that metadata; a source push alone never updates installed native apps. Users must install a newer binary themselves; Windows users should quit the tray app first. Android build 15 includes the optional notice; it lacks the required-update screen added later. Device acceptance of the notice and in-place upgrades is pending.

To release a newer native build, run the appropriate manual GitHub Actions workflow on the intended source commit, download its artifact and record its version and SHA-256 hash. The Android workflow uses its run number as the APK version code; increase `windows_companion/Cue.Companion.csproj`'s `<Version>` before building a newer Windows installer. Upload the verified files to the public GitLab `cue-downloads` project, download them anonymously and confirm their hashes match. Copy the resulting GitLab commit SHA, then change the matching pinned URL and version in `dashboard/views.py`'s `api_downloads` defaults and update `dashboard/test_downloads.py`. Push the Cue change, wait for Render to deploy, and check `/api/downloads/` and `/download` before asking users to update. If Render environment URL overrides are used instead, set the matching `CUE_ANDROID_VERSION_CODE` or `CUE_WINDOWS_VERSION` too; otherwise Cue suppresses that platform's update notice. Keep an older compatible server API available during the transition. The minimum-supported versions `CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` and `CUE_WINDOWS_MIN_SUPPORTED_VERSION` default to off. After a newer binary containing this feature is publicly verified and installed on test devices, an owner can set a minimum no higher than the advertised version. Supported older clients then show a non-dismissible required-update screen while online; their locally saved alarms can still ring, and offline access remains available. This is a client-side gate, not server rejection: APKs built before this feature cannot be retrofitted with it, and Android code-15 does not contain it. Keep the old server API compatible until users have a safe path to upgrade.

## Version and project credit

Settings shows an About Cue card, while sign-in, sign-up and the public download page show a compact version and project credit. The credit uses the report author's name, Department of Computer Science and Lagos State University, without the student number. Web and PWA display the frontend package version; only the year appears in the copyright line. Android displays its installed app version and build code; Windows displays the companion version plus the hosted web build. The copyright year follows the device clock. These labels identify the code in use and do not advance the advertised download version. The public downloads now advertise verified Android code 17 and Windows 0.2.1 from a commit-pinned GitLab link. The Android code-16 candidate is a local build and is not a public release.

## Native release verification

The Android code-17 APK and Windows 0.2.1 installer were built from source `9cdf060`, uploaded to public GitLab, and anonymously downloaded from a commit-pinned URL. Both files matched the local QA hashes and the APK signer matched code 15. Minimum-supported versions remain off. Publishing verified files does not test an installed update or enforce a server minimum.

The source commit `9cdf060` produced local candidate Android build 17 and Windows installer 0.2.1. Their SHA-256 hashes and matching Android signer are recorded in `private-docs/current/evidence/CHANGE_NOTES.md`. The Android artifact bundles the current version/credit UI and required-update screen; three focused update-policy tests passed. The public GitLab copies matched the ignored local QA files. `/api/downloads/` now advertises Android 17 and Windows 0.2.1. Installed-device notice and upgrade acceptance remain pending.

## Native download filenames

Future workflow files use `Cue-Android-v<versionCode>.apk` and `CueSetup-v<major.minor.patch>.exe`; the filename contains no source commit. Android gets its code from the manual workflow run number, while Windows takes its version from the companion project and installer. Record the source SHA, signing identity, size and SHA-256 separately. The currently uploaded Android 19 and Windows 0.2.5 files retain their earlier commit-bearing names; do not rename them on GitLab without updating the links. A filename is not an update mechanism: verify each public file and pin its GitLab commit before advancing `/api/downloads/` metadata. Retain older files for rollback.

The Windows companion is the sole due-alarm presenter inside its embedded Cue view; that view no longer polls and rings a second copy. On schedule refresh, the companion stops an open native alarm or reminder if another device has dismissed or rescheduled it. A delayed offline dismissal of the same alarm can also win after another device's snooze reaches the server first; an unrelated schedule edit still keeps its revision check. The owner observed both devices ring offline, but also reported a short desktop ring and a later hidden in-app ring after reconnecting. This source correction passed 14 focused backend action tests, a Windows source build and a frontend build. It requires a new Windows installer and hosted frontend deployment; the public 0.2.1 installer does not contain the native-window correction. Cross-device and audio-duration behavior still need a controlled device retest.

Windows workflow run `37899851997` built `CueSetup-dcfdd47-v0.2.2.exe` from source `dcfdd47` (SHA-256 `00FCF25D3BA0E9F6BF931B2290D68A3910CCD27B9F16AC48809BBAE34E7811E9`). It installed locally over the owner's Cue app, whose executable now reports 0.2.2.0 and is running. The new installer is not yet uploaded to public GitLab or advertised by `/api/downloads/`, which still points to 0.2.1. Actual two-device behavior remains to be tested.

Windows 0.2.3 corrects sound-length behavior. A scheduled reminder now loops its selected WAV only until the configured notification length, including short clips; zero stays silent. Native alarm and advance-alert previews use the saved or currently selected Windows Settings sound, duration and Keep ringing choice instead of a fixed 15-second, one-shot sample. Real alarms still use each event's effective settings: Keep ringing off intentionally plays a clip once, while Keep ringing on loops it until the alarm duration or an action ends it. Physical sound-length acceptance is pending; the public download remains at 0.2.1.
Windows workflow run `37904786825` built the 0.2.3 installer from `1bbbb8a` (SHA-256 `8D37FB7E32CB398618AB8B6D36B469A8BA215BB3176A95B7AA6ED44317CCD817`). The verified installer upgraded the owner's PC; the installed executable reports 0.2.3.0 and Cue restarted. Actual playback length on a due reminder and alarm still requires a timed device test. The public GitLab installer and download metadata remain at 0.2.1.

The next sound-duration correction targets ordinary scheduled reminder notices. Android's cached PCM WAV previously counted frames but not bytes per frame, making a selected length roughly half as long for mono PCM16. The Android source now calculates the full byte length, repeats short tones to fill any positive selected length, and uses fresh cache/channel versions so existing installs do not keep the old sound. Its manual workflow compiles the instrumentation-test source without running device tests; the first test-APK packaging attempt hit duplicate Kotlin classes from plugin dependencies. Windows 0.2.4 source constructs a finite WAV for the selected reminder length, loads it before playback, and falls back to Cue classic if a chosen non-silent clip cannot play. An open Cue web page also repeats a short reminder clip for the chosen length; browser/OS push sound while Cue is closed remains platform controlled. The native candidates need timed device acceptance and verified public file uploads before the download versions advance.

Windows workflow `37908497666` built `CueSetup-2657a9f-v0.2.4.exe` (36,000,697 bytes; SHA-256 `2A636C4F476EF0E2E4426AF3EE81C59E1B1A1FFAB8CA24346986B8993A88AC2D`); it upgraded the owner's installed companion to 0.2.4.0 and Cue restarted. Android's first test-APK packaging run failed after app and test Java compilation; corrected workflow `37919302146` built `Cue-Android-f771a3a-v19.apk` (17,304,334 bytes; SHA-256 `BD2C1940519551BACA1616EF8F0435923ACA259C3D3694327304AB40941764A6`). Its version code is 19 and its APK v2 signing certificate matches public code 17. The live web page serves the rebuilt sound bundle. These are build, signature, installation and deployment checks, not a timed sound test. Public `/api/downloads/` still advertises Android 17 and Windows 0.2.1 until new binaries are uploaded and their links verified.

Windows 0.2.5 also applies the selected notification sound and 0–10-second duration to actionable detection and Review windows. Previously those windows were silent even when scheduled reminder notices had audio. Test notification and reminder windows now share finite-clip playback and fallback to Cue classic only for a non-silent sound that cannot load; routine sync/status windows remain quiet. Workflow `37920577526` built `CueSetup-ecb80c3-v0.2.5.exe` (36,004,721 bytes; SHA-256 `D78E6A70CD611EC274BF98FA923950A184F8703CD988988840BC58763E4DB826`). It upgraded the owner's PC and Cue restarted with installed file version 0.2.5.0. Audible real-notice and reminder timing still need device checks; the public Windows download remains 0.2.1.

On 9 October, the owner reported that Android 19 and Windows 0.2.5 work, that both public GitLab download links work, and that the Windows notification and reminder previews sounded for about ten seconds at the saved length. The default API links now advertise Android code 19 and Windows 0.2.5 at GitLab commit `ca0761889906c35ecec69f1008a1e6aa50e658d4`; both pinned URLs returned HTTP 200. No build workflow was run for this link and naming update. Minimum supported versions remain off. Detailed device scenarios and public-file hash equality were not independently recorded.

On 10 October, Windows Companion delivery latency and notification context parity were addressed:
- **Lightweight Conditional Polling (Option 2)**: To prevent new notifications from getting caught in the legacy 5-minute sync window without straining server or database bandwidth, the companion now uses conditional version checks (`GET /api/native/sync-check/?v=...`). It tests a 16-character SHA-1 state version every 15 seconds during active keyboard/mouse use (`GetLastInputInfo` idle time under 5 minutes) and backs off to 60 seconds when idle, backed by a 10-minute safety fallback full sync. Any state change on the server triggers an immediate full sync (`/api/native/alarm-state/`) within 10–15 seconds. Active ringing alarms maintain 2-second accelerated sync.
- **Notification & Alarm Message Quotations**: Following the pattern established for Review notices, detected items (`detected`), auto-scheduled confirmations (`alarm_set`), and ringing/due alarms across Web push (`_payload`), native mobile push (`send_native_push`), Windows Companion, and browser system notifications now include a bounded source-message excerpt in quotation marks (`· “{excerpt}”`) providing immediate context. All 24 targeted and 240 full Django backend tests, 36 frontend tests, and 20 WhatsApp bridge tests passed. Windows companion compilation in Debug and Release mode succeeded.

On 11 October, native releases and download endpoints were updated:
- **Native Release Links**: The default `/api/downloads/` endpoint and public `/download` page now advertise Android build code 23 (`Cue-Android-v23.apk`, 17,327,614 bytes) and Windows companion version 0.2.9 (`CueSetup-v0.2.9.exe`, 36,011,426 bytes) hosted on the public GitLab `cue-downloads` repository.
- Both download URLs were verified via anonymous HTTP requests returning status 200:
  - Android: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/main/Cue-Android-v23.apk?ref_type=heads&inline=false`
  - Windows: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/main/CueSetup-v0.2.9.exe?inline=false`
- Minimum supported versions (`CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` and `CUE_WINDOWS_MIN_SUPPORTED_VERSION`) remain off (0 and empty string).


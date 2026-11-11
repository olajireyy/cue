# Cue

Cue turns meeting and event details in messages into reviewable reminders. It combines a React interface, a Django backend, rule-based text extraction, and WhatsApp and email connections.

**Built by Jibril Olajuwon Olajire.** For architecture, maintenance, deployment, and transfer of ownership, read [README_HANDOVER.md](README_HANDOVER.md).

For academic assessment or a flash-drive copy, start with [Supervisor submission and independent setup](#supervisor-submission-and-independent-setup). It explains the local demo and which files to submit without sharing production accounts or secrets.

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

The web app shows plain-language action errors and has a device-aware Android/Windows download banner on ordinary browser visits. Installed Android, Windows and standalone PWA views hide that banner. The small public `/download` page also lists installation choices without sign-in. Large binaries are hosted outside Render; the browser site remains usable without installing an app. Settings organizes preferences into clean collapsible groups with live status badges (Account, Reminders cadence, Sounds & ringing, Device alerts & push, Password security, Contacts manager, and Data reset), keeping explanations brief and linking to Help for detailed cadence, sounds, and device permissions. The Device Alerts section keeps a compact install/download choice visible while collapsed; expand it for the full push and permission controls.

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
npm --prefix frontend ci --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=180000
npm --prefix whatsapp_bridge ci --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=180000
.\venv\Scripts\python.exe manage.py migrate
$env:CUE_WHATSAPP_TRANSPORT = 'socket'
$env:CUE_WHATSAPP_BROWSER_ENABLED = '0'
.\venv\Scripts\python.exe run_app.py
```

The npm flags reuse cached package data, skip the extra audit/funding requests, retry failed registry fetches once, and cap a fetch at three minutes. A first install still needs a reliable connection to the npm registry; run `npm audit` separately when reviewing dependency advisories.


Open `http://localhost:5173`, register, then follow setup. Manual scanning works without connecting a provider. The launcher supervises Django, Vite, and the local worker. Keep it running for local background processing. `run_app.bat` is the Windows shortcut once dependencies are installed. If the frontend dependencies are missing, run `npm --prefix frontend ci --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=180000` from the repository root before launching it again.

Environment values must be set in the process environment; Cue does not automatically load a `.env` file. Without a database URL, migrations create local `cue.db`. For the legacy browser transport, install Chromium with `python -m playwright install chromium` using the virtual environment and explicitly enable the browser transport.

## Rules and Settings

**Rules** contains detection words: trigger keywords and ignore keywords. **Settings** contains reminder patterns, custom intervals, Auto-confirm, sound, and snooze preferences. Each page saves its own fields without resetting preferences managed by the other page. Reviewing detection rules is a separate onboarding step.

Auto-confirm approves eligible future detections automatically. Possible duplicates, same-time conflicts and past events still go to Review even when it is enabled; the Inbox and Settings explain this safety exception. The scheduling path creates the selected reminder cadence, an optional advance alert and an alarm at the event time.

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

Tests exercise application behavior and mocked provider failure paths. The owner also verified that a Cue alert reached a phone and sounded. Additional device/platform scenarios and real-provider connectivity need separate acceptance tests.

Android device alarms use a native implementation for local scheduling via AlarmManager, a dedicated ringing screen, and offline snooze/dismiss controls. See [Android alarm acceptance checks](frontend/android/ALARM_TESTING.md) for permissions and build commands.

## Deploy

`render.yaml` uses `Dockerfile.render` and `start_render.sh`. The startup script applies migrations, restores saved socket sessions, and starts Gunicorn. WhatsApp socket workers restore both session credentials and any pending retry queue from the database, allowing unsent message bursts to survive Render instance replacement while using an encrypted local file for fast worker restarts. Configure a persistent PostgreSQL database, stable application/encryption keys, allowed hosts, and HTTPS origins. Render's liveness probe uses `/api/live/` without querying the database; `/api/health/` also checks database readiness.

Configure an external scheduler to POST to `/api/internal/cron/tick/` every minute with `Authorization: Bearer <CUE_CRON_TOKEN>`. A `202 queued` response means the process accepted a tick; logs report whether it ran or skipped because another PostgreSQL-connected process held the cron lock. The hosted startup does not launch the general email/push worker, so the scheduler is required.

When moving to a new Render service, follow the handover guide's migration checklist before linking accounts. Preserve the credential-encryption key when reusing the database (it secures both integration credentials and per-user message field encryption at rest), and update the scheduler, OAuth callback, and native app API origin. Bandwidth optimizations reduce usage but do not guarantee staying within provider quotas.

See the handover README for the complete environment checklist, Gmail setup, push credentials, native build instructions, recovery, and operational limits. The Android build workflow uses persistent signing secrets and increments the version code per build run, producing signed APKs for testing.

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
.github/workflows/        Native builds and private cloud backup workflow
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

The curated source hand-in is `Cue_Submission/Cue_Source_Code_Submission.zip`; the local submission folder and defense-preparation materials are intentionally excluded from GitHub. Ignored files remain local. The Windows installer in `windows_companion/installer-output/` and older EXEs in `private-docs/history/` are local build artifacts, not separate source versions; use the build workflow for a new release. Do not remove a session, credential, database or backup during documentation cleanup.

## Current boundaries

The common approval and Auto-confirm path expands the selected tier cadence and schedules an event-time alarm. The default application timezone is `Africa/Lagos`. Hosting interruptions, provider changes, phone settings, and connectivity can delay reminders. The owner verified alert receipt and sound on a phone; recheck the released build and separately verify platform-specific Android/iOS conditions at handover.

Alarm presentation displays the event title first and keeps its sender and WhatsApp group on a separate source line when known. Titles retain descriptive phrases while omitting redundant suffixes. Web, Windows and native Android alarm and advance-alert screens share a light layout with live device time, scheduled time, and expandable Details (showing a bounded saved-message excerpt and venue) above the actions. Mobile Snooze and Dismiss are round icons on actual alarms, while advance alerts use Got it and Cancel alarm. Settings provides interactive previews for both alert kinds.

For local layout review, run the frontend development server and open `/alarm-preview.html` for an alarm or `/alarm-preview.html?kind=heads_up` for an advance alert. These pages use fictional event data and are not part of the production build.

No license grant is included in this repository; agree on ownership and redistribution rights with the project owner before reuse.

## Device alarm capability and Windows desktop app

Settings explains which sound controls apply on each platform. Cue can preview selected sounds and ring while its web page is open. Background browser and iPhone Home Screen push use platform-controlled notification audio; the PWA does not schedule offline device alarms or display the native Android alarm screen. iPhone native alarm work is deferred.

`windows_companion/` provides a native Windows companion app combining a WebView2 window for the hosted Cue interface and a system tray alarm scheduler in the same process. The Windows installer (`CueSetup.exe`) installs for the current Windows account, opens Cue at finish, and offers optional startup at Windows sign-in. The installer contains the self-contained app and Microsoft's WebView2 bootstrapper, so users do not need Python or a separate .NET installation. WebView2 installation and first sign-in require internet if the runtime is not already present. The ordinary browser version remains available and uses the same Cue account and server data.

Closing the Cue window leaves the tray app running; **Quit** in its tray menu stops it. The optional startup setting opens Cue when that Windows account signs in. It stores a bounded upcoming schedule, audio clips, session, and unsent actions encrypted for the current Windows account. Cached alarms ring and can be snoozed or dismissed while offline if Windows is running and Cue remains in the tray. It sends queued actions and refreshes on reconnection. A failed queued action does not prevent the companion from fetching newer alarms and notices; the action remains queued for retry.

Actual alarm forms request foreground attention and offer Snooze (with inline `[-]` and `[+]` duration adjustment stepper controls), Dismiss, and Details. While an alarm or reminder window is active, the companion polls the server every two seconds (accelerated from its steady-state schedule), so dismissing or snoozing the alarm on Android or the web automatically closes the desktop card and silences playback within two seconds. If an alarm's scheduled time passed by more than 60 seconds while the computer was offline or sleeping, the companion suppresses the ringing window on reconnect and records a missed action.

Advance alerts offer Got it, Cancel alarm, and Details. The full-screen card shows scheduled time and venue, while Details expands to a scrollable excerpt of the source message. Ordinary reminders use a compact notice showing countdown, title, source sender caption, time, location, quoted excerpt in quotation marks, expandable message details, Cancel alarm, and Got it, matching Android reminder notifications. Actionable desktop notices provide complete parity with Android: detected items offer Approve (posting directly to the native discovery action API), Review (opening the item in Cue), and Dismiss; confirmed alarm notices offer Details and Dismiss alarm; review notices offer Review and Dismiss.

Successful alarm-affecting edits inside the desktop window trigger an immediate local schedule refresh. The companion uses a 15-second conditional sync-check against `/api/native/sync-check/` to refresh when changes occur without polling the full schedule on every tick, backing off to 60 seconds when idle. WebView2 does not implement Web Push, so the companion uses its dedicated native alert windows; use the ordinary browser site separately for Web Push notices.

Review notices lead with the sender (and WhatsApp group when known), the saved Review explanation, what still needs checking, and a short source-message excerpt. One server formatter supplies browser/iPhone PWA, Android push, and Windows sync snapshots. Windows displays detailed items with remaining counts, and Open Cue navigates directly to Review.

Browser push distinguishes cadence reminders from actual alarms using the alert kind. Reminder actions are Details and Cancel alarm; only an actual alarm has Snooze. With Cue open, a service-worker fallback provides those actions where supported.

Hosted cron ticks use a PostgreSQL transaction-level advisory lock across processes, while local SQLite uses a process lock. This coordinates execution across workers sharing the database.

When WhatsApp supplies the linked account's saved contact label, the worker uses it for new detections and stores it in encrypted session state. If WhatsApp supplies no saved label, Cue shows the sender's profile name (without a leading `~`) beside a phone number when available, or falls back to profile name or identifier.

### Contacts Manager and caller ID resolution

Users can import contact cards from `.vcf` (vCard) files or map manual aliases in Settings (migration `0036_contact_alias`). The Contacts Manager matches normalized phone numbers per account with chunked batch processing (batches of 500 within atomic transactions), displaying friendly names across message feeds, inbox items, and event titles.

### Alarm states and offline viewing

Cue tracks alarm states and snooze history across five explicit states: Scheduled, Ringing, Snoozed, Dismissed, and Missed. By default, an unanswered ring lasts one minute and automatically snoozes up to twice; Settings and per-event overrides can reduce or disable retries and change ringing duration. Android performs these actions locally, while browser automatic retries operate when connected.

Android synchronizes state after user actions and every two seconds while ringing using the authenticated WebView session and CSRF tokens, ensuring that dismissing an alarm on Windows or web silences Android ringing and vibration within two seconds. An active browser ringing overlay also polls every two seconds so cross-device dismissals close the web modal and halt audio within two seconds. The server's due-alarm and native state sync endpoints suppress stale alarms past due by more than two minutes, and device stores discard triggered alarms older than 60 seconds on reconnect. Firebase sends best-effort state invalidations to other Android installations.

The last loaded schedule, alarm list, preferences, and profile are cached locally for up to seven days and cleared on sign-out or account change. An offline banner distinguishes cached information from live data when disconnected. Native screens apply system-bar insets and provide accessible icon controls plus Details.

### Schedule and alarm interface

The schedule view provides Active, Today, and Completed tabs. Completed contains dismissed or missed alarms and ended events; an active snooze stays visible even after the original event ends. The server filters before pagination so older events cannot crowd upcoming events out of the first page.

Connection checks require failures to persist for five seconds before showing the offline banner, avoiding brief network blips. For an explicit "today at 8:30" entered in the afternoon, Cue interprets 8:30 PM when the evening occurrence is ahead.

The Android alarm screen includes an inline stepper pill (`[ − ] Snooze X min [ + ]`) allowing users to adjust snooze duration directly on the ringing surface before snoozing, alongside the clock, saved event details, Details link, and circular snooze/dismiss icons. The web alarm modal similarly includes `[-]` and `[+]` stepper buttons, quick minute chips, and a custom duration slider directly on the ringing dialog.

## Notification actions and individual alarm settings

Android and desktop notifications offer actionable choices:
- **Detected items**: Approve (authenticated background request), Review (opens the event or message), and Dismiss.
- **Review items**: Review and Dismiss.
- **Cadence reminders**: Details and Cancel alarm.
- **Advance alerts**: Details and Got it (acknowledging the early warning).
- **Actual alarms**: Snooze and Dismiss.

Discovery delivery records each successful native device receipt separately so one failing device does not cause repeated alerts on devices that already handled the item. Handled or expired detections stop retrying. Android deduplicates received update IDs locally, and state synchronization removes obsolete notifications.

Settings provides separate notification and alarm sound selections with instant preview (including Radar, Siren, and Rapid pulse tones). Snooze accepts whole minutes from 1 to 1440. Event editors allow overriding alarm sound, notification sound, snooze duration, volume, repeat rules, and full-screen settings, or resetting individual options to Settings defaults.

## Reminder levels and cadence patterns

Settings provides structured reminder cadences:
- **Standard**: 7 days, 3 days, 1 day, and 2 hours before the event.
- **Gentle**: 1 day before the event.
- **Intensive**: 30 days, 14 days, 7 days, 3 days, 1 day, and 6, 3, and 1 hours before the event.
- **Custom**: user-selected advance interval repeating with 1-hour, 2-hour, 5-hour, or no additional hourly steps.

Every level includes the 30-minute reminder, an optional advance alert, and the event-time alarm. Changing an event's level, custom cadence, lead time, or start time rebuilds future untouched reminders while preserving snoozed, ringing, and acknowledged occurrences. Dismissing one reminder occurrence leaves subsequent reminders active; Cancel alarm cancels remaining alerts for that event without deleting the event.

## Repeat review and approval notices

Unresolved review and approval notices repeat according to user preference (Automatic by default, or Off, every 30 minutes, hourly, every 6 hours, every 12 hours, daily, or weekly).

In Automatic mode, intervals adjust dynamically based on time remaining before the event:
- More than 7 days away: weekly.
- Within 7 days: daily.
- Within 2 days: every 12 hours.
- Within 24 hours: every 6 hours.
- Within 6 hours: hourly.
- In the final hour: every 30 minutes.

Review messages without a reliable event time repeat daily in Automatic mode. Repeats stop immediately upon approval, dismissal, or event completion. Web and native delivery receipts are tracked per recipient per round to avoid duplicate alerts.

## Advance alerts, event-time alarms and Gmail linking

Cue separates configurable advance alerts from event-time alarms:
- An advance alert (e.g. 15 minutes before an event) presents an early notification or ringing card with **Got it** and **Cancel alarm**.
- The event-time alarm rings at the exact scheduled time with **Snooze**, **Dismiss**, and automatic retry handling.
- Tier cadence reminders operate as distinct, ordinary notifications with the notification sound.

Android Gmail linking uses the system browser and signed, expiring one-use server link attempts, returning safely to Cue without exposing Google refresh tokens to the client application. Scans inspect incoming messages and skip previously recorded provider IDs, dispatching detection notices promptly.

## Sound customization and WhatsApp queueing

Settings provides fine-grained sound customization:
- **Notification audio duration**: slider from Silent (0) through 10 seconds.
- **Alarm ringing duration**: slider from 5 to 120 seconds (default 60 seconds).
- **Snooze duration**: 1 to 1440 minutes with a curved slider and adjacent minute stepper buttons.
- **Advance alert lead time**: Off (0) through 30 minutes.
- **Your Sounds**: users can upload up to five audio clips (up to 15 MB each), which the browser normalizes to mono PCM16 16 kHz WAV before uploading. Uploads are stored in the database as `CustomSound` records scoped to the user account.

The WhatsApp integration processes messages through the Baileys socket worker with an encrypted persistent retry queue in PostgreSQL (migration `0034_whatsapp_queue_persistence`), ensuring message bursts survive instance restarts while producing zero database writes on idle queues. In addition, Cue automatically adapts to native WhatsApp protocol message edits (type 14 protocolMessage unwrapping), re-extracting dates and venues and rescheduling alarms while enforcing rigid contextual matching to protect manually edited events.

## Native releases and downloads

Cue provides native client applications alongside its responsive web interface:
- **Android App**: signed APK (`Cue-Android-v24.apk`, build code 24, 17.3 MB) supporting native AlarmManager local scheduling, full-screen ringing, and offline action replay.
- **Windows Companion**: standalone installer (`CueSetup-v0.2.10.exe`, version 0.2.10, 36.1 MB) bundling WebView2 and a background tray scheduler with 15s conditional polling and 2s active ringing sync.
- **Web & PWA**: responsive web application with offline service worker caching and install prompt.

Releases are hosted on the public GitLab repository `cue-downloads`:
- Android APK: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/Cue-Android-v24.apk?inline=false`
- Windows Installer: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/CueSetup-v0.2.10.exe?inline=false`

The pinned release files are in GitLab commit `6dfda8890839599a93daaf0dde286eaf9bae3a30`. Workflow builds, Android signing continuity and local artifact hashes were checked. Render now advertises Android code 24 and Windows 0.2.10, and `/download` returns HTTP 200. Direct GitLab binary checks from this environment are rate-limited (HTTP 429), so anonymous file retrieval remains to be rechecked. Device installation and alarm acceptance have not been tested.

The public `/download` page displays device-aware install options without requiring sign-in. Installed native apps check for updates via `/api/downloads/` comparing installed version codes against verified release metadata.

## Project attribution and version display

Cue is developed by **Jibril Olajuwon Olajire**, Department of Computer Science, Lagos State University.

Attribution and version indicators are displayed across the application:
- Web & PWA: displays the frontend package version and institutional credit.
- Android: displays installed version and build code in Settings About Cue.
- Windows Companion: displays companion version and hosted web build.
- Landing page: comprehensive showcase of capabilities, creator credit, and direct routing for installed app users.


## Database efficiency

The 15 October source update reduces native sync and notification reads, closes short-lived hosted worker connections, and uses a transaction-level cron lock compatible with Neon pooling. Polling intervals and alarm timing are unchanged. Migration `0037_gmail_scan_receipts` records successful Gmail scans, including rejected mail, without storing email bodies. Trigger/ignore rule changes allow rejected items to be reconsidered within the latest-100-message window. Scan now uses the same deduplication; clearing history retains receipts, while Reset all data clears them. Deploy with the normal migration step. See README_HANDOVER.md for rollout, rollback and pending production checks. These changes do not guarantee staying within Neon's free compute or transfer allowances.

## Gmail read permission required (20 October 2026)

Gmail linking now checks the granted scope in Google's server-side token response before reading the profile or saving credentials. Missing or declined gmail.readonly permission prevents linking and leaves any existing account unchanged. Cue explains that read permission is required and asks the user to retry Continue with Gmail and allow access. The web integration screen and native browser callback both explain this requirement. Google still controls consent; users can decline, but cannot complete a new Gmail link without read permission. Existing connections are not retroactively revalidated by this change.

Validation: 18 targeted backend tests passed, including accepted consent, missing/partial scopes, callback scope spoofing, unchanged existing accounts and native one-use attempts. Live Google consent and physical-device verification remain pending. No schema migration is required.

## Direct IMAP App Password integration and unverified OAuth notice

The Integrations page now provides five provider tabs: Gmail (Google OAuth), Gmail (App Password), Outlook / 365, Yahoo Mail, and Custom IMAP. Google OAuth remains the primary Gmail flow but operates under an unverified test application status in Google Cloud Console. During demonstration or evaluation, Google displays a "Google hasn't verified this app" warning; evaluators should proceed via Advanced -> Go to Cue (unsafe). Google Cloud restricts unverified OAuth applications to pre-registered test users; an evaluator's email must be added to the authorized Test Users list in the Google Cloud Console OAuth consent screen before Google permits authorization.

For evaluators or testers not pre-registered on Google Cloud, the Gmail (App Password), Outlook / 365, Yahoo Mail, and Custom IMAP tabs connect inboxes directly via IMAP using provider-generated App Passwords, without requiring Google Cloud administrative approval, where the email provider and account permit IMAP App Password access. Each provider tab includes setup guidance, and the password field has a visibility toggle. The OAuth panel includes a fallback link to the App Password tab, and vice versa. The IMAP backend (`/api/email/auth/`) tests the connection before saving.

No backend or schema change is required. The existing `email_auth_view` and `EmailAccount` model already support IMAP authentication for any provider. Deploy the updated frontend build to apply the changes.

## Public privacy and terms pages (20 October 2026)

The public /privacy and /terms routes describe Cue's connected-source processing, server-side Gmail access, notification payloads, deletion controls, service limits and contact address cue.mails.cue@gmail.com (confirmed by the owner). Homepage and registration links expose both pages without sign-in. The homepage no longer claims that only matching messages are processed or that all processing is local. The policy distinguishes removing a source, clearing history, resetting event data and requesting account deletion; it also discloses retained legacy Neon data. The owner reported a fresh Aiven deployment working on 19 October; migration of old Neon records remains pending. This is not an independently verified production deployment claim.

After deploying, check /privacy and /terms while signed out, then use their full HTTPS URLs in Google Auth Platform Branding. The pages are prepared for owner review; publishing them does not establish Google verification, legal compliance or completion of the required restricted-scope assessment. Review disclosures whenever providers or retention practices change.

## Google homepage ownership verification (21 October 2026)

The owner-supplied Google Search Console verification meta tag is in frontend/index.html, so it appears in the initial homepage HTML without JavaScript or sign-in. The tag is public proof of site control, not an OAuth credential. Preserve it across builds while this Google account should retain verified ownership. For another deployment or owner, review the verification token deliberately.

After deployment, inspect the public homepage source for google-site-verification, then select Verify for the https://cue-nb8t.onrender.com/ URL-prefix property in Search Console. Google requested a 24-hour wait after ownership verification before retrying branding verification. Site ownership does not itself approve branding or Gmail restricted-scope access. Google confirmation remains pending until the owner completes verification.


## Daily cloud database backups

The private GitHub repository runs `.github/workflows/database-backup.yml` on GitHub-hosted Linux, daily at approximately 09:17 Africa/Lagos (08:17 UTC), and on manual Run workflow. The laptop and Codex are not needed. GitHub schedules can be delayed or dropped during heavy load, and Actions availability, quotas, account status and database connectivity still apply. Check the workflow run history for freshness and enable failed-workflow notifications in GitHub. No new paid subscription or billing limit was configured.

The job reads the Aiven URI from Actions secret `CUE_BACKUP_DATABASE_URL`, makes a consistent PostgreSQL custom-format dump, checks its archive listing and full SQL extraction, packages the dump with its SHA-256 manifest and run status, then encrypts the package with age. Only the `.tar.gz.age` package and its ciphertext checksum are uploaded as private Actions artifacts, retained for 30 days. Dumps, secrets and runtime state are never committed to Git. The workflow requires a private repository, has read-only repository permissions, pins GitHub actions to commit hashes, and does not cancel an in-progress backup. It backs up the configured live Aiven database only, not the laptop SQLite database or old Neon records. GitHub artifact storage and job minutes count against the account's Actions allowance; monitor usage as the database grows.

The cloud job receives only the public recipient in repository variable `CUE_BACKUP_AGE_RECIPIENT`; the private decryption key is on the owner's computer in `.cue-secrets/cloud-backup-age-key.txt`. Keep a second secure copy of this key in a password manager or offline recovery store. Without that key, cloud backups cannot be decrypted. Also preserve the production `CUE_CREDENTIAL_KEY` and `CUE_SECRET_KEY` separately; a database backup does not recover these application encryption/signing keys. The workflow does not upload them. A credential rotation requires updating the Actions database secret. The same encryption recipient must be retained while its older backups are needed.

To recover, open the Daily encrypted database backup workflow in GitHub Actions, select a successful run, download its backup artifact and unzip it. Verify the `.age` file against the accompanying SHA-256 checksum. Decrypt using `age -d -i <private-key-file> -o recovered.tar.gz <backup.tar.gz.age>`, extract the archive into a private directory, and verify the dump against its JSON manifest. Compatible age Windows tools are stored locally in `.cue-secrets/backup-tools/`; they are reproducible downloads, but the private key is unique recovery state. Restore into an isolated empty PostgreSQL database, using compatible roles/extensions or `pg_restore --no-owner --no-acl` where appropriate, and check schema, counts, constraints, account isolation and decryption before changing production. Never test a restore over the live database. Archive and encryption checks alone do not prove an application restore succeeds.

The first cloud run succeeded on 24 October 2026 (GitHub run 40081379635). Its downloaded artifact passed ciphertext checksum, age decryption, dump checksum and full SQL extraction checks. The earlier local Codex schedule was then paused; daily execution now belongs to GitHub Actions. A naturally scheduled run and a full isolated application restore remain untested. Existing local snapshots are retained. Optional local backups remain available with `venv/Scripts/python.exe tools/backup_database.py --kind all`; the ignored `.cue-secrets/aiven-database-url.txt` takes precedence over environment URLs for that utility. Local copies in `.cue-backups/database/` are not additionally encrypted and are not automatically pruned. Cloud artifacts expire after 30 days; download and safely retain any snapshot needed longer, especially before the Aiven trial ends. Backups preserve data but do not extend the Aiven trial or keep the application online if its database stops.


## Account security emails

Cue sends an account-created welcome message after registration, a sign-in notice after each successful explicit password login, a password-changed notice after a successful Settings change, and a password-reset confirmation after successfully using a reset token. Registration's automatic sign-in produces only the welcome message. Reopening an existing session, session polling, failed login/registration, rejected password changes and reused reset tokens do not produce these notices. These are account notices, not email address verification or meeting reminders; they do not add an email-code sign-in step.

The server uses the existing email backend and DEFAULT_FROM_EMAIL, with plain-text and escaped HTML versions sent only to the account's stored email address. The notice records the event time in UTC and explains what to do if the action was unexpected. It includes no password, reset token, request-supplied link, IP address or claimed device/location. Existing password-reset link emails remain unchanged. The deployed server reports outbound email configured, but this does not prove inbox delivery.

CUE_ACCOUNT_EMAILS_ENABLED defaults to 1; set it to 0 to disable these four new account notices without disabling existing password-reset link delivery. Existing CUE_BREVO_API_KEY, CUE_RESEND_API_KEY, CUE_SENDGRID_API_KEY or SMTP settings and sender verification still control transport. CUE_EMAIL_TIMEOUT bounds transport waits (default 10 seconds). Sending happens synchronously after transaction commit and may add email-provider latency to the request. Notices are best-effort: delivery errors are logged and do not undo successful account actions. No durable retry queue or guaranteed delivery is claimed. A process interruption or provider failure can lose a notice. Accounts with no stored email are skipped.

No API response, schema, mobile UI or desktop UI change is required. Deploy the server; installed apps using its existing endpoints receive the behavior automatically. Validate registration, a fresh login, a Settings password change and a reset completion using an owner-controlled test inbox; confirm one expected email for each, check spam folders and provider logs, and verify the current session survives a Settings password change. Local verification on 24 October 2026 passed 38 targeted tests using isolated SQLite and in-memory/mocked email transport. System checks and migration drift checks passed. Live inbox delivery and device acceptance remain pending; no real user passwords were changed for testing.


## Supervisor submission and independent setup

The source code, this README and the relevant reports can form the core submission. CSC398 is the SIWES placement report; CSC394 is the database report; include CSC392 and CSC396 only where the course requirements call for them. A second repository is optional. Keep the operational repository private; provide a curated ZIP/flash-drive copy without Git history, or a separate sanitized repository if requested. Do not share production administration or credentials. The document package is not a substitute for source code, permitted placement evidence or required signatures.

Use the Windows local installation commands above on a copy of the source. Install Python 3.13 and Node.js 22 first; internet access is needed to install dependencies. Before migrating or starting the copied project, use a fresh PowerShell window and clear any inherited production settings:

```powershell
Remove-Item Env:CUE_DATABASE_URL, Env:DATABASE_URL, Env:CUE_DATA_DIR, Env:CUE_SECRET_KEY, Env:CUE_CREDENTIAL_KEY -ErrorAction SilentlyContinue
$env:CUE_DEBUG = '1'
$env:CUE_EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
$env:CUE_ACCOUNT_EMAILS_ENABLED = '0'
```

These are local demonstration settings only, not production settings. They create a fresh local database and use the development key. Do not copy the owner's cue.db or .cue-secrets folder. Cue does not load .env files automatically. The account-notice emails are disabled for this demo, and real email delivery is not part of the credential-free demonstration.

Open http://localhost:5173, register a fictional test account and choose manual setup. Review the detection rules, then paste: “Meeting tomorrow at 3pm in Room 5 to discuss the project review.” Show the extracted Inbox event, approve it and inspect the schedule. Use a separate near-future event if demonstrating a real due alarm. Do not claim a notification was displayed merely because an API request succeeded. Gmail, WhatsApp, SMTP/API email and push integrations are optional and need separately configured accounts or permissions. Tests and a local web demo do not require the owner's Render or Aiven account.

A basic independent backend check passed on 24 October 2026 from an isolated source export using existing dependencies: fresh SQLite migrations, system checks, synthetic registration and one extracted meeting. A complete fresh-machine install and browser/native acceptance were not independently repeated in that check. Existing Windows and Android installers still target the owner's hosted API; use the local web demo for independent assessment, or rebuild/reconfigure the native clients for a different server.

Suggested submission contents: START_HERE/README, source with migrations and dependency manifests, the required report PDFs/editable files, permitted redacted evidence and a dated test register. Add slides or installers only if required. Include a source commit/version record. Exclude .git, .cue-secrets, .cue-backups, cue.db, email_accounts.json, WhatsApp sessions, owner-only guides, old history and installed dependencies. A git archive alone still contains tracked private documents and operational workflows; curate it before sharing. Keep production CI schedules and credentials out of an assessment repository.

On 24 October the owner confirmed the results as verified. Supporting screenshot/test records are being collected. The explicit source tests, cloud-archive checks and deployment observations are recorded separately in the evidence change notes. Missing figures and signatures must be supplied genuinely; October Cue development must not be presented as March-August SIWES placement work.


### Evidence received on 26 October 2026

The owner supplied six interface captures. The current private CSC392 report now includes the Android alarm and advance alert plus Windows scan, Inbox and schedule states. These establish visible UI states only; app versions, capture dates and sound/offline/control-action results are not established by the images. The Windows alarm popup and remaining checklist items still need supporting uploads. No application behavior changed. Original images and the completed upload register stay local under private-docs/current/evidence; they are excluded from Git backup.


## Windows tray tests and actions recorded on 26 October 2026

The Windows tray menu implements Open Cue, Open in browser, Sync now, Test notification window, Test alarm window, Test advance alert, Test reminder notice, Start when I sign in to Windows and Quit. Double-clicking the tray icon reopens Cue. Closing the main window hides it to the tray; Quit stops the companion. Sync now requests a fresh synchronization; the startup toggle controls the per-user Windows sign-in setting.

Tray tests are local demonstrations. Test alarm window creates the Project review with the team sample from Ada in Project Team at the current time. Test advance alert uses the same sample with an event 15 minutes later. They use the last synchronized playback settings; Settings previews can pass the selected settings. Their action callback does not queue a server mutation. Test reminder notice also disables saved server actions. Consequently, dismissing or snoozing a test form is not proof of persistence, server reconciliation or cross-device synchronization.

The event-time alarm exposes Details, minus/plus snooze adjustment, the Zzz snooze button and Dismiss. The advance alert exposes Details, Got it and Cancel alarm. For real scheduled alarms these controls use the normal queued action path; tests use sample callbacks. The earlier owner-observed tray test windows and sample sound remain historical observations, not a newly measured playback result.

The two new Project review screenshots match the built-in sample and are recorded as local test/preview interface evidence: one advance alert and one event-time alarm. The screenshots do not show which menu or Settings command launched them, installed version, actual sound duration or completed button actions. Figure 4.7 now shows the supplied Windows test alarm. It demonstrates the visible native layout, not a naturally due production alarm.

Two older images are retained locally: the file named 10 October shows a Windows advance alert with Got it and Cancel alarm; the file named 8 October shows a Microsoft Edge browser notification with Snooze 5m and Dismiss. Both contain phone numbers and are omitted from the report images. The Edge toast is browser push, not a native tray alarm, and its historical controls do not establish current advance-alert behavior. Original filenames and displayed dates are retained without re-dating either image.

Acceptance record: identify the build, launch each tray test, check Details and the appropriate controls, record audible behavior, verify Open Cue/close-to-tray/Sync now/startup/Quit separately, and then use a real scheduled event for persistent snooze/dismiss, reconnection and cross-device checks. Current images cover visible test forms only; a tray-menu capture and action/outcome log remain useful supporting evidence.


## Clean assessment package prepared 27 October 2026

A separate local folder, Cue_Submission_2026-10-27 on the Desktop, contains curated source, the four current reports and additional detection-rules/table-list screenshots. Its START_HERE.md gives independent SQLite setup through assessment.py, which clears inherited production configuration. The export omits Git history, production CI workflows, private owner guides, credentials, databases, sessions and installed dependencies. Native sources remain available for review but require an assessor-owned backend and rebuild for independent use; production download links are not the independent demonstration.

The reports are unchanged from their last reviewed versions. Genuine signatures will be supplied later by the responsible signatories. New screenshots are supplied separately with captions: they show a rules screen and hosted table list, not saved-rule persistence or a successful restore. Existing historical measurements and placement dates are unchanged. See the package VERIFICATION.md for checks performed on this export; screenshot evidence is not a new installed-device test. This private academic package retains report author/placement context and is not a public anonymized release. A separate repository is unnecessary for a flash-drive hand-in.


Export verification completed 27 October 2026: fresh dependency installation, SQLite migrations through 0037, Django checks and registration/manual-setup/scan/confirm smoke workflow passed; 24 account-email/onboarding tests and 36 frontend tests passed; frontend production build passed. npm audit recorded 2 high and 4 moderate advisories (6 total), preserved in the package for maintenance review. No new device acceptance or cloud-restore claim is made. Reports are unchanged, signature lines blank. The clean package has a file-hash inventory and verified ZIP.

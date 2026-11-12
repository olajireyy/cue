# Cue engineering and handover guide

This guide explains the code and operations needed to maintain Cue. The initial source snapshot was `0c6d9b7` on 6 October 2026; dated update sections below describe later changes. It describes the implementation; live deployment status and physical-device delivery require separate acceptance evidence. Owner: **Jibril Olajuwon Olajire**.

## Reading order

Start with [README.md](README.md), then read `dashboard/models.py`, `dashboard/services.py`, `cue/extractor/meeting_parser.py`, `dashboard/urls.py`, and `frontend/src/services/api.ts`. For a bug, use the troubleshooting section and follow the relevant data path before editing shared code.

For a project defense or later owner review, read `private-docs/current/documentation/Cue_Project_Defense_Guide.docx`. It combines the academic explanation, likely questions, a demo route and screenshot replacement slots. The four current Word reports and three Word guides are backed up in this private GitHub repository. Editable guide sources, dated history and completed evidence remain local.

## Architecture and execution

```mermaid
flowchart TD
    UI[React web or Capacitor client] --> API[Django views and account ownership checks]
    Paste[Manual scan] --> API
    Mail[Gmail OAuth or IMAP scanner] --> Ingest[Shared ingestion service]
    WA[Per-user Baileys Node worker] --> Loopback[Authenticated loopback API]
    Loopback --> Ingest
    API --> Ingest
    Ingest --> Rules[Deterministic extractor and matching]
    Rules --> DB[(Django ORM database)]
    API --> DB
    Tick[Local worker or hosted cron tick] --> DB
    Tick --> Push[Web Push FCM and APNs]
    UI --> Local[Device local notifications]
```

The frontend sends credentialed JSON requests. Django session authentication identifies the user. Most product operations live in `dashboard/views.py`; route names are in `dashboard/urls.py`. `cue_web/urls.py` additionally defines health, cron, and socket-worker routes. `DashboardAccessMiddleware` protects application access. This is Django view code, not a Django REST Framework API.

Local execution uses `run_app.py` to supervise the development backend, Vite, and `cue_worker`. The launcher checks for `frontend/node_modules/.bin/vite` before starting services and tells the operator to run `npm --prefix frontend ci --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=180000` when dependencies are absent; source exports do not include `node_modules`. Hosted execution uses one Gunicorn worker with two threads. `start_render.sh` does **not** start the general email/push worker: an external cron service must call the protected tick endpoint. It does start socket-session restoration in the background. Preserve this distinction when diagnosing a site that loads but never sends reminders.

The cron runner uses an in-process lock and daemon thread, plus a PostgreSQL transaction-level advisory lock around the tick to prevent overlap across processes sharing that database. Local SQLite remains process-local. The HTTP response only accepts a tick; inspect logs for a skipped or completed run. A process restart can still interrupt the thread, and email scan throttling remains process-local. Before relying on multiple replicas, add durable job ownership and coordinate each WhatsApp connection.

The Windows app source is in `windows_companion/`. A WebView2 window hosts the same deployed Cue interface used by browsers; the tray scheduler runs in the same process and adopts that window's session cookie after validating the account through `/api/auth/me/`. It uses the existing `/api/native/alarm-state/` and revision-scoped `/api/native/alarm-action/` contracts. The session, bounded schedule, custom clips and unsent actions are encrypted with Windows DPAPI for the current account. A tray setting or optional installer component writes `Cue.exe` to the per-user Windows Run key. The manual `.github/workflows/build-windows-companion.yml` workflow targets a self-contained `win-x64` EXE and wraps it in one NSIS installer with Microsoft's WebView2 bootstrapper. The installer now has a shorter branded flow and the desktop window uses simpler controls and plain-language failure messages. On 8 October the current self-contained app and revised installer compiled locally, and an isolated silent install produced both Cue.exe and Uninstall.exe. With owner approval the per-user app was updated, its installed EXE hash matched the fresh build, and Cue reopened. The earlier installer passed silent uninstall; the revised welcome/finish screens and real-device visible behavior remain unverified. Audio, sleep/reboot, offline actions, account switching and session expiration still need acceptance. The app currently offers generic new-item tray notices, not Android-style notification approval actions; Google linking in the embedded window is unverified.

Windows synchronizes on startup and network return, checks for changed state every 15 seconds during active use or 60 seconds after five minutes idle, and performs a full synchronization at least every ten minutes. Active alarms use a two-second check. The window checks its local cookies every five seconds without a network request; a changed session is verified once against the server before its alarms are accepted. The app hides to the tray when its window closes; Quit or account sign-out clears/stops the applicable local schedule. Device alarms already cached can ring offline, but server changes and new detections cannot reach the PC until a successful sync. The bounded server snapshot currently returns at most 60 alarms, so a long offline interval cannot schedule beyond that cache. The existing browser push path remains independent and is not an offline alarm service.

The owner's current Windows installation has the per-user Run key enabled, so Cue launches at sign-in and opens its window. The tray startup option remains optional for other installations. AlarmForm places itself on the active monitor, requests topmost/foreground attention and flashes its taskbar entry. New actionable items, ordinary reminders and manual sync feedback show one app-owned notice window; the duplicate Windows balloon has been removed. The tray menu has local test commands for notices, an advance alert and the actual alarm; samples send no server action. The app-owned notice needs Cue running in the interactive desktop session; it is not a Notification Center or lock-screen toast. Pending alarm actions are retried before a snapshot when their retry time arrives, but a failed action no longer blocks the read-only snapshot. The client overlays still-pending local dismiss/snooze actions on that snapshot to avoid reviving a locally handled alarm. Failed actions remain queued with retry backoff from one to 30 minutes; conditional checks continue at the current 15/60-second cadence. Test these behaviors on a real PC before claiming visible delivery.

The Windows action client supplies the origin and referrer headers required by Django's HTTPS CSRF checks. On the owner's installed test build, the two local tray test windows appeared above another app, the sample alarm sound played, and three previously queued actions cleared after this request fix. The owner subsequently observed a real due alarm window above another app and sent a screenshot of an app-owned new-item notice after a reported five-minute wait. The notice’s clipped text was corrected in source. The alarm form now uses a clock, event card, expandable details and accessible icon controls; this visual revision has built but needs installed-device review. That five-minute observation predates the later conditional-polling implementation; it is historical evidence, not the current polling interval. Message wrapping, revised alarm layout, reboot startup, snooze/dismiss persistence and offline reconciliation still need acceptance.

The Windows new-item snapshot carries up to 12 bounded notice previews. A Review notice uses the sender/group, saved explanation, missing detail and a short message excerpt; one new item shows that context, while several share a window with up to two short contextual summaries and a remaining count. Open Cue navigates to Review. A newly actionable item outside the preview cap still receives a generic count. The same Review title/body formatter feeds browser/iPhone PWA and Android pushes; installed-device delivery and lock-screen presentation still require acceptance.

The Windows companion distinguishes due reminder kinds. A cadence reminder displays a compact app-owned notice with a countdown, optional short notification sound, expandable message context, Cancel alarm and Got it; dismissing it acknowledges only that reminder. An advance alert uses the full-screen alarm form with Got it and Cancel alarm but no snooze. The actual event-time alarm retains Snooze and Dismiss. Both full-screen types can expand Details into a scrollable excerpt of the source message; date/time and location remain visible separately. The account-scoped, locally encrypted schedule carries at most 420 characters of normalized message text per occurrence and remains capped at 60 alarms. Cancel alarm queues the revision-checked server action and hides other cached alerts for that meeting while pending; an offline action can only reach other devices after reconnection. These changes compiled but still need installed-device action and sound tests. Native Windows Notification Center toasts are not yet implemented; an app-owned notice does not require Cue's main window to open.

The web service worker treats only an explicit `notification_type: alarm` as an actual alarm; an ID without a kind no longer creates a Snooze action. A cadence reminder uses Cancel alarm and Details. When Cue is open, its fallback notice uses the active service worker for the same actions where the browser supports them; a basic browser Notification opens details when clicked. Browser and OS limits still determine which action buttons are displayed and what sound plays.

The web-only install banner is device-aware and reads the small public `/api/downloads/` response. Its defaults point to Android code 24 (`Cue-Android-v24.apk`) and Windows 0.2.10 (`CueSetup-v0.2.10.exe`) in the owner's public GitLab `cue-downloads` project. GitLab accepted the pinned assets, but direct anonymous download checks from the build environment received HTTP 429 rate limits; verify public delivery again after the limit clears. `CUE_ANDROID_DOWNLOAD_URL` and `CUE_WINDOWS_DOWNLOAD_URL` can override or disable each default; the endpoint accepts only HTTPS links and caches for five minutes. Confirm detailed update behavior on devices before claiming it. Do not point it at private GitHub Actions artifacts, which require sign-in, or stream large build files through Render. Frontend API failures are mapped to plain-language status messages, and UI catches filter technical exception text. Keep detailed causes in server/client diagnostics rather than toast messages.

A public `/download` page uses the same device choices without requiring authentication; the ordinary browser login and install banner link to it. The install banner is hidden in the Android app, Windows companion and standalone PWA. The deployed `/api/downloads/` returns Android build code (24) and Windows version (0.2.10) with the pinned GitLab URLs; `/download` returns HTTP 200. Direct anonymous GitLab binary checks from the build environment are rate-limited (HTTP 429); recheck file retrieval when the limit clears. Android reads its installed code through Capacitor App; Windows includes its assembly version in the `CueDesktop/` user-agent suffix. An older Windows `CueDesktop/1` identifies 0.1.0. Only a higher advertised version produces a dismissible native update notice. The client checks on mount and when returning to the app, at most once every six hours. URL overrides require a matching `CUE_ANDROID_VERSION_CODE` or `CUE_WINDOWS_VERSION`, otherwise the notice is suppressed. Update the link and version together only after checking the new binary and hosting it publicly. Minimum supported versions default to off. The deployed download page was checked anonymously; installed-device notice and upgrade acceptance remain pending.

Settings now explains that native Android can use separate selected sounds, whereas browser and iPhone background push follow OS audio behavior. WebView2 has no Web Push implementation, so the Cue desktop window shows its own tray-alert capability instead of the unusable Enable push control. Its tray notices are based on periodic server synchronization and are not equivalent to browser push actions. iPhone native alarm work is deferred, and the earlier manual simulator compilation workflow was removed. This is a wording correction, not evidence of platform delivery tests.

Settings now uses short labels and status text across account, reminder, sound, device and push controls. The Device Alerts section keeps a compact install/download action visible while collapsed; expanding it reveals the full push and permission controls. The `/help` page holds the longer explanations and is linked from Settings and desktop/mobile navigation. The desktop card says that it checks for new items every five minutes and links to browser push for faster notices. The Windows companion now persists whether it has completed its first notification snapshot; after an empty baseline, the first newly actionable item can produce a tray notice on the next sync. Successful alarm-affecting edits made inside the desktop window send a same-origin message to request a local schedule refresh. Existing periodic sync for server changes and new detections remains five minutes, so this does not provide real-time desktop delivery. True immediate native Windows push would require a separate Windows Push Notification Services integration and Azure/Entra registration; the owner declined that account setup, and it is not implemented in this installer.

## Message to reminder lifecycle

1. The adapter supplies an authenticated saved user, source, body, sender, optional subject, receipt time, and provider message identifier.
2. `ingest_message` validates types and time, sanitizes WhatsApp capture, loads that user's preferences, and derives a SHA-256 ingestion key from user/source/external ID.
3. A repeated external ID returns the existing result. Legacy preview captures can be upgraded to full text. Browser captures without stable identifiers receive a limited content-based replay check.
4. `extract_meetings` uses the message receipt time as the reference for relative dates. `should_scan` and `explain_review` keep plausible but incomplete event messages reviewable. Unrelated messages can be discarded before persistence; Cue is not a complete archive of every incoming message.
5. Inside a transaction, the service compares each candidate with up to 200 recent pending/confirmed meetings belonging to that user. Existing candidate rows are locked where the database supports it.
6. A strong duplicate adds `MeetingEvidence` to an existing meeting. An explicit update can change its time and replace untriggered reminders. Possible duplicates and start-time conflicts remain reviewable.
7. A unique event is pending unless Auto-confirm is enabled, it is future-dated, and no match review is required. Possible duplicates, same-time conflicts and past events remain pending while Auto-confirm is on; the Inbox and Settings explain why. The service stores source evidence and a durable discovery notification. The stored/API field remains `auto_alarm`.
8. Approval sets the meeting to confirmed and schedules a future reminder. Dismissal and editing alter workflow state and review outcome. Snooze creates the next opportunity to alert; acknowledgement and channel send timestamps serve different purposes.

### Matching rules as implemented

| Result | Current rule in `_matching_decision` |
| --- | --- |
| Explicit update | Update wording, recent target, shared link or sufficient title/sender identity, time change over one minute |
| Strong duplicate | Start times within five minutes and shared link or informative title similarity at least 0.82 |
| Possible duplicate | Start times within fifteen minutes and similarity at least 0.45 or identical generic title |
| Conflict | Start times within one minute after stronger identity rules fail |
| Unique | No earlier rule matches |

These are engineering heuristics, not calibrated probabilities. Cue does not infer event duration to establish overlap. Row locks and unique ingestion keys reduce race conditions; they do not prove cross-source event matching is globally race-free when concurrent transactions find no existing candidate.

### Reminder behavior

`dashboard/services.py::schedule_reminder` persists the selected tier cadence, an optional advance alert and an event-time alarm. Elapsed cadence points are skipped. It refuses pending, dismissed or expired meetings; the default advance alert is 15 minutes before the event.

`compute_reminder_schedule` in `models.py` defines gentle, standard, intensive and custom cadence times and is called by `dashboard/services.py::schedule_reminder`. The service adds the optional advance alert and event-time alarm, deduplicates times and skips elapsed cadence points. Tests verify schedule logic; actual device delivery is a separate acceptance check.

### Rules and Settings ownership

`RulesPage.tsx` edits only trigger and ignore keywords. `SettingsPage.tsx` owns reminder patterns, custom intervals, Auto-confirm, sound, snooze, and the other reminder preferences. Saves are partial updates: changing one page must preserve the fields owned by the other. Detection-rule edits mark the onboarding rules review complete; unrelated settings edits do not.

### Review metric

`_calculate_regex_accuracy` reports `accepted / (accepted + corrected + rejected) * 100`. Pending and unreviewed detections are excluded; an empty denominator displays no measured score. This is exact acceptance among reviewed detections, not recall, not overall extraction accuracy on all messages, and not a machine-learning confidence score.

## Data model

| Model | Responsibility and key relationships |
| --- | --- |
| Django User | Ownership and session identity |
| UserPreference | One per user; onboarding, rules, lead time, sounds, and alarm options |
| PreferenceKeyword | Ordered trigger/ignore child rows; unique preference/kind/keyword |
| EmailAccount | User-owned IMAP or Google authorization, encrypted secrets, scan cursor |
| Message | User-owned source evidence, capture quality, receipt time, review explanation, unique ingestion key when available |
| Meeting | User-owned event, source-message reference, review outcome, match state, optional related meeting |
| MeetingEvidence | Message-to-meeting bridge; unique meeting/message pair |
| Alarm | Meeting reminder, trigger/acknowledgement state, independent delivery timestamps; unique meeting/remind_at |
| MeetingNotification | One discovery notification per meeting; detected or alarm_set |
| PushSubscription | User browser endpoint, keys, activity and failure state |
| NativePushDevice | User Android/iOS token and JSON scheduled/delivered alarm maps |
| WhatsAppSocketSession | One encrypted socket-state baseline per user |
| WhatsAppSocketRecord | Encrypted credential/key changes over the baseline; unique session/key_hash pair |
| WhatsAppSessionBackup | Encrypted browser-profile archive retained for compatibility with existing databases; the current worker does not read it |

The application defines 15 models plus Django's User. There are 35 numbered dashboard migrations, from `0001` through `0035_encrypt_messages_and_meetings`. Do not delete historical migrations because the latest model file looks complete. They describe upgrades for existing installations.

Deletion of a user cascades through owned data. Deletion of a source message sets a meeting's source reference to null; evidence linking that message is deleted. Deletion of a meeting cascades to its alarms, evidence, and discovery notification. Verify these consequences before implementing retention or bulk deletion.

The design is substantially relational, with deliberate denormalization: legacy keyword text is kept alongside child rows, original message text is copied onto meetings, `source_count` is stored, and device/review state uses JSON. Do not claim every stored representation is strictly normalized through BCNF. `UserPreference.save()` synchronizes keyword rows; direct bulk updates bypass that method.

Useful indexes include user/status/start time on meetings, user/processing/receipt time on messages, and meeting/trigger/time on alarms. PostgreSQL supports the row locks used during matching; SQLite does not provide equivalent `select_for_update` behavior. [Django database documentation](https://docs.djangoproject.com/en/5.2/ref/databases/).

## Code ownership map

| Change or symptom | Start here |
| --- | --- |
| Wrong extraction or review explanation | `cue/extractor/meeting_parser.py`, `date_parser.py`, `patterns.py`, `cleaner.py` |
| Duplicate, reschedule, source evidence | `dashboard/services.py`, `dashboard/test_pipeline.py` |
| Data fields, constraints, migration | `dashboard/models.py`, `dashboard/migrations/` |
| Login, password reset, API response, ownership | `dashboard/views.py`, `dashboard/middleware.py`, `frontend/src/services/api.ts`, `frontend/src/pages/ForgotPasswordPage.tsx`, `frontend/src/pages/ResetPasswordPage.tsx` |
| Onboarding | `SetupPage.tsx`, `useAuth.tsx`, `api_onboarding`, migration 0022 |
| WhatsApp worker lifecycle | `dashboard/whatsapp_linking.py`, `dashboard/whatsapp_socket_api.py`, `whatsapp_bridge/worker.mjs` |
| Encrypted socket persistence | `dashboard/whatsapp_socket_store.py`, `dashboard/whatsapp_socket_api.py`, `dashboard/credential_crypto.py`, `whatsapp_bridge/persistence.mjs`, `whatsapp_bridge/session.mjs` |
| Rules/Settings preferences | `frontend/src/pages/RulesPage.tsx`, `frontend/src/pages/SettingsPage.tsx`, `dashboard/views.py`, `dashboard/test_onboarding.py` |
| Gmail | `dashboard/gmail_oauth.py`, `dashboard/email_scanner.py` |
| IMAP | `cue/watchers/email_client.py`, `dashboard/email_scanner.py` |
| Alarm UI and sound | `useAlarms.ts`, `AlarmModal.tsx`, `frontend/public/sounds/` |
| Browser push | `usePushNotifications.ts`, `frontend/public/sw.js`, `dashboard/push_notifications.py` |
| Native delivery | `frontend/src/services/nativeAlarms.ts`, `dashboard/native_push.py`, native Java/Swift sources |
| Hosted scheduling | `dashboard/cron.py`, `start_render.sh` |
| Local startup | `run_app.py`, `run_app.bat`, `dashboard/management/commands/cue_worker.py` |
| Mobile layout | `frontend/src/pages/`, components, `index.css` |

Frontend paths without a directory above are under `frontend/src/hooks/`, `components/`, or `pages/` according to their type. Keep frontend types in `frontend/src/types/index.ts` synchronized with API payload changes.

## Configuration reference

The application reads operating-system environment variables. It does not include a dotenv loader. Never place server secrets in `VITE_` variables, because those are compiled into client assets.

| Variable | Purpose |
| --- | --- |
| `CUE_DEBUG` | `0` in production; defaults to `1` locally |
| `CUE_SECRET_KEY` | Stable Django signing key; required when debug is off |
| `CUE_CREDENTIAL_KEY` | Stable secret used to derive the Fernet credential-encryption key; required in production |
| `CUE_DATABASE_URL` / `DATABASE_URL` | PostgreSQL URL; the first takes precedence |
| `CUE_DATABASE_SSLMODE` | PostgreSQL SSL policy; default `prefer`; set `require` for the configured managed deployment |
| `CUE_DATABASE_CONNECT_TIMEOUT` | Database connection timeout; default five seconds |
| `CUE_DATA_DIR` | Local SQLite directory when no database URL is set |
| `CUE_ALLOWED_HOSTS` | Comma-separated backend hostnames; include loopback for socket persistence |
| `CUE_CSRF_TRUSTED_ORIGINS` | HTTPS and native origins allowed for CSRF checks |
| `CUE_CORS_ALLOWED_ORIGINS` | Credentialed browser/native origin allowlist |
| `CUE_SERVE_FRONTEND` | `1` serves compiled assets in hosted deployment |
| `CUE_FRONTEND_URL` | Frontend origin used by application routing and email links; dynamically resolves from request origin/host when hosted |
| `CUE_NATIVE_SESSION_COOKIES` | `1` enables secure SameSite=None cookies for native clients; test permitted origins |
| `CUE_WHATSAPP_MAX_SESSIONS` | Server-wide worker cap including linking attempts; blueprint uses five as a test setting |
| `CUE_WHATSAPP_LOG_STDOUT` | Enables hosted worker diagnostics |
| `CUE_CRON_TOKEN` | Secret bearer token protecting hosted scheduler POST |
| `CUE_ANDROID_DOWNLOAD_URL` / `CUE_WINDOWS_DOWNLOAD_URL` | Optional public HTTPS file URLs for the web download banner; keep binary traffic off Render |
| `CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` / `CUE_WINDOWS_MIN_SUPPORTED_VERSION` | Optional native client-side required-update threshold; leave unset until a compatible newer build and its upgrade path are verified |
| `CUE_EMAIL_SCAN_INTERVAL_SECONDS` | Cron email interval; default 300, minimum 60 |
| `CUE_EMAIL_BACKEND` | Optional Django email backend; defaults to SMTP when `CUE_EMAIL_HOST_USER` is set, otherwise console backend |
| `CUE_EMAIL_HOST` | Outbound SMTP host; default `smtp.gmail.com` |
| `CUE_EMAIL_PORT` | SMTP port; default `587` |
| `CUE_EMAIL_USE_TLS` | `1` enables STARTTLS (default `1`) |
| `CUE_EMAIL_USE_SSL` | `1` enables SSL; default `0` |
| `CUE_EMAIL_HOST_USER` | SMTP username or service email address |
| `CUE_EMAIL_HOST_PASSWORD` | SMTP password or Google App Password |
| `CUE_BREVO_API_KEY` / `BREVO_API_KEY` | Brevo (Sendinblue) API key for sending outbound emails via HTTPS (port 443) to any recipient without requiring a custom domain |
| `CUE_BREVO_FROM_EMAIL` | Optional sender email address verified in Brevo (defaults to `CUE_EMAIL_HOST_USER` or `cue.mails.cue@gmail.com`) |
| `CUE_RESEND_API_KEY` / `RESEND_API_KEY` | Resend API key for sending outbound emails via HTTPS (port 443), avoiding cloud platform SMTP port blocks |
| `CUE_SENDGRID_API_KEY` / `SENDGRID_API_KEY` | Optional SendGrid API key for HTTPS email delivery |
| `CUE_RESEND_FROM_EMAIL` | Optional custom sender address for Resend; defaults to `Cue <onboarding@resend.dev>` for testing |
| `GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` | Google OAuth application credentials |


| `CUE_VAPID_PUBLIC_KEY` / `CUE_VAPID_PRIVATE_KEY` / `CUE_VAPID_SUBJECT` | Stable browser-push identity and contact |
| `CUE_FIREBASE_SERVICE_ACCOUNT_JSON` / `GOOGLE_APPLICATION_CREDENTIALS` | Android backend service-account configuration |
| `CUE_APNS_KEY_PATH`, `CUE_APNS_KEY_ID`, `CUE_APNS_TEAM_ID` | APNs signing material and identifiers |
| `CUE_APNS_BUNDLE_ID` / `CUE_APNS_SANDBOX` | iOS bundle, default `app.cue.reminders`, and development APNs choice |
| `VITE_CUE_API_ORIGIN` | Build-time HTTPS API origin for separately packaged clients |
| `GOOGLE_SERVICES_JSON_BASE64` | GitHub Actions secret used by the Android debug build workflow |

Keep `CUE_CREDENTIAL_KEY` unchanged across redeployments. Losing it makes encrypted integration data and stored user messages unreadable. Rotating it requires decrypting with the old key and re-encrypting with the new one; simply changing the variable is not a migration. VAPID changes require browser resubscription. Distinguish these keys from the Django session/signing secret.

### Field-level message encryption at rest

In addition to OAuth/IMAP credentials and WhatsApp session keys, Cue encrypts sensitive user communications at rest in the database (`Message.body`, `Message.subject`, and `Meeting.original_message`) via `EncryptedTextField`. Encryption uses a deterministic HMAC-SHA256 user-derived Fernet key formatted as `cue:msg:v1:{user_id}:{token}` rooted in `CUE_CREDENTIAL_KEY` (or `SECRET_KEY`). This enforces cryptographic multi-tenant isolation: User A cannot decrypt User B's ciphertext (`InvalidToken`/`ValueError`). In Python memory, `EncryptedFieldDescriptor` and `from_db_value` transparently provide decrypted text for business logic, meeting parsing, and API responses. The `/api/search/` endpoint evaluates search matches across decrypted bodies in memory for the requesting user rather than querying raw SQL `LIKE` on ciphertext. Legacy unencrypted rows continue to read seamlessly.


## Integrations

### Gmail and other email

Enable the Gmail API, configure a Google web OAuth client, and register the exact callback `https://YOUR-HOST/api/email/google/callback/`. Configure the OAuth audience and permitted test users as appropriate. Cue requests read-only Gmail access and stores encrypted access/refresh tokens. The Integrations page deliberately requires a Continue with Gmail action before leaving Cue.

Other mailbox providers use the IMAP form and provider-supported credentials. The scanner reads with account ownership and calls the shared ingestion service. IMAP UIDVALIDITY and UID track progress. The cursor advances only after processing the batch, and a compare-and-update prevents a stale scan from rewinding newer progress. A failure retains the cursor for retry. Do not reset it casually: doing so can replay old messages.

### WhatsApp

The Baileys worker is the only WhatsApp worker used locally and when hosted. It supports QR and phone-code linking. It preserves provider identifiers, sender/group metadata, text or captions, and receipt time. It ignores outgoing, broadcast, newsletter, and non-text-only payloads; it does not download media or synchronize full chat history. Its saved credentials and retry queue are encrypted in the database and restored when the worker restarts. Browser-profile sessions from older local installations cannot be reused by Baileys; those accounts must link once again. Existing encrypted browser-profile archive rows and files are left in place and are not read by the current worker.

Node holds active keys in memory and persists state through a per-user authenticated loopback endpoint. Linking writes a full baseline; subsequent PATCH requests contain only changed credentials and keys. Restoration overlays saved encrypted records on the baseline. See the bandwidth section for durability, measurement, and rollback requirements.

The worker listens for linked-device contact updates and retains supplied saved labels as encrypted `cue-contact-names` delta records. It now also retains phone-number to linked-ID relationships in `cue-contact-links`, using contact fields, history mappings and mapping updates to carry a saved label across both identifiers. New message payloads prefer that label over `pushName`. Without a saved label, they show the profile name without WhatsApp's leading `~` plus a phone number when a PN JID is available; otherwise they use the available profile name or identifier. This fallback changes the stored sender string for new messages and can appear in generated event titles. The label is not guaranteed: Baileys may receive only the sender's profile name, and this change does not retroactively rename stored messages. Verify with a contact saved on the linked account's main phone, inspect only redacted results, and avoid claiming phonebook sync from a passing unit test.

Planned, not implemented: a user-initiated `.vcf` contact import. Parse locally, show a preview and let the user choose entries before upload. Store account-scoped aliases keyed by normalized phone number, with an update/delete path; use a verified PN-to-linked-ID mapping where available and keep the existing fallback otherwise. Define privacy, size and duplicate-number handling before adding a schema or API. Do not bulk-rename existing messages or generated event titles without a separate migration and owner-approved identity check. The hosted WhatsApp worker has no direct access to a phone's address book.

`CUE_WHATSAPP_MAX_SESSIONS=5` is a server-wide limit, not five accounts per user and not evidence that the host can safely run five under load. `0` removes the software cap; it does not increase memory. Unfinished linking attempts also use slots. Accounts whose previous authentication exists only as a browser profile must pair once with Baileys; the profile and encrypted archive are left untouched.

Use `cue_restore_whatsapp` to restore saved sessions. Restart preserves authentication; disconnect attempts unlinking and clears connection material. If provider logout cannot be confirmed, remove the linked device on the phone.

A `session_unreadable` response (503) means saved state could not be decrypted or decoded. Check whether the new service uses the original `CUE_CREDENTIAL_KEY` before discarding anything. When recovery is impossible, **Forget saved connection** in Integrations clears the saved connection so the user can link again; it does not recover the old keys. Deleting the socket session also cascades to its delta records.

## Notifications and native builds

| Delivery path | What must be running or configured |
| --- | --- |
| In-app overlay/audio | Open Cue client, permitted audio interaction, due-alarm polling |
| Browser push | HTTPS or local secure context, active service worker, device permission, subscription, stable VAPID keys, scheduler |
| Windows alarm window | Local `cue_worker` and desktop helper on the Windows machine |
| Android device alarm | Rebuilt APK, saved native schedule, notification permission; precise timing and full-screen behavior need the applicable special permissions |
| Android remote fallback | Registered token, Firebase configuration, backend FCM credentials, scheduler |
| iOS local notification | Signed app, synchronized alarms, permission and bundled sounds |
| iOS remote fallback | APNs token, signing credentials, bundle/environment match, scheduler |

Known alarms are synchronized to native devices, up to 60 future items, so local delivery can operate without a server round trip at the due instant. An alarm discovered after the last sync needs remote delivery or another sync. Server markers distinguish delivery channels; provider acceptance does not certify device presentation.

### Android native alarm implementation

The local Android work following `f8a72e7` replaces Capacitor alarm notifications with `CueAlarmStore`, an AlarmManager receiver, `CueAlarmService` and `CueAlarmActivity`. It stores up to 60 active alarms in app-private preferences. Ringing screens (`CueAlarmActivity`, web `AlarmModal`, and Windows `AlarmForm`) provide inline snooze duration stepper controls (`[-]` and `[+]`) so the user can adjust snooze minutes directly while the alarm is ringing before hitting Snooze. An exact alarm clock request is used when permitted; otherwise delivery is inexact and may fall back to a notification if Android refuses background playback. A full-screen intent requests the native alarm surface; Android decides whether to display it full-screen or as a notification. This does not grant unrestricted drawing over other apps.

Snooze and dismiss change local state immediately and queue ordered actions. On reconnection while Cue is running, the client replays them through the CSRF-protected POST `/api/native/alarm-action/`, using the observed alarm timestamp and an absolute snooze timestamp. Repeated requests do not extend snooze; stale revisions and foreign/cancelled alarms are ignored. Failed requests remain queued. A successful schedule sync removes the old Capacitor copies, replaces changed schedules, and retains recent handled revisions to suppress delayed FCM duplicates. Account changes and logout clear local alarm state. Local alarm data is excluded from Android app backup.

Future saved alarms are restored after boot/package replacement; already-past alarms are marked handled rather than launching playback from boot. If a device reconnects after being offline, sleeping, or disconnected, any alarm whose scheduled time passed by more than 60 seconds is suppressed (marked handled/missed without sounding audio). Similarly, backend due-alarm and native state sync endpoints drop stale alarms older than 2 minutes. Changes made elsewhere reconcile rapidly: while an alarm is actively ringing on any client (Android `CueAlarmService`, Windows companion, or web modal), background polling accelerates to every 2 seconds (reduced from 15s on Android and 10s on web), so dismissing an alarm on one device silences and closes ringing on other devices within 2 seconds. A switched-off or force-stopped app/device cannot be promised delivery. Unanswered ringing defaults to one minute and two automatic snoozes; the duration and retry count are configurable. The steady-state client sync interval is 60 seconds.

The Android instrumentation suite needs an isolated emulator/test installation because it clears native alarm state. See [ALARM_TESTING.md](frontend/android/ALARM_TESTING.md). The frontend build, 20 frontend tests and 13 focused backend tests passed during development. APK compilation and physical-device acceptance must be recorded separately; these tests do not prove lock-screen delivery. Windows and iOS implementations were not extended by this Android work.

Web push setup checks browser capabilities, bounds permission waiting to 30 seconds and individual setup operations to 20 seconds, and reports the failed stage. Worker activation has a separate 15-second limit. These are per-step limits, not a total setup deadline. Generic provider failures no longer unregister the service worker. If the permission prompt is absent, allow Notifications through site controls or browser settings, return, and select Enable push. A manually granted permission is reused without requesting another prompt. If the browser exposes a separate push messaging setting, including “Use Google services for push messaging”, enable it as well. Guidance does not assume a browser brand; unsupported contexts retain in-app reminders while Cue is open.

On 6 October the owner reported successful setup after enabling Google push in Brave and manually allowing site notifications in Edge. These reports do not establish scheduled delivery with Cue closed or compatibility with every browser. Fourteen mocked setup tests passed for the latest changes; record physical delivery separately.

Generate browser push keys with `python manage.py cue_push_keys` using the virtual environment. It writes an ignored private file and refuses to overwrite an existing file. Use existing production keys when available. Enable push and run Test notification on each actual device. PWA installation and an Android APK are distinct installations with distinct permissions.

Android: set `VITE_CUE_API_ORIGIN` before running `npm --prefix frontend run native:sync` from the repository root, then run `npm --prefix frontend run native:android` to open Android Studio, or use the supplied GitHub workflow. Provide Firebase configuration if remote delivery is required. The workflow uses Node 22 and JDK 21 and emits a debug APK. It is manual (`workflow_dispatch`): pushing code does not build or install an APK, and re-running an old job uses that job's original commit. A fresh manual run on the chosen branch builds that branch's current commit. The workflow requires `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, and `ANDROID_KEY_PASSWORD` repository secrets; without them it fails rather than using a new disposable runner key. It signs debug builds with one persistent key and uses the workflow run number as the Android version code. Keep the original keystore and password backed up securely outside Git; losing them prevents future updates to these installations. The former debug APKs used a different temporary key and require a one-time uninstall before installing the first persistently signed APK. Before uninstalling, open the old app online and verify that alarms and pending offline actions have synchronized; local-only data and session state are erased. Public release still needs a release build and distribution review.

iOS: run the sync workflow and build `frontend/ios` with Xcode on macOS, a valid signing team, correct capabilities, and APNs configuration. The current wrapper uses notifications; an AlarmKit bridge is not implemented. Do not promise indefinite background audio, a forced fullscreen overlay, or silent-mode bypass. Apple Critical Alerts require a separate entitlement. [Apple documentation](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.usernotifications.critical-alerts).

Android fullscreen and exact-time behavior depends on platform permissions and restrictions. A declaration in the manifest is not proof of granted access. [Android alarm documentation](https://developer.android.com/develop/background-work/services/alarms), [fullscreen behavior](https://developer.android.com/about/versions/14/behavior-changes-14).

## Deploy and verify

1. Back up the database and securely preserve encryption, signing, and provider credentials. Record the current commit and migration state.
2. Build from the repository with `Dockerfile.render`; configure the variables above. The Docker context excludes private documents, reports, tests, local state, previews, and native source directories.
3. Use the existing persistent PostgreSQL database. `start_render.sh` applies migrations before Gunicorn; an unavailable or quota-suspended database can prevent the service from starting.
4. Verify `/api/live/` for process liveness and `/api/health/` for database readiness (`SELECT 1`, or 503 if unavailable). Use the database-free liveness route for routine hosting probes. Check registration/sign-in, ownership separation, manual scan, approval, edit, and alarm creation.
5. Configure a scheduler: POST every minute to `https://YOUR-HOST/api/internal/cron/tick/`, header `Authorization: Bearer <private token>`. Do not put the token in a URL. Expect 202 for newly queued work or 200 for already-running work; inspect completion/error logs.
6. Link an authorized Gmail/WhatsApp test account, receive a new event, check evidence and review, and restart once to verify encrypted recovery.
7. Enable push separately on each device, test a future reminder with Cue closed, then test snooze/dismiss and reopening the event.
8. Monitor memory, scan failures, scheduler completion, database transfer, and delivery latency before increasing connection limits.

Updating `render.yaml` does not guarantee that a manually configured existing service receives the same environment changes. Check the actual service configuration.

### Moving to a new Render service or account

The owner supplied `https://cue-nb8t.onrender.com` as the replacement service. This is a deployment record, not a live availability check. `.github/workflows/build-android-apk.yml` now sets `VITE_CUE_API_ORIGIN` to that service. Run the Android workflow and install the newly built APK to replace clients compiled for the previous host.

1. Back up the database and choose the intended database URL. When reusing encrypted data, restore the original `CUE_CREDENTIAL_KEY`. Blueprint `generateValue` entries create new keys for a new service; those keys cannot decrypt old data. Preserve the signing key if session continuity is required.
2. Set allowed hosts (including `127.0.0.1` for the socket worker), frontend URL, and trusted CSRF/CORS origins for the new deployment and its clients. Confirm socket transport and the browser-free configuration.
3. Set Google OAuth client credentials and register the new exact callback, `https://cue-nb8t.onrender.com/api/email/google/callback/`. The blueprint does not supply the Google client credentials automatically.
4. Update the scheduler URL to the new host's `/api/internal/cron/tick/` and its bearer header to that service's `CUE_CRON_TOKEN`. Verify the small JSON response and subsequent completion log.
5. Restore push credentials. A changed browser origin needs a new permission/subscription setup; retain the VAPID identity where existing subscriptions are reused. Rebuild and reinstall native clients with the new API origin; changing server environment variables cannot change an installed APK's compiled URL.
6. Test saved-session restoration before relinking, then repeat the deployment acceptance checks above. Observe Render outbound traffic and database usage after the move. Creating a new service does not fix excessive traffic in the application.

## Troubleshooting

| Symptom | Check and corrective direction |
| --- | --- |
| Vite says ready but launcher times out | Launcher checks owned-process listener on IPv4/IPv6; verify port ownership and local probes before killing anything |
| UI says backend unavailable | Verify API origin, backend process, health and JSON response; frontend backs off failed GETs for 30 seconds |
| WhatsApp status repeatedly polled | Polling alone is not an error; inspect worker state, heartbeat, slot cap and logs |
| QR never appears | Verify socket transport in the deployed code/environment, loopback host, Node dependencies, and actual worker error |
| Legacy worker falsely appears alive | PID may have been recycled; identity checking uses process creation time rather than PID alone |
| Too many WhatsApp sessions | Linking attempts occupy the global cap; check capacity and expired attempts before raising it |
| Restart loses connection | Verify persistent database state and unchanged credential key; provider revocation still requires relinking |
| Saved WhatsApp session exists but cannot initialize | Inspect `session_unreadable`; recover the original encryption key, or deliberately forget the unusable connection and relink |
| Google access blocked | Verify exact callback, enabled API, OAuth audience/test-user status and client credentials |
| Email scan failed and cursor retained | Check provider authorization/network; retry after fixing it, retain idempotency/cursor state |
| Cron timeout | Distinguish endpoint reachability from queued work; inspect database startup and `Cron tick failed` logs |
| Cron 401 Unauthorized | Use the current service's nonempty `CUE_CRON_TOKEN` with the exact header prefix `Authorization: Bearer `; never share the token in logs or screenshots |
| Cron 405 Method Not Allowed | Configure POST, not GET, to `/api/internal/cron/tick/` |
| Cron output too large | Check the exact endpoint, status, content type, and redirects; the normal tick response is tiny JSON, not the site's HTML or an error page |
| Gunicorn fails in WhiteNoise with `'str' object is not callable` | `WHITENOISE_ADD_HEADERS_FUNCTION` must be the imported callable; keep the corrected settings rather than a dotted-path string |
| Render outbound bandwidth exhausted | Compare HTTP Responses with Service-Initiated traffic; investigate socket/database writes when the latter dominates |
| Database transfer exhausted | Reduce unnecessary reads; deletion does not reset transfer accounting; preserve data while restoring provider access |
| Push unavailable | Check production VAPID pair, permission, service-worker activation and active subscription |
| Push test accepted but nothing visible | Check device tray/settings/Focus and provider response; accepted is not displayed |
| Native app cannot sign in | Verify build-time API origin, HTTPS, credentialed CORS, CSRF origins and secure native cookie settings |
| Wrong date or time | Reproduce with receipt timestamp and Africa/Lagos timezone; check extractor before changing display formatting |
| No alarm after approval | Check confirmed/future status and `remind_at`; check the event-time alarm separately from advance alerts and tier reminders |

## Tests and safe maintenance

Run the commands in the main README. Focused suites cover extraction/rules, ingestion/matching, onboarding and partial preference updates, cron, email cursor safety, WhatsApp linking/socket persistence, OAuth, browser push, native push, and desktop delivery. The bridge test command discovers both session and persistence suites, covering binary state preservation, retry behavior, save deduplication, delta persistence, concurrent-save durability, and message filtering. The frontend polling test checks hidden/offline pauses, resumption, and cleanup.

For a parsing fix, add an anonymized input, fixed reference time, expected extraction/review result, and a negative example. For a persistence fix, check replay and concurrent-update behavior. For an API fix, verify another user's identifier cannot access the record. For an alarm fix, verify repeated approval, snooze, acknowledgement, and one channel failing while another succeeds. Do not copy real private messages or credentials into fixtures.

For model changes, create a new migration, inspect its operations, test upgrades against a copy, and back up before production. `makemigrations --check --dry-run` should report no uncommitted model drift. Never edit already-applied migrations to disguise a new schema change.

A rollback has two parts: compatible code and compatible data. Reverting code alone does not undo a migration. Restore a tested backup into an isolated database first, then verify counts, constraints, decryptability, and account isolation before switching production. Never run experiments against the only live database.

## Bandwidth and operational tradeoffs

The reported incident showed about 9.65 GB of Service-Initiated traffic versus 2 MB of HTTP Responses. Those supplied dashboard figures are historical observations, not a current usage reading. Frontend caching alone cannot explain or resolve that imbalance; measure the server's external traffic as well.

Routine inbox review refreshes every 30 seconds; dashboard, badge, history, schedule, and upcoming lists generally refresh every 60 seconds. Routine list polling pauses while hidden or offline and refreshes when the client returns. WhatsApp linking polls every two seconds while active and throttles idle checks to 60 seconds. The tradeoff is less immediate list/status updates. In-app alarm polling remains ten seconds and native alarm synchronization remains 60 seconds.

Dynamic responses use gzip middleware, and the server image precompresses frontend assets. Versioned assets can be cached; the application shell revalidates. `/api/live/` avoids database queries for hosting probes, while `/api/health/` checks database readiness. Startup migrations still require a reachable database. These changes address specific sources of traffic, not all Render or database usage.

### WhatsApp database writes

The bridge now sends one full encrypted session baseline when linking, followed by PATCH requests containing only changed credentials and keys. Migration 0024 adds `whatsapp_socket_records`; it does not rewrite existing sessions. Existing snapshots remain readable, with encrypted changes overlaid during restoration. Key deletions are retained as encrypted tombstones so old baseline keys cannot reappear. Updates replace a record for the same key rather than appending every change. Each write commits before the worker acknowledges it; failed writes remain retryable.

The `[BANDWIDTH] whatsapp_db` log reports cumulative full writes, delta writes, queue writes, and encrypted payload bytes per web process. It emits on a write after at least 60 seconds since the previous report. These are application payload counters, not Render billing figures: SQL/TLS overhead, WhatsApp protocol traffic, other database operations, and other services are excluded. Compare them with Render's Service-Initiated metric before claiming the quota issue is resolved. Alarms and notification intervals are unchanged.

On 10 October 2026, an empirical baseline over 21 hours of continuous uptime (76,178 elapsed seconds) recorded 0 full writes, 2,384 delta writes, and 7.94 MB of encrypted payload bytes (~104 B/s or ~8.8 MB/day). Render month-to-date outbound showed 1.25 GB Service-Initiated vs 114 MB HTTP Responses, and Neon showed 0.87 GB data transfer over 10 days (31 CU-hours, 45.66 MB storage). That observation produced a provisional projection of about 3.75 GB Render / 2.6 GB Neon per month. The supplied 15 October dashboard already shows 4.45 GB Neon transfer, so the earlier projection does not establish current quota safety; the historical measurements remain unchanged.

Do not roll back to a version that only reads `encrypted_state` after delta writes have started: it would restore stale keys. A rollback requires consolidating the records into snapshots while workers are stopped, or using code that understands both tables. Keep the added table and session data intact.

Record provider usage before and after a representative run, with elapsed time, connected accounts, activity, and deployed commit. Notifications and successful cron ticks are not quota alerts. These optimizations do not guarantee that free limits will never be reached; check provider usage separately and investigate unexplained growth before increasing traffic.

## Known maintenance risks

- Several session-authenticated mutation views use `csrf_exempt`. CORS and ownership filtering are not substitutes for CSRF protection. Audit these endpoints before a wider release, especially with SameSite=None native cookies.
- Process-local cron locking and per-user Node subprocesses limit safe horizontal scaling. Background cron threads can be interrupted during redeployment.
- The parser is rule-based and English-oriented; ambiguous dates and missing times require review. The default timezone is not a complete per-user timezone implementation.
- The tier-scheduling helper and the active single-reminder service differ; resolve intentionally if tier behavior is required.
- SQLite passing tests does not establish PostgreSQL concurrency correctness or prove production capacity.
- Physical Android/iOS delivery, backup restore drills, long-running load, provider consent/distribution readiness, and accessibility need recorded acceptance evidence.
- There is no assumption of a formal security audit, privacy-policy publication, store approval, or guaranteed 24/7 service.

## Transfer checklist

Transfer repository access, hosting account/service ownership, database ownership and billing controls, scheduler ownership, OAuth project, Firebase project, Apple team/APNs assets, domain/DNS where applicable, signing-key custody, backup access, and support responsibility. Use a private credential manager for secrets; record recipients and rotate credentials deliberately after confirming decryptability requirements.

The recipient should clone the repository, run it locally, execute tests, deploy to a separate environment, restore a backup, explain ingestion and reminder state, link a test source, and demonstrate each claimed notification path. Record actual test date, device/OS, commit, outcome, and remaining defects. Agree on ownership/license terms and a maintenance contact before signing off.

Private development history and academic reports belong to the project owner and are intentionally outside the tracked code. Old planning documents are historical evidence, not current operating instructions.

The [private documentation index](private-docs/README.md) identifies the current reports, guides, evidence and historical archive. A narrow current-document allowlist is tracked in this private repository; dated history, editable guide sources and completed evidence remain local. Follow `AGENTS.md` when updating them.

For a whole-repository inventory, use the root README's “Finding files without confusing old copies” table. Source, migrations and workflows are tracked; ignored dependencies and build products are reproducible, whereas local WhatsApp profiles, credentials, backups and database files may preserve unique state. `private-docs/history/` also contains dated report snapshots and older Windows EXEs for rollback; none is the current report set or a second source tree. `private-docs/qa/` is render verification, not handover material. Do not bulk-delete ignored folders when cleaning documentation.


### Alarm states and offline viewing

Migration `0025_alarm_snooze_state` adds snooze history and an automatic retry counter. Schedule/detail views distinguish Scheduled, Ringing, Snoozed, Dismissed and Missed. By default, an unanswered ring lasts one minute and automatically snoozes at most twice; Settings/event overrides can reduce or disable retries and change ringing duration; manual snooze resets that allowance. Android performs these actions locally. Browser automatic retries require connectivity.

Android attempts authenticated synchronization after actions and every 15 seconds only while ringing, using the existing WebView session and CSRF protection. Firebase sends best-effort state invalidations to other Android installations. Open browsers clear obsolete ringing overlays on the next due check (normally ten seconds); schedules refresh periodically. Offline or expired-session devices reconcile on reconnect/sign-in. No instantaneous synchronization is promised across disconnected devices. Unchanged native schedules are preserved rather than cancelled and rearmed each sync.

The last loaded schedule, alarm list, preferences and profile are cached locally for up to seven days and cleared on logout/account change. An offline banner distinguishes saved information from live data. Scans, new messages and server edits still require a connection; native ringing controls work offline. No live due-alarm poll or credential is cached. A native APK includes its UI assets; browser offline launch also depends on its cached assets.

Native screens apply system-bar/cutout insets and provide accessible icon controls plus Details. Exact timing and lock-screen permissions still matter; Android can show a heads-up banner while the phone is in use. Deploy the migration and build a new APK before device testing. The revised native compilation and physical acceptance remain pending; frontend and backend checks do not prove Android delivery.

### Schedule and alarm screen follow-up

The schedule opens on Active, with Today and Completed tabs. Completed contains dismissed or missed alarms and ended events; a current snooze stays active even after the original event ends. The server filters before pagination, so old events cannot crowd upcoming events out of the first page. Completed pages show newest events first. Dashboard Next up uses the latest alarm state and the snooze time, and refreshes after local alarm actions or native synchronization.

Connection failures must persist for five seconds before the offline banner appears; a successful connection cancels the warning. This avoids a brief startup failure immediately showing an offline message. The banner still appears for sustained loss of connectivity.

For an explicit "today at 8:30" entered after noon, Cue chooses 8:30 PM when that evening occurrence is still ahead. Explicit AM, a leading-zero 24-hour clock, historical wording and time ranges are not reinterpreted by this rule. If the evening occurrence has also passed, Cue does not move an explicit today to tomorrow.

The Android alarm screen now uses a dark event card, clock, readable saved event information, a Details link, and separate circular snooze/dismiss icons with accessibility labels. It still renders natively without network access. Rebuild and install the APK to get this screen. The ongoing alarm notification includes expanded event information. Android controls heads-up presentation while unlocked; Cue does not request general draw-over-other-apps access. Full-screen permission supports persistent heads-up alarms on Android 14, but device settings and implementation still matter. The one-minute ringing limit and automatic snoozes remain in effect.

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

Migrations 0031 and 0032 add custom sound storage, flexible delivery preferences and the updated sound constraint. Migration 0033 caps Settings and event advance alerts at 30 minutes and converts untouched earlier advance alerts to ordinary reminders; open the rebuilt Android app online to refresh saved schedules. There are now 15 application models plus Django User and 34 dashboard migrations. Android must be rebuilt and synchronized online to cache uploaded clips before offline alarm testing. Cache/download errors remain failures to synchronize, rather than reported successful saves.

WhatsApp now accepts live batches and catch-up messages since its stored listening cutoff. An encrypted local inbox queues up to 1,000 messages or 4 MB, processes them in order and retains later messages while temporary ingestion failures retry. Permanent failures retain the queue for repair/restart. The pending queue is also durably persisted to the database in `WhatsAppSocketSession.encrypted_queue` encrypted with `CUE_CREDENTIAL_KEY` and restored on worker startup, allowing pending retries to survive Render instance replacement while using an encrypted local file for fast worker restarts. Overlapping saves coalesce and unchanged empty queues emit no database writes; `WriteMetrics` measures `queue_writes` and payload bytes in the `[BANDWIDTH] whatsapp_db` log. Historical synchronization remains disabled. Trigger/ignore rules and extraction still determine which messages become events or review items.

The socket ingestion endpoint schedules targeted native and web discovery dispatch after the message transaction commits, without blocking the WhatsApp worker on provider calls. The existing minute cron retries pending recipients if the immediate best-effort task fails or the process stops. Targeted dispatch does not prepare unrelated repeat rounds. This changes notification latency after ingestion, not WhatsApp transport latency; Connected reflects a live worker/socket heartbeat rather than acknowledgement of any particular message. Android FCM registration still requires a first app open and notification permission. The UI waits five seconds before showing a failed-connection pill on startup or network handoff. Verify separately the sender's delivery ticks, Cue inbox arrival, push arrival, device token registration and cron completion; no live two-phone timing is yet claimed.

Focused automated checks cover upload validation/ownership, inherited and overridden preferences, preserved cancellations, ordered message bursts, duplicate IDs, temporary failures and catch-up filtering. Browser checks cover decoding/upload selection and saving controls. Physical Android audio, offline playback, OS channel behavior and live WhatsApp/provider delivery are pending evidence. No new deployment or production-device pass is claimed.

Inbox badges count pending meetings plus messages needing review. Meeting confirm, dismiss and merge actions apply an optimistic count change and restore it on failure; review dismiss does the same. Approval of a review message moves it to a pending meeting after success, changing the two tab counts but not their combined total. A final server count reconciles each action, while periodic polling picks up changes from other devices. Opening details alone does not mark an item handled.

The current alarm presentation separates event title from source attribution. For a WhatsApp group event with a known sender, the source line reads “From [sender] in [group]”; a group-only event reads “In [group]”. The extraction path can retain a short subject phrase after a trigger, and display strips legacy generated “(from …)” suffixes without renaming saved records. Web, Android and Windows alarm and advance-alert screens share the light Cue palette, live time and event-first hierarchy. Details expands up to 420 characters of the saved source message plus location when available. The Android local schedule and remote alarm payload carry that bounded excerpt so Details can expand without opening the web interface; older cached alarms need synchronization. Mobile actual-alarm controls are round, with Details above the spaced Snooze and Dismiss controls. Advance alerts use Got it and Cancel alarm. Settings offers both web previews; the local development preview also accepts `?kind=heads_up`. This is a source/build update; verify a rebuilt APK and installer visually, with long titles, unknown sender, group sender, screen lock and offline actions before recording acceptance.

## Preview, install and notification follow-up (8 October 2026)

Settings alarm previews remain visible during due-alarm polling. The installed Windows app receives Preview alarm and Preview advance alert commands from its embedded Settings page and opens the same native test forms as its tray menu; update both the hosted frontend and Windows executable for that path. The owner confirmed that the updated tray Open Cue command restores the main window. Browser early-event notifications now avoid Snooze even when a payload is labelled as an alarm; verify a newly delivered Edge notice because old notices cannot be rewritten. The Android native card and web mobile modal have softer rounding, a mint/cream gradient and more spacing. Range controls have a smaller touch target and permit vertical scrolling. Source builds and a local browser layout preview are evidence only; test Settings previews on web, installed Windows and a newly built Android APK.

Device-aware install choices use `/api/downloads/` URLs. Historical release snapshot from 9 October: the default pinned GitLab links then pointed to `Cue-Android-f771a3a-v19.apk` (code 19) and `CueSetup-ecb80c3-v0.2.5.exe` at commit `ca0761889906c35ecec69f1008a1e6aa50e658d4`; both returned HTTP 200 and the owner reports working downloads and apps. These are the existing uploaded filenames, not the future naming rule. When publishing a later build, verify its signing identity, anonymous link and hash, then update the pinned commit or set the appropriate Render override. An empty override disables that button. Do not proxy large files through Render. Dispatch the Android GitHub workflow for each new APK; pushing source alone does not rebuild it.

For the next release, use GitHub Actions **Build Android APK** or **Build Cue Windows installer** on the desired branch after pushing its source. Android's workflow run number becomes `versionCode`; for Windows first increase `<Version>` in `windows_companion/Cue.Companion.csproj` and build from that commit. Record the resulting file name, version, signing identity where applicable, size and SHA-256 hash. Upload only the chosen APK/installer to public GitLab `cue-downloads`, note the GitLab commit SHA, and anonymously download the file from a URL containing that SHA to compare hashes. In `dashboard/views.py`, replace the corresponding `verified_defaults` URL with that commit-pinned raw file URL and advance `android_code` or `windows_version` to exactly match the uploaded binary. Update `dashboard/test_downloads.py`, run its tests, push Cue, then verify the deployed `/api/downloads/` JSON and `/download` page. A GitLab upload does not update Cue's version metadata by itself. If using a Render URL override instead of source defaults, set the corresponding `CUE_ANDROID_VERSION_CODE` or `CUE_WINDOWS_VERSION` environment variable at the same time. Do not advertise a file before verifying it, and do not advance the version without a matching downloadable file.

The current banner is advisory. It appears only in a supported installed app when the advertised version is higher, and dismissal is stored in `sessionStorage` for that advertised version; it can reappear in a later app session or when a newer version is advertised. The new source supports opt-in minimum versions through `CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` and `CUE_WINDOWS_MIN_SUPPORTED_VERSION`. Both default to off. When a minimum is configured at or below the verified advertised version, a client containing this new code and installed below that minimum shows a non-dismissible required-update screen on every route while connected. The Android download button opens the system browser. When offline, that screen is hidden so cached information and local alarms remain usable; the native alarm presentation can appear above the screen. This is client-side gating only: the server does not reject old API clients by version. Android build 15 and older do not include the required-update UI, so raising the minimum cannot retrofit them. Do not enable a minimum until a newer APK with this code and a tested upgrade path is publicly available. Keep server APIs compatible with older deployed clients during rollout and record physical-device acceptance before relying on the gate.

## Version labels and release evidence

The sign-in, sign-up and public download pages display a compact project credit and version footer; Settings displays an About Cue card. The credit is limited to the report author's name, department and university. Vite embeds the frontend package version. Android reads its installed version and build code through Capacitor App; Windows reads its installed companion assembly version from the `CueDesktop/<version>` user-agent suffix and also displays the hosted web build. The year derives from the device clock. A new Render deployment updates web content used by the Windows WebView but does not change the Windows executable; a new installer is required for that. Version display alone is not update acceptance or server-side version enforcement. `/api/downloads/` advertises the verified Android code-17 APK and Windows 0.2.1 installer. Do not increase a minimum-supported version until a newer published build and its upgrade path are checked on devices. The code-16 Android candidate has only packaging and signer checks so far.

## Candidate build and promotion boundary

Both workflows from source `9cdf060` succeeded. The APK and installer were uploaded to public GitLab and anonymously downloaded with hashes matching local QA; Android signing matches code 15. The pinned `/api/downloads/` links and advertised versions now identify those exact files. Minimum-supported versions remain off. Test an older installed client showing a notice, an in-place upgrade, offline saved alarms and pending-action reconciliation. Server-side app-version rejection is not implemented.

GitHub Actions Android run `37889316160` and Windows run `37889318839` both succeeded for commit `9cdf060`. The extracted APK is code 17 and its v2 signer matches the public code-15 certificate. The Windows installer packages source version 0.2.1; the local source assembly reports 0.2.1.0. The filenames, sizes and SHA-256 values are in the private evidence change notes. The GitLab copies match those ignored local QA artifacts. Device upgrade, update-notice acceptance and offline alarm acceptance remain pending; minimum versions are still off.

After commit `149b9c7`, the live `/api/downloads/` endpoint returned the commit-pinned Android 17 and Windows 0.2.1 URLs with both minimum versions off; `/download` returned HTTP 200. These read-only checks do not establish installed update notices, in-place upgrades or offline alarm continuity.

## Public installer filename rule

Future Android workflow downloads contain `Cue-Android-v<versionCode>.apk`; future Windows workflow downloads contain `CueSetup-v<major.minor.patch>.exe`. The `v` introduces the binary version, not a release channel or source commit. Android `versionCode` is the GitHub workflow run number; Windows version comes from `windows_companion/Cue.Companion.csproj` and the installer registration. Record the full source SHA, run ID, signer or installer version, size and SHA-256 in release evidence rather than the filename. Never infer trustworthiness from a filename alone. Upload without overwriting older files, pin each raw URL to the GitLab commit containing it, and update `dashboard/views.py` plus its tests with the matching advertised version. The historical Android 19 and Windows 0.2.5 uploads have their older commit-bearing filenames; their names need not change. The minimum-version variables stay off until an installed older client has safely upgraded.

An owner test on 9 October found that Android and Windows both rang while offline. The Windows native overlay remained after its short sound; after a Windows snooze and Android dismissal, reconnection caused sound inside the desktop Cue view without a new foreground alarm window. Two paths contributed: the embedded WebView was still polling due alarms alongside the native companion, and a stale offline dismissal could lose to a snooze that synchronized first. The WebView due poll is now disabled only for `CueDesktop/`; ordinary browsers retain their alarm fallback. The companion closes open native alarm/reminder forms missing from a refreshed schedule. The native action endpoint now lets a dismissal of that same snoozed alarm win regardless of which offline action reaches the server first, while unrelated edits keep revision protection. Windows source version is 0.2.2, but public download metadata remains 0.2.1 until a new verified installer is uploaded. Backend action tests (14), the frontend build and Windows source build passed. Retest both reconnect orders, foreground overlay, sound duration and a due alarm with Cue hidden after installing the newer build; the owner observation is not a full Android or Windows acceptance pass.

Windows workflow run `37899851997` produced `CueSetup-dcfdd47-v0.2.2.exe` from the pushed fix, with SHA-256 `00FCF25D3BA0E9F6BF931B2290D68A3910CCD27B9F16AC48809BBAE34E7811E9`. The owner's previous executable was backed up, and the verified installer installed locally; the new `Cue.exe` reports file version 0.2.2.0 and is running. The public GitLab file and `/api/downloads/` still advertise 0.2.1. Local installation does not verify an actual due alarm or the reconnect sequence. Upload and hash-check 0.2.2 publicly before changing the pinned URL and advertised version.

The owner then reported that Windows scheduled-reminder sound and alarm preview sound remained short despite high duration sliders; Android behaved as expected, and Keep ringing was on. The Windows reminder used `SoundPlayer.Play()` once, so two-second clips ended before its ten-second maximum timer. The native alarm/advance previews also used a fixed `Repeat=false` and 15-second duration, ignoring Settings. In 0.2.3, reminders call `PlayLooping()` and stop at the selected notification duration, while preview messages carry the current sound, duration and Keep ringing choices to validated native forms. The tray test uses the last synced settings. Real event alarms retain per-event overrides; Keep ringing off still means one clip. A Windows source build and frontend production build passed; physical playback remains pending. Do not advance `/api/downloads/` from public 0.2.1 until a verified installer is uploaded and tested.
Windows workflow `37904786825` succeeded for source `1bbbb8a4857f080046aec6b48c17506f0e1c46ab`. The installer `CueSetup-1bbbb8a-v0.2.3.exe` is 36,010,790 bytes with SHA-256 `8D37FB7E32CB398618AB8B6D36B469A8BA215BB3176A95B7AA6ED44317CCD817`. The previous installed executable was copied to dated local history, then the verified installer upgraded Cue to file version 0.2.3.0 and restarted it. This is packaging and installation evidence only; timed playback, early-dismiss silence and real per-event override behavior still need device checks. The public download still advertises 0.2.1.

The owner clarified that the short sound is the ordinary scheduled reminder notice and that Windows may show it without audible sound; the advance alert is a separate path. Audit found Android's cached PCM length used `seconds * sampleRate` rather than `seconds * sampleRate * blockAlign`, halving duration for Cue's PCM16 mono clips. The next Android build changes this calculation, repeats short tones for any positive length, and increments cached WAV and notification-channel versions. Its manual workflow compiles instrumentation-test source without a device run; a first attempt to package the test APK hit duplicate Kotlin classes from plugin dependencies after app and test Java compilation had passed. Windows 0.2.4 source replaces the reminder's looping stream with a finite WAV of the selected length, calls `SoundPlayer.Load()` before playback, and retries with bundled Cue classic when a non-silent selected clip fails. The open-web-page reminder chime and preview now loop short clips to their selected limits, including 1–3 seconds. Browser/PWA system push audio while Cue is closed is still chosen by the OS/browser and cannot be timed by page JavaScript. Test actual due reminders with the page open and closed, plus native Android and Windows notices, before declaring sound-duration acceptance. The current public Android code 17 and Windows 0.2.1 binaries do not contain this correction.

Windows run `37908497666` from source `2657a9f` succeeded; its local ignored installer `CueSetup-2657a9f-v0.2.4.exe` is 36,000,697 bytes, SHA-256 `2A636C4F476EF0E2E4426AF3EE81C59E1B1A1FFAB8CA24346986B8993A88AC2D`. The prior Windows executable was saved in dated local history before installing this build. The installed file reports 0.2.4.0 and Cue restarted. Android run `37919302146` from `f771a3a` succeeded after the workflow correction; `Cue-Android-f771a3a-v19.apk` is 17,304,334 bytes, SHA-256 `BD2C1940519551BACA1616EF8F0435923ACA259C3D3694327304AB40941764A6`. Its manifest code is 19 and APK v2 certificate fingerprint matches code 17 (`5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`). The corrected workflow compiled instrumentation-test Java but did not package or run the test APK. An open-web-page deployment returned the new frontend bundle `index-YYWIUnNn.js`. No phone installation or timed native/web playback has been observed on these builds. Keep public metadata at Android 17/Windows 0.2.1 until verified new GitLab uploads are available.

Windows 0.2.5 extends the selected notification sound and 0–10-second length to actionable new-item, detection and Review windows. These windows previously presented silently. The same finite-clip playback helper now serves them and scheduled reminder notices; a non-silent unavailable clip falls back to bundled Cue classic. Routine sync and connection-status windows remain silent. Workflow `37920577526` succeeded from `ecb80c34cb016fb699605c92352313cd6d7394b5`; the local installer `CueSetup-ecb80c3-v0.2.5.exe` is 36,004,721 bytes, SHA-256 `D78E6A70CD611EC274BF98FA923950A184F8703CD988988840BC58763E4DB826`. The previous executable was saved in dated history, the installer exited successfully, Cue restarted and its installed file reports 0.2.5.0. Time both a real scheduled reminder and a newly detected/Review item before claiming Windows notification acceptance. Public download metadata remains at 0.2.1.

Release-link update, 9 October: the owner reports that Android 19 and Windows 0.2.5 work and that both uploaded GitLab links download successfully. The default `/api/downloads/` response now advertises those versions using pinned GitLab commit `ca0761889906c35ecec69f1008a1e6aa50e658d4`; both pinned URLs returned HTTP 200. The source APK/installer hashes and installed versions are recorded above. The public copies were not independently hash-compared in this update. Check Render for `CUE_ANDROID_DOWNLOAD_URL` or `CUE_WINDOWS_DOWNLOAD_URL` overrides; if present, update or remove them, with matching `CUE_ANDROID_VERSION_CODE` and `CUE_WINDOWS_VERSION`. Keep both minimum-version settings off. Neither manual build workflow was run for this change.

## Windows companion conditional sync & notification excerpt parity (10 October 2026)

On 10 October, two operational behaviors were improved:
1. **Lightweight Conditional Polling (`/api/native/sync-check/`)**: Previously, the Windows Companion relied on a 5-minute polling interval to conserve Render web and Neon database resources, which created a window where newly detected items and remote schedule updates could be delayed by up to five minutes. Under Option 2, the companion now uses conditional version checks:
   - Queries `GET /api/native/sync-check/?v=<version>` every 15 seconds during active desktop input (Win32 `GetLastInputInfo` idle time < 5 minutes) and every 60 seconds during user inactivity (> 5 minutes).
   - The backend computes a compact 16-character SHA-1 hash over upcoming confirmed alarms, active actionable discovery notifications, and user preference update timestamps.
   - If the version matches, the endpoint returns `{"changed": false}` with zero database writes and minimal payload transfer (~45 bytes).
   - If the version changes, the companion immediately triggers a full `/api/native/alarm-state/` synchronization, reducing latency from up to 5 minutes to ~10–15 seconds.
   - Reconnecting after sleep, power resume, login, or manual tray "Sync now" clears the stored version to force an immediate full sync. A 10-minute safety fallback full sync is retained. Active ringing continues 2-second accelerated sync.
2. **Notification & Due Alarm Message Context Quotations**:
   - In alignment with Review notification formatting, detected items (`detected`), auto-scheduled confirmations (`alarm_set`), and due alarms across Web push (`_payload`), native mobile push (`send_native_push`), Windows Companion (`native_alarm_state_api`), and React browser system notifications now include a bounded source-message excerpt wrapped in quotation marks (`· “{excerpt}”`).
   - Automated tests in `dashboard.test_meeting_notifications` and `dashboard.test_native_alarm_actions` confirm excerpt generation, version sensitivity, and full regression test suite pass. Windows Companion compiles cleanly in both Debug and Release configurations.
3. **Windows Companion Action Parity & Reminder Context Parity**:
   - **Removal of 'New Cue item'**: Generic 'New Cue item' headers and body copy have been eliminated. Notifications now display explicit item titles (e.g. `Detected · {title}`, `Alarm set · {title}`, `Review · {sender}`) and formatted bodies matching Android push notices.
   - **Interactive Action Parity**: Windows desktop notices (`DesktopNoticeForm.cs`) now provide interactive buttons matching Android:
     - `detected`: `Approve` (asynchronously submits to `/api/native/discovery-action/` and triggers schedule sync), `Review` (navigates Cue to the item), `Dismiss` (dismisses via API).
     - `alarm_set`: `Details` (opens event in Cue schedule), `Dismiss alarm` (dismisses via API).
     - `needs_review`: `Review` (navigates Cue to review tab), `Dismiss` (dismisses via API).
   - **Reminder Notification Sender & Quoted Excerpt Parity**: In `native_alarm_state_api`, `row['body']` now prepends `a.meeting.source_caption` alongside the start time, location, and quoted excerpt (`· “{excerpt}”`). This ensures Android scheduled reminder notifications (`CueReminderNotification.java`) and full alarms (`CueAlarmService.java`) display who the reminder is from and the message quotation. In Windows Companion (`ReminderNoticeForm.cs`), a dedicated body label displays `alarm.Body` so desktop reminders display the sender and quoted message context.
   - Windows Companion version bumped to 0.2.9 in `Cue.Companion.csproj`, `CueWindow.cs`, and `installer/Cue.nsi`.

## 10 October 2026: Contact alias mapping, in-app password changes, topbar polish, and marketing landing page architecture

1. **Contact Alias Mapping & Caller ID Resolution (`0036_contactalias.py`)**:
   - Added `ContactAlias` model with unique constraint on `(user, normalized_phone)`. Total application models: 16 (plus Django User); numbered migrations: 36.
   - Built `dashboard/contacts.py` providing phone number normalization (E.164 and local Nigerian/international formats with last 9–10 digit suffix matching) and vCard parser supporting vCard 2.1, 3.0, and 4.0 specifications with line unfolding and multi-value telephone decoding.
   - Integrated alias resolution into `ingest_message` (`dashboard/services.py`): incoming WhatsApp/SMS messages with raw senders (e.g., `Ada (+2348012345678)` or `+2348012345678`) automatically resolve to friendly names in message records and extracted event titles.
   - Added REST endpoints: `GET /api/contacts/`, `POST /api/contacts/save/`, `POST /api/contacts/import-vcf/` (supporting preview and selective bulk import), and `POST /api/contacts/<id>/delete/`.
   - Added `ContactsManagerCard.tsx` in Settings with vCard file upload, import preview table with item selection, manual alias entry, and deletion controls.

2. **In-App Password Change for Authenticated Users**:
   - Added `POST /api/auth/change-password/` (`dashboard/views.py`), allowing logged-in users to update passwords directly from Settings.
   - Verifies `current_password`, enforces Django password validation rules (`validate_password`), updates password via `user.set_password`, and calls `update_session_auth_hash(request, user)` to keep the active session authenticated.
   - Added `ChangePasswordCard.tsx` in Settings with current and new password inputs, visibility toggles, and live strength validation.

3. **Topbar Redesign & Monitoring Bar Polish**:
   - Removed the non-functional top search bar, keyboard shortcut listeners (Ctrl+K), and floating dropdown from `Topbar.tsx` to eliminate interface clutter, while preserving contextual search inputs on Schedule and History/Scan Logs pages.
   - Redesigned topbar with an active background monitoring indicator (`● Cue Active · Autonomous background detection`), direct `+ Scan message or flyer` action button leading to `/scan`, connection badges (WhatsApp, Email), and pending review notification bell.

4. **Marketing Landing Page & Standalone App Bypassing**:
   - Rebuilt the root URL (`/`) into a comprehensive marketing landing page (`LandingPage.tsx`) featuring hero section, interactive 3-step chat-to-alarm progression mockup, feature bento grid, multi-device ecosystem cards, privacy architecture overview, and interactive FAQ accordion.
   - Dynamic authentication CTAs: shows "Go to Dashboard" when logged in and "Sign In / Get Started Free" when logged out on regular web browsers.
   - Standalone environment detection (`frontend/src/services/environment.ts`): inspects Capacitor native platforms (`android`/`ios`), User-Agents (`CueDesktop`/`CueAndroid`), WebView2 host (`window.chrome.webview`), and standalone PWA display modes (`(display-mode: standalone)`).
   - Standalone app bypass: when accessed from native Android APK, Windows Companion, or installed PWA, the marketing page is completely bypassed, navigating immediately to `/dashboard` (if authenticated) or `/login` (if unauthenticated).
   - Application routing restructured: marketing landing page served at `/`, application dashboard served at `/dashboard`. `cue_web/urls.py` updated to include `'dashboard'` in `spa_routes`.

## 11 October 2026: PostgreSQL cursor portal invalidation fix, high-volume VCF deduplication and chunked ingestion, grounded copy, and wide layout polish

1. **PostgreSQL Cursor Portal Invalidation Fix**:
   - Resolved a production crash on Render where background cron ticks crashed during discovery repeats with `psycopg.errors.InvalidCursorName: portal "_django_curs_..._sync_1" does not exist` inside `prepare_repeats` (`dashboard/discovery_notifications.py`).
   - *Cause*: Calling `ids.iterator()` opens a PostgreSQL named server-side cursor. The subsequent `transaction.atomic()` block commits inside the loop, automatically invalidating and closing server cursors in psycopg3/PostgreSQL.
   - *Resolution*: Replaced `for pk in ids.iterator():` with `for pk in list(ids):`. This evaluates the small list of integer primary keys directly into memory without opening a named server cursor, preventing portal closure while keeping the atomic transaction intact.

2. **High-Volume VCF Import Optimization & Deduplication**:
   - Refactored `api_contacts_import_vcf` (`dashboard/views.py`) to eliminate sequential N+1 network queries during vCard uploads.
   - In-memory phone number deduplication using `unique_map` ensures duplicate occurrences of the same phone number in a `.vcf` file do not cause database integrity collisions or duplicate rows.
   - Batch chunked ingestion: existing contacts are loaded in a single query; new contacts are inserted in batches of 500 via `bulk_create` and existing contacts updated via `bulk_update` inside `transaction.atomic()`, reducing import time for 1,500+ contacts from >90s (worker timeout) to under 200ms.
   - Added server-side pagination to `api_contacts_list` (`page`, `page_size`, `total_count`, `total_pages`).

3. **UI Enhancements & Grounded Copy Polish**:
   - `ContactsManagerCard.tsx`: made collapsible accordion with total count badge (`{totalCount} contacts saved`), pagination controls (25 contacts per page), and deduplicated import reporting.
   - `ChangePasswordCard.tsx`: made collapsible accordion with clean expand/collapse chevron to reduce clutter in Settings.
   - `SettingsPage.tsx`: grouped settings into structured collapsible cards with live status badges (Account, Reminders cadence, Sounds & ringing, Device alerts & push, Password security, Contacts manager, and Data reset).
   - `Topbar.tsx`: removed center and left status badges/buttons completely (`Live monitoring` and `Scan message or flyer`), leaving the header area completely clean and blank while preserving the mobile logo drawer target and right-hand integration badges/notification bell.
   - `LandingPage.tsx`: removed generic marketing slogans, added explicit attribution to creator (`Jibril Olajuwon Olajire · Department of Computer Science · Lagos State University`), and expanded layout width to `max-w-[1600px]` with generous padding and margins.

4. **WhatsApp Native Message Edit Adaptation (B1) & Rigid Reconciliation (B2)**:
   - **WhatsApp Native Message Edits (B1)** (`whatsapp_bridge/session.mjs`, `whatsapp_bridge/worker.mjs`, `dashboard/whatsapp_socket_api.py`, `dashboard/services.py`):
     - Unwraps Baileys WhatsApp protocol message edits (type 14 `MESSAGE_EDIT` and `messages.update` events) to extract the original message ID and edited body with `is_edit: true`.
     - Updates the persisted `Message` body, re-extracts meeting parameters, automatically updates the linked `Meeting` start/end times and title, reschedules confirmed alarms via `schedule_reminder(replace=True)`, and dispatches update notifications to native clients.
     - If an edit removes the meeting time, marks the event as `conflict` and flags `needs_review`. If the original had no meeting but the edit introduces one, detects and confirms the new meeting.
   - **Rigid Reschedule & Matching Constraints (B2)** (`dashboard/services.py`):
     - Expanded update keyword triggers (`rescheduled`, `postponed`, `moved`, `changed`, `updated`, `new time`, `instead`, `delayed`, `shifted`, `pushed back`, `brought forward`, `correction`, `adjusted`).
     - Enforced strict contextual identity: an explicit reschedule cannot match across different senders or different group chats unless an exact shared conference URL (`_meeting_links`) is present.
     - Title similarity threshold for text updates raised to `>= 0.80`; generic event tokens require matching within a 7-day window from the same sender/group.
     - Reschedule horizon bounded within 30 days and prohibits modifying past meetings that concluded over 4 hours ago.
     - User Manual Override Protection: if a meeting was manually customized in Cue (`is_edited == True`), incoming reschedules cannot overwrite it silently and are routed to inbox review as `conflict`.
     - Queues `MeetingNotification` on every reschedule to prompt immediate cross-device push synchronization.

5. **Native Release Links and Download Endpoints (Android v24 & Windows v0.2.10)**:
   - Configured `api_downloads` (`dashboard/views.py`) defaults and `dashboard/test_downloads.py` with versioned release links pinned to the uploaded GitLab commit:
     - Android: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/Cue-Android-v24.apk?inline=false` (`versionCode = 24`).
     - Windows Companion: `https://gitlab.com/jibrilolajuwon2006/cue-downloads/-/raw/6dfda8890839599a93daaf0dde286eaf9bae3a30/CueSetup-v0.2.10.exe?inline=false` (`version = "0.2.10"`).
   - Local artifact size and SHA-256 checks are recorded in the public downloads README; the Android signing certificate matches v23: `5ABB8301D2C1E5746B3129E8F34D9799ED74FEE280F4533AFFC70ACFED384B83`. GitLab accepted the pinned commit, and the deployed API now returns its URLs and versions. Direct anonymous delivery returned HTTP 429 to the build environment, so repeat public file download and hash verification when the rate limit clears. Device installation and alarm acceptance remain pending.
   - Minimum supported versions (`CUE_ANDROID_MIN_SUPPORTED_VERSION_CODE` and `CUE_WINDOWS_MIN_SUPPORTED_VERSION`) remain off (0 and empty string).



## Database efficiency update on 15 October 2026

The source now closes database connections when hosted cron and immediate WhatsApp notification threads finish. Cron uses a transaction-level PostgreSQL advisory lock on a separate short-lived connection, compatible with Neon transaction pooling. That lock connection holds one server transaction for the tick; delivery writes use their own transactions. A second process skips while the lock is held. Process interruption can still stop a tick, and HTTP 202 still means accepted work rather than completed delivery. Live pooled concurrency and interruption checks remain pending.

Native sync version checks fetch notification IDs and evaluate eligibility in SQL without transferring message bodies. The latest-200-notification and 60-alarm bounds remain. Repeat preparation runs once per hosted tick, ignores rounds younger than the minimum 30-minute repeat interval, and fetches only eligibility fields. Dispatch selects notifications with active recipients before applying its 100-item limit, so accounts without registered devices do not occupy that batch. Browser, Windows and Android polling intervals and alarm timing are unchanged.

Migration 0037 adds GmailScanReceipt, an account-scoped record of the Gmail message ID, detection-rule hash and successful scan time, without message content. Successfully scanned irrelevant emails are skipped on later automatic scans and Scan now. Changing effective trigger or ignore rules makes those IDs eligible again within the existing latest-100-message window. Accepted messages retain their existing deduplication. Failed ingestion creates no receipt. Clearing history retains receipts to avoid immediate replay; Reset all data clears the account owner's receipts, and deleting an email account cascades its receipts. This is not Gmail history pagination or a full-mailbox rescan feature.

Apply migration 0037 with the normal deployment migration step before running the new code. Rolling application code back may leave the additive receipt table in place; older code will resume repeated scanning. Stop workers before changing schema. Keep the stable encryption key and existing WhatsApp state. Do not reset production data to deploy this change.

The supplied 15 October dashboard showed 4.45 GB network transfer and 72.22 CU-hours. These are owner-supplied observations, not measurements made by the local test suite. The earlier 10 October monthly projection is superseded by this observation. Query counts identify repeated reads but do not establish their transferred bytes or reporting period. Local tests cannot establish production savings, supported account capacity or physical-device delivery. Minute-by-minute queries can keep a 0.25-CU compute active, using 6 CU-hours per day; reducing transferred data alone does not guarantee free-tier operation.

Validation on 15 October: 335 backend tests passed with isolated Django 5.2.18; 33 targeted tests passed after the final full-native-sync refinement, which loads message content only for twelve visible previews while retaining all eligible notification IDs. Tests use SQLite and mocked providers; PostgreSQL lock behavior is unit-tested with a mocked driver, not a live Neon concurrency test. The existing local environment reports Django 6.1, outside the declared dependency range, so do not infer the deployment version from that environment. Migration drift and Django system checks passed. Production deployment and measured savings remain pending.

## Gmail read permission required (20 October 2026)

Gmail linking now checks the granted scope in Google's server-side token response before reading the profile or saving credentials. Missing or declined gmail.readonly permission prevents linking and leaves any existing account unchanged. Cue explains that read permission is required and asks the user to retry Continue with Gmail and allow access. The web integration screen and native browser callback both explain this requirement. Google still controls consent; users can decline, but cannot complete a new Gmail link without read permission. Existing connections are not retroactively revalidated by this change.

Validation: 18 targeted backend tests passed, including accepted consent, missing/partial scopes, callback scope spoofing, unchanged existing accounts and native one-use attempts. Live Google consent and physical-device verification remain pending. No schema migration is required.

## Direct IMAP App Password integration and unverified OAuth notice

The Integrations page provides five provider tabs: Gmail (Google OAuth), Gmail (App Password), Outlook / 365, Yahoo Mail, and Custom IMAP. Google OAuth operates under an unverified test application status in Google Cloud Console; evaluators should proceed via Advanced -> Go to Cue (unsafe) and must have their email pre-registered as a Test User in the Console OAuth consent screen. The Gmail (App Password), Outlook / 365, Yahoo Mail, and Custom IMAP tabs connect inboxes directly via IMAP using provider-generated App Passwords without Google Cloud administrative approval, where the email provider and account permit IMAP App Password access. Each provider tab includes setup guidance and a password visibility toggle. No backend or schema change is required; the existing `email_auth_view` and `EmailAccount` model already support IMAP authentication. Deploy the updated frontend build to apply.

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

## Supervisor handover boundary

The root README now contains the self-contained local demonstration and submission instructions. It is sufficient as the main setup document alongside source and the required reports. Current source defaults advertise Android code 24 and Windows 0.2.10, with minimum versions off; dated release paragraphs above are historical records. There are 17 dashboard models and 37 numbered migrations. Keep the owner operations history private when preparing an assessor copy. A separate repository is optional, and existing hosted/native configurations are not a requirement for the independent local web demo.

Android v24 was built by GitHub Actions run 24 from `f626a280bc6948d8a4356e7597a5cbeeaeddefb6`; Windows 0.2.10 was built by run 16 from `7a3b37d7bc50f940232e39e5b9d8783b4a29e9d5`. Both were published in GitLab commit `6dfda8890839599a93daaf0dde286eaf9bae3a30`, which removed prior release binaries from the current repository tree while retaining them in Git history. Their local hashes and Android signing continuity were checked. Cue source defaults point to the pinned files, and the deployed API and `/download` page were checked. Anonymous GitLab binary retrieval was rate-limited (HTTP 429), so recheck actual file downloads. No device installation or alarm acceptance test is claimed.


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


## 11 November 2026 — Phone alert verification clarification

The owner confirmed phone-based alert tests in which the Cue alert was received and sounded. The earlier 10 November release note records the status as it was known then and is retained as history. Current defense and report materials now record the successful phone result. The phone model, OS, app version and exact test date were not supplied in this correction, so results for other builds, platforms and operating conditions must be evaluated separately.

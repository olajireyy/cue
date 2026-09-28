# WhatsApp on Render Free

Cue's Render image now uses a Node.js linked-device connection (Baileys) instead of a Python worker running Chromium for each user. QR and phone-code linking stay in the website. No laptop or paid WhatsApp provider is required.

## Why the old deployment failed

- Django, the Python WhatsApp worker, Playwright and Chromium all shared Render Free's 512 MB. Chromium's 160 MB JavaScript heap flag did not cap its total memory. Memory exhaustion is consistent with the reported memory limit and 502s; the pasted access logs alone do not prove an OOM kill.
- “Successfully connected to WhatsApp Web” only meant that page navigation finished. It did not mean a QR was generated or the account was authenticated.
- Browser startup and pairing could exceed heartbeat deadlines. Unused login browsers and retry loops could retain resources indefinitely.
- Browser profile backups called Django's synchronous ORM on Playwright's event-loop thread and retried failed compression/encryption every second.

## Apply to your existing Render service

Push these changes to the repository/branch your existing service deploys from. In **Render → service → Environment**, set:

```text
CUE_WHATSAPP_TRANSPORT=socket
CUE_WHATSAPP_BROWSER_ENABLED=0
CUE_WHATSAPP_MAX_SESSIONS=5
CUE_WHATSAPP_LOG_STDOUT=1
CUE_ALLOWED_HOSTS=.onrender.com,127.0.0.1
```

If you use a custom domain, retain it in `CUE_ALLOWED_HOSTS`. Remove `CUE_CHROMIUM_PATH`; the new image has no Chromium. Keep the existing `DATABASE_URL`, `CUE_SECRET_KEY`, and `CUE_CREDENTIAL_KEY` unchanged. The credential key is required to decrypt saved WhatsApp state. Do not paste secrets into chat or commit them.

Deploy with `Dockerfile.render` and `start_render.sh`. Render runs migration 0021 automatically. No extra Render worker service is needed. Updating `render.yaml` alone does not necessarily update a manually created service's environment.

After deployment, open **Integrations → Generate QR**, then scan using **WhatsApp → Linked devices → Link a device**. Existing Chromium sessions cannot be converted into socket sessions: link once again. Remove any old unused Cue linked device from the phone.

Verify a `[WHATSAPP SOCKET] ... status=connected` log, then receive a new meeting message and check Inbox. Restart the Render service once to check encrypted session restoration. The service logs memory RSS after authentication; compare that with Render's total memory graph under real traffic. A local library-load check is not a production memory benchmark.

## Persistence and resource limits

Linked-device credentials and signal keys are encrypted in PostgreSQL. The Node worker calls a loopback endpoint using a rotating token unique to its user. The database is also used to discover saved sessions when Render restarts; local files are not required for restoration. Messages go through the existing per-user ingestion/deduplication logic. The worker does not send chat messages, download media, or sync chat history.

The deployment configuration uses `CUE_WHATSAPP_MAX_SESSIONS=5` for a temporary five-worker test. This is a server-wide cap, not a per-user limit, and unfinished linking attempts also occupy slots. Five is a test setting, not a measured safe capacity. Existing Render services must explicitly change their environment value from `2` to `5` and redeploy. The existing deployed code already supports a positive cap of five.

In this code version, `0` removes the socket account cap. Removing or raising the cap does not increase host memory: each simultaneous account still starts a Node worker. High concurrency can exhaust the free instance and cause restarts or 502s. No unlimited-capacity guarantee is implied. Login screens close after three minutes and network reconnection attempts are bounded. The legacy Chromium transport remains capped at at least one slot even when this value is zero.

## Database transfer usage

Session saves now use an atomic upsert without reading back the previous encrypted blob. The socket worker skips unchanged snapshots and combines queued saves of identical state; each changed snapshot is still durably saved before its caller completes, and failed writes remain retryable. Legacy browser backups check only their digest and skip unchanged archives. Existing saved sessions remain compatible; no data deletion or migration is required.

This reduces unnecessary database egress and repeated writes. Changed socket state is still saved as a complete encrypted snapshot, so this is not a guarantee of unlimited free-tier capacity. Compare Neon's network-transfer growth after deployment under similar activity; historical transfer counters do not reset when records are deleted. Do not delete users or sessions to try to reset usage.

## Staying online without a laptop

Render Free sleeps after 15 minutes without incoming requests. Its browser-free socket connection does not itself count as incoming HTTP traffic. While Render sleeps, Cue cannot process messages or run alarms.

The existing `/api/internal/cron/tick/` endpoint can be called every minute by an online scheduler such as cron-job.org for email scans and notification delivery. Configure an HTTPS **POST** to your deployed URL and an `Authorization: Bearer <CUE_CRON_TOKEN>` header in the scheduler. Do not put the token in the URL. These requests also count as inbound traffic while the scheduler is operating. No personal computer is involved.

The endpoint responds immediately after queuing one tick, so cron-job.org's 30-second request limit does not interrupt slow inbox connections. A second tick cannot overlap a running one. Alarm delivery is attempted every minute; inbox scans default to once every five minutes to reduce database and provider traffic. `CUE_EMAIL_SCAN_INTERVAL_SECONDS` can change the interval, with a minimum of 60 seconds. Background completion and failures are recorded in Render logs as `Cron tick complete` or `Cron tick failed`.

Free hosting and a free scheduler still have quotas and interruptions; they do not guarantee uninterrupted operation. Do not advertise guaranteed 24/7 delivery from this setup. Baileys is an unofficial WhatsApp client and can need updates when WhatsApp changes its protocol. A real phone-linking and message-receipt test is required before sharing this as a verified service.

References: [Render Free limits](https://render.com/docs/free), [Render compute limits](https://render.com/docs/compute-plans), [Baileys](https://github.com/WhiskeySockets/Baileys).

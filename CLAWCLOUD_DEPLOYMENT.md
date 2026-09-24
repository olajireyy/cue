# Deploy Cue on ClawCloud Run

This configuration keeps the initial production beta within ClawCloud's recurring GitHub credit. One fixed container runs the Django and React web app, Cue worker, and WhatsApp Chromium. SQLite, WhatsApp sessions, and Web Push keys live on a persistent volume.

## Account

1. Sign in to ClawCloud Run with a GitHub account older than 180 days.
2. Confirm the dashboard lists the recurring $5 Gift Credit.
3. Select the free availability zone nearest the intended users.

## Container registry

Build Cue's Docker image and push it to a private Docker Hub or GitHub Container Registry repository. Configure the image and registry credentials in App Launchpad.

## App Launchpad settings

- Name: `cue`
- Usage: Fixed
- Replicas: `1`
- CPU: `0.5`
- Memory: `1 GiB`
- Container port: `8000`
- Public access: enabled
- Start command: `sh`
- Arguments: `/app/start_clawcloud.sh`
- Persistent storage: `2 GiB` mounted at `/data`

Set these environment variables:

```text
CUE_DEBUG=0
CUE_SECRET_KEY=<long random value>
CUE_CREDENTIAL_KEY=<different long random value; keep it stable>
CUE_ALLOWED_HOSTS=*
CUE_SERVE_FRONTEND=1
CUE_DATA_DIR=/data
CUE_CHROMIUM_PATH=/usr/bin/chromium
CUE_SECURE_SSL_REDIRECT=1
CUE_VAPID_SUBJECT=mailto:<your email>
PORT=8000
```

After ClawCloud assigns the public address, replace `CUE_ALLOWED_HOSTS=*` with its hostname and add:

```text
CUE_FRONTEND_URL=https://<assigned hostname>
CUE_CSRF_TRUSTED_ORIGINS=https://<assigned hostname>
CUE_CORS_ALLOWED_ORIGINS=https://<assigned hostname>,capacitor://localhost,https://localhost
```

## Verification

1. Open `/api/health/` and confirm `{"status":"ok","service":"cue","database":"up"}`.
2. Register the first Cue user.
3. Connect WhatsApp and confirm the session remains connected after an app restart.
4. Enable browser notifications and test a two-minute alarm with the site closed.
5. Sign in to ClawCloud at least once every 30 days so free resources remain active.

## If the assigned domain does not load

1. Confirm the App Launchpad workload is `Running` and has exactly one replica.
2. Open its container logs. Cue must reach the Gunicorn line without a traceback. A missing `CUE_SECRET_KEY` or `CUE_CREDENTIAL_KEY` stops startup intentionally.
3. Confirm Public Access targets container port `8000`, `PORT=8000`, the start command is `sh`, and the argument is `/app/start_clawcloud.sh`.
4. Keep `CUE_ALLOWED_HOSTS=*` until the first successful health check. Then replace it with only the hostname, without `https://` or a trailing path.
5. Request `https://<assigned hostname>/api/health/` directly:
   - `200` with `database: up` means the container and database are ready.
   - `503` with `database: down` means the persistent database cannot be opened.
   - `400 Bad Request` usually means the hostname is missing from `CUE_ALLOWED_HOSTS`.
   - `502` or `503` from ClawCloud usually means the process is not listening on port `8000`; inspect the startup traceback.
6. After changing variables, redeploy or restart the workload so the container receives the new environment.

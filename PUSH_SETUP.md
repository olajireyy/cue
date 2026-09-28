# Phone push notifications on Render

Cue uses standard Web Push. The existing online scheduler delivers due reminders through `POST /api/internal/cron/tick/`; no laptop or separate worker is required. Each phone must enable notifications once.

## Set stable keys once

Run `venv\Scripts\python.exe manage.py cue_push_keys` locally. This creates the ignored file `.cue-secrets/render-push.env` without printing secrets. Copy its two values into your existing Render service's Environment settings:

- `CUE_VAPID_PRIVATE_KEY`: the generated private key (keep secret).
- `CUE_VAPID_PUBLIC_KEY`: the matching public key.
- `CUE_VAPID_SUBJECT`: `mailto:you@example.com`, replacing the address with your real contact email.

Keep these values unchanged across deployments. Do not commit the generated file or share it. The command refuses to overwrite it. If you already have production VAPID keys, retain those instead of generating replacements. Production will report push as unavailable until both keys are set; it no longer generates temporary keys on Render's ephemeral filesystem.

Save the environment and deploy the code. Editing `render.yaml` alone does not update a manually created service. If users enabled push with older temporary keys, open Settings and enable push again; Cue removes subscriptions tied to an old key before resubscribing.

## Verify delivery

1. Confirm your online scheduler still runs every minute against `https://YOUR-CUE-HOST/api/internal/cron/tick/`, using POST and `Authorization: Bearer <CUE_CRON_TOKEN>`. Successful executions return HTTP 200 and delivery counts. Keep the token out of URLs and public logs.
2. Open the HTTPS site on a phone. In **Settings → Background push reminders**, select **Enable push**, then accept the device prompt.
3. Select **Test notification**. This sends through the real server/push-service path to that device only. “Test sent” means the push service accepted it; check the phone's notification tray to confirm display.
4. Create and confirm a meeting with a reminder a few minutes ahead, close Cue's tab, and check that the reminder arrives after a scheduler tick. Tap it to open Schedule; check snooze/dismiss as well.
5. Redeploy Render, then repeat a test without enabling push again. Stable keys and database subscriptions should survive the deployment.

On iPhone/iPad, add Cue to the Home Screen, launch it from its icon, and then enable notifications (iOS/iPadOS 16.4+). See [Apple's Web Push guidance](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/). Android users can enable push in a supporting browser such as Chrome. Permission is per device; enabling it on a laptop does not enable a phone. Signing out removes this device's subscription.

The scheduler's minute interval, host availability, connectivity, and device notification settings affect delivery time. System notifications use the phone's notification sound/settings rather than Cue's in-page alarm chime. Browser or OS restrictions can delay delivery; this is not an exact-time alarm guarantee.

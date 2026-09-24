# Cue production plan

## Product flow now implemented

1. Cue ingests WhatsApp and email messages and records the source evidence.
2. The detector creates a pending Inbox item, merges a duplicate, or updates an existing event.
3. Pending events notify the user with **Approve & set alarm** and **Review** actions.
4. Auto Alarm confirms eligible future events, creates the reminder, and notifies the user that the alarm was set.
5. Confirmed events appear in Schedule and remain editable, dismissible, and searchable.
6. Due alarms support sound choice, repeat chime, snooze, dismiss, and opening the related event.
7. First run onboarding explains the flow, shows connection state, and requests notification permission from a user action.

## Alarm behavior by platform

| Platform and state | Behavior |
|---|---|
| Web app open | Cue shows the full screen alarm overlay and loops the selected alarm sound until snooze or dismiss. |
| Browser closed | Web Push shows a persistent system notification with snooze and dismiss actions. Browser and operating system notification permission is required. |
| Windows helper running | The Cue worker opens a topmost desktop alarm window and loops the sound until snooze or dismiss. |
| Android app open or closed | Known alarms are scheduled locally with a 24-second alarm track. Server fallback uses a high priority data push, an alarm notification channel, snooze and dismiss actions, and a full screen intent where Android allows alarm access. The sound loops while the full screen Cue alarm is active. |
| iPhone app open or closed | Known alarms use a 24-second custom sound and server fallback uses a time sensitive APNs notification. Approve, review, snooze, dismiss, and deep links are registered. iOS does not allow indefinite background audio or a forced full screen window over another app. Critical Alerts require a separate Apple entitlement. |

Force stopping an app disables its background delivery until the user opens it again. Device Focus, battery, notification, exact alarm, and full screen alarm settings can also reduce prominence.

## Go live sequence

1. Provision the web domain, API domain, managed PostgreSQL database, HTTPS, and automated database backups.
2. Copy `.env.production.example` into the deployment secret manager and replace every example value.
3. Generate production VAPID keys for browser push.
4. Create the Firebase project, add `google-services.json` to the Android app, and provide the server service account through `GOOGLE_APPLICATION_CREDENTIALS`.
5. Create the APNs key, enable Push Notifications and Time Sensitive Notifications for the iOS App ID, and provide the APNs environment values.
6. Run `python manage.py migrate` and `python manage.py collectstatic --noinput`.
7. Deploy the `web` and `worker` processes from the `Procfile`. Both must remain running; the worker performs scans and background notification delivery.
8. Build and sign Android from `frontend/android` and iOS from `frontend/ios`, then complete physical device acceptance checks.
9. Publish privacy policy, terms, support contact, data deletion instructions, and store privacy disclosures before App Store and Play Store submission.

## Acceptance checks before public launch

- Detect one future meeting from WhatsApp and one from email.
- Approve an Inbox notification and verify that the alarm appears in Schedule.
- Enable Auto Alarm and verify the “Alarm set automatically” notification.
- Receive, snooze, dismiss, and open an alarm with the web app closed.
- Repeat the same checks on a physical Android phone and iPhone.
- Verify Android exact alarm and full screen alarm access after install.
- Verify behavior while the phone is locked, in Focus/Do Not Disturb, offline, and after reboot.
- Verify duplicate, reschedule, expired event, bad credentials, and revoked notification permission flows.
- Restore a production database backup in a separate environment.

## Work that requires production accounts or policy approval

- Firebase and APNs live credentials and physical device delivery.
- Android release signing and Play Console review.
- iOS signing, TestFlight, and App Store review.
- Apple Critical Alerts entitlement if Cue should sound through Silent Mode or Focus.
- Production monitoring, error reporting, uptime alerts, and a support workflow.

## Recommended post-launch additions

1. Google Calendar, Outlook Calendar, and Apple Calendar sync.
2. Travel time and location based leave alerts.
3. Shared household or team reminders with an audit trail.
4. A delivery health screen that shows the last successful scan and notification for each device.
5. Account export, retention controls, and scheduled deletion.

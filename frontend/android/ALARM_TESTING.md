# Android device alarm verification

This implementation adds native local scheduling, a ringing screen and durable offline actions. It requires a newly built APK. Browser/PWA notifications do not gain this native screen. A source implementation is not a verified Android release.

Validation on 6 October 2026: the frontend production build, 20 frontend tests and 13 focused backend tests passed. The local Android compile attempt was stopped during the slow Gradle distribution download; no Android SDK was found at the standard local locations. Java compilation, instrumentation execution and physical-device acceptance remain pending.

## Build

Use JDK 21, Android SDK platform 36 and the repository's Gradle wrapper. From the repository root:

```powershell
$env:VITE_CUE_API_ORIGIN = 'https://cue-nb8t.onrender.com'
npm --prefix frontend ci
npm --prefix frontend run native:sync
.\frontend\android\gradlew.bat -p frontend/android assembleDebug :app:compileDebugAndroidTestJavaWithJavac
```

The application APK is `app/build/outputs/apk/debug/app-debug.apk` beneath this directory. The manual GitHub Android workflow also builds it and compiles the instrumentation-test source. On 9 October, packaging the test APK separately hit duplicate Kotlin runtime classes in the existing plugin dependency graph; compilation of the app and test source succeeded. Do not report instrumentation tests as run from this workflow. Supply Firebase configuration for the remote fallback; synchronized local alarms do not need FCM at their due time. Deploy the backend action endpoint before testing reconnect synchronization.

Run `connectedDebugAndroidTest` only against a dedicated emulator/test installation. `CueAlarmStoreTest` clears its native schedule and outbox before and after each test. It checks stale/repeated broadcasts, durable snooze, action replay protection, and account isolation. It does not measure physical lock-screen presentation or vendor battery restrictions.

## Device acceptance

Record Android version, phone model, APK source commit, notification/exact/full-screen permissions, expected ring time and actual behavior. Use a test account and fictional event data.

1. Enable device alarms and the available precise-timing and lock-screen permissions. Approve a reminder several minutes ahead, allow sync, and close the activity. Confirm that the native screen or permitted heads-up notification appears with sound and working actions.
2. Repeat while locked and offline. Snooze without internet, verify a second ring at the local snooze time, then dismiss. Reopen online; confirm the original actions reconcile without another ring or a second snooze extension.
3. Edit, cancel and delete reminders while online. Wait for synchronization and verify the previous schedule does not fire. Repeat with the phone offline to demonstrate the explicit limitation: remote changes cannot reach an offline saved schedule until sync.
4. Schedule a future alarm, reboot, unlock once, and verify restoration. Alarms whose time passed during shutdown are not replayed by the boot receiver. Force-stop is a separate unsupported-until-reopened state, not the same as closing the activity.
5. Deny exact or full-screen permission individually. Verify truthful degraded behavior and recovery after granting permission. Android may show a heads-up notification instead of taking over the screen while the device is in use.
6. Allow both local delivery and remote FCM. Verify one ringing instance, and repeat with delayed push delivery after snooze/dismiss. Test two simultaneous events: handling one must expose the next.
7. Log out, then sign in to a different account. The previous account's saved alarms and queued actions must not ring or modify the new account. Test logout without a registered FCM token as well.
8. Verify sound-disabled and repeat-disabled preferences, rotation, large text, notification actions and one-minute ring cutoff and two automatic retries. Check that snooze/dismiss closes the native screen and stops sound.

The app does not request general draw-over-other-apps access. It uses Android alarm and notification APIs with user-granted permissions. [Full-screen intent restrictions](https://developer.android.com/about/versions/14/behavior-changes-14), [foreground service types and boot restrictions](https://developer.android.com/develop/background-work/services/fgs/service-types).


## Follow-up acceptance after alarm state changes

Deploy migration 0025 first. Verify explicit Snoozed, Dismissed and Missed labels on two signed-in devices. Dismiss on the phone without reopening the app and verify an online laptop stops its active alarm; repeat with the phone offline and reconnect. Test an expired session separately. While ringing, snapshot checks occur every 15 seconds; Firebase invalidations are best-effort. Disconnected devices cannot receive immediate changes.

Let one alarm go unanswered through its initial ring plus two automatic snoozes, then confirm Missed with no fourth ring. Check icon accessibility labels, Details behind the lock screen, status/navigation-bar spacing and large text. Record actual lateness and exact/full-screen permissions. Verify the last loaded schedule remains readable offline, its banner is visible, and logging out removes the saved account data.

## Redesigned screen and schedule acceptance

Install a rebuilt APK for the new dark event card, clock, saved details and circular icon controls. Check 200% font size, a small phone, rotation, status-bar contrast and TalkBack labels. Details must request unlock before opening the event. With another app open, check the ongoing heads-up alarm and expanded event text under allowed and denied full-screen permissions. Do not expect a general floating overlay: no draw-over-other-apps permission is requested. Confirm one-minute timeout still removes the ringing notification and schedules the next permitted retry.

Snooze an event whose start has passed: dashboard should say Snoozed with the revised time and it should remain Active. Dismiss it: it should move to Completed. Repeat after loading more than 50 older events. Verify that a transient startup connection error does not flash the offline banner, while a sustained offline state shows it after five seconds.

## Notification action and preference acceptance

For the next Android sound build, set the notification sound length to three seconds with Cue classic, then ten seconds with Rapid pulse. Trigger a real ordinary scheduled reminder in each case; measure the sound, confirm no full-screen alarm or snooze, and confirm the main alarm remains scheduled. Repeat with a custom sound, zero-second silence, and an individual event's duration override. Reopen Cue online after upgrading so the new cached WAVs and Android notification channels are prepared. Existing Android code 17 does not contain the PCM duration fix. A successful APK build alone is not physical audio acceptance.

Deploy migration 0026, rebuild the APK and let the signed-in app sync. Approve a fictional detection with Cue closed: verify that no activity opens and that the alarm rings at the saved time. Repeat Approve to verify no duplicate alarm. Dismiss and replay an old Approve to verify no resurrection. With no connection, the notification must remain retryable and no success may be claimed. Review must open that event's details; an incomplete detection must offer Review and Dismiss. Test an event outside the first 50 rows.

Fail delivery to one test device while another succeeds: the successful phone must not ring for the same detection every cron tick. Handle the item on another connected device and verify cleanup after synchronization. Test notification sound separately from alarm sound, preview all three new tones, set default snooze to one minute, override another alarm to three minutes, and reset it to inherit. Verify repeat/full-screen overrides and the existing ring cutoff. Check Details on the ringing notification.


## Reminder notifications and queued approvals

- After migration 0028 and installing this APK, open Cue to refresh the device schedule. Trigger a cadence reminder: expect one notification chime, Details, no snooze and no full-screen alarm activity. Dismiss it and verify the event's main alarm remains active on the phone and server. Then verify the main alarm still rings persistently at its own time.
- Approve with delayed/lost connectivity. Expect a queued action, then one confirmed event after recovery, without a false failure message or duplicate alarm schedule. Test expired login and reopening Cue to finish a queued action. Test logout/account switch clears the old outbox.
- Revoke each permission separately: only the first missing permission should appear as a banner. Grant it, return to Cue, and verify the next missing permission appears. Dismiss a banner and verify it stays hidden that day.
- Device evidence is pending: record APK commit, Android version, lock state, network transitions and observed delivery times.

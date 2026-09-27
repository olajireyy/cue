# Cue on iOS and Android

The `ios/` and `android/` projects package the React app with Capacitor. They schedule upcoming Cue alarms as local device notifications when the app can reach the Cue API. The web app remains installable as a PWA and uses Web Push when the tab is closed.

On Windows, `run_app.bat` also starts the local alarm worker. While that launcher remains running, due alarms can open a topmost desktop window and play the selected WAV chime even if the browser tab is closed.

## Backend connection

Native devices need a reachable HTTPS Cue backend. Set `VITE_CUE_API_ORIGIN` to its origin before building, for example `https://cue.onrender.com`. The production scheduler calls the protected cron endpoint every minute so newly detected alarms and browser push notifications continue to be processed. For cross-site native WebView sessions, set `CUE_NATIVE_SESSION_COOKIES=1` on the HTTPS backend and verify sign-in on physical devices.

```
cd frontend
npm install
npm run native:sync
```

Open the generated project with `npm run native:android` in Android Studio or `npm run native:ios` in Xcode on a Mac. Android command-line builds require JDK 21 through `JAVA_HOME`. Grant device notification permission in Cue Settings. On Android, enable precise alarm timing and full screen alarm access when the system offers it. Notification sounds are bundled for Cue, Soft, and Urgent; the selected sound is applied when future device alarms are synchronized.

Native notifications are scheduled when Cue opens, returns to the foreground, or its alarm list changes. Up to 60 upcoming alarms are retained on each device. The remote delivery path below covers alarms that were discovered after the app last synchronized, once provider credentials are configured.

## Remote native delivery

The Cue scheduler sends a remote alert for an alarm that was not already scheduled on a registered phone. Render uses the authenticated `/api/internal/cron/tick/` endpoint; a server with background-process support can run `python manage.py cue_worker` instead. Cue sends Android tokens through Firebase Cloud Messaging and iOS tokens directly through APNs. No push provider credentials are stored in this repository.

For Android, register `app.cue.reminders` in a Firebase project and place its `google-services.json` at `frontend/android/app/google-services.json`. Configure the backend with a Firebase service account through `GOOGLE_APPLICATION_CREDENTIALS` and enable the FCM HTTP v1 API. Grant notifications in Cue Settings. The Capacitor plugin registers the token; Cue's messaging service renders meeting actions and full screen alarm intents from high priority data messages.

For iOS, enable the Push Notifications capability for the App target in Xcode with a valid Apple Developer signing team. Set these backend environment variables: `CUE_APNS_KEY_PATH` (path to the private `.p8` key), `CUE_APNS_KEY_ID`, `CUE_APNS_TEAM_ID`, and `CUE_APNS_BUNDLE_ID` (defaults to `app.cue.reminders`). Set `CUE_APNS_SANDBOX=1` for development builds; omit it for production. The iOS plugin supplies an APNs token directly, so Firebase is not required for iOS.

Install the backend packages from `requirements.txt` and run migrations. Keep the APNs key and Firebase service account outside the repository. Remote notifications use the operating system's presentation rules. Credential setup and delivery must be tested on physical devices before relying on this path.

## Platform behavior

The in-app alarm view fills Cue while the app is open. When it is closed, the operating system presents a notification. Android may show a persistent heads-up alert while the device is unlocked; a locked device can use a full-screen intent only when the app qualifies and the permission is granted. iOS notification presentation and sound follow the user's system settings. Critical alerts that bypass mute or Focus require a separate Apple entitlement. Cue does not claim to override those system controls.

Device builds and notification delivery still need validation on physical Android and iOS devices. This Windows workspace can generate both projects but cannot run Xcode.

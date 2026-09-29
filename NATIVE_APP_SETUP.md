# Cue native app setup

The Android APK can schedule alarms on the device and request Android's exact-alarm and full-screen-alarm permissions. The web app installed from Chrome remains a PWA and cannot request those native permissions.

## Android APK without paid hosting

1. Create a Firebase project on the free Spark plan.
2. Add an Android app with package ID `app.cue.reminders` and download `google-services.json`.
3. In the GitHub repository, open **Settings → Secrets and variables → Actions** and add a secret named `GOOGLE_SERVICES_JSON_BASE64`. On Windows PowerShell, create its value with:

   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes('C:\path\to\google-services.json'))
   ```

4. In Firebase, create a service-account private key. Paste the complete one-line JSON into Render as `CUE_FIREBASE_SERVICE_ACCOUNT_JSON`, then redeploy. Keep this JSON private.
5. In GitHub, open **Actions → Build Android APK → Run workflow**. Download the `cue-android-debug-apk` artifact when it finishes.
6. Transfer `app-debug.apk` to the Android phone and allow installation from that browser or file manager when Android asks.
7. In Cue Settings, enable **Device alarms**, **Precise timing**, and **Lock-screen alarms**. Also allow Cue notifications and alert banners in Android Settings.

The debug APK is suitable for testing and sharing with a few testers. A public Play Store release should use a protected release signing key and a release build.

## iPhone

An APK cannot run on iPhone. The iOS project must be built and signed using Xcode on a Mac. A free Apple Personal Team can install it on your own devices, but its provisioning expires after seven days and must be renewed. TestFlight and App Store distribution require Apple Developer Program membership.

On iOS and iPadOS 26, Cue can use AlarmKit for system alarms that appear on the Lock Screen and break through silent mode after the user authorizes alarms. Cue's current iOS wrapper still needs the AlarmKit native bridge before it can provide that experience. Older iOS versions can use time-sensitive notifications; bypassing silent mode requires Apple's separately approved Critical Alerts entitlement.

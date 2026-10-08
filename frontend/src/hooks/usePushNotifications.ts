import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import { pushStep, pushFailureMessage, pushPermissionHelp } from '../services/pushSetup';

export type PushStatus = 'loading' | 'unsupported' | 'available' | 'enabled' | 'denied' | 'error';
export type PushEnableResult = { enabled: boolean; message?: string };

function applicationServerKey(value: string) {
  const padded = value + '='.repeat((4 - value.length % 4) % 4);
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'));
  const key = Uint8Array.from(raw, (character) => character.charCodeAt(0));
  if (key.length !== 65 || key[0] !== 4) {
    throw new Error('The server push public key is invalid. Check CUE_VAPID_PUBLIC_KEY in Render.');
  }
  return key;
}

function browserSupportsPush() {
  return window.isSecureContext && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

function matchesKey(subscription: PushSubscription, publicKey: string) {
  const current = subscription.options.applicationServerKey;
  if (!current) return false;
  const expected = applicationServerKey(publicKey);
  const actual = new Uint8Array(current);
  return actual.length === expected.length && actual.every((value, index) => value === expected[index]);
}

export function usePushNotifications() {
  const desktopApp = /CueDesktop\//.test(navigator.userAgent);
  const [status, setStatus] = useState<PushStatus>('loading');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const isAppleMobile = /iPad|iPhone|iPod/.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const needsInstall = isAppleMobile && !window.matchMedia('(display-mode: standalone)').matches
    && !(navigator as Navigator & { standalone?: boolean }).standalone;

  const getRegistration = useCallback(async () => {
    const registration = await pushStep(navigator.serviceWorker.register('/sw.js', {
      scope: '/', updateViaCache: 'none',
    }), 'Notification worker registration');
    // Wait for this registration to activate rather than waiting indefinitely
    // on navigator.serviceWorker.ready.
    const deadline = Date.now() + 15_000;
    while (!registration.active && Date.now() < deadline) {
      await new Promise((resolve) => window.setTimeout(resolve, 100));
    }
    if (!registration.active) throw new Error('Notification worker did not become active. Reload Cue and retry.');
    return registration;
  }, []);

  const subscribe = useCallback(async (publicKey: string) => {
    const options: PushSubscriptionOptionsInit = {
      userVisibleOnly: true,
      applicationServerKey: applicationServerKey(publicKey),
    };
    const registration = await getRegistration();
    // Do not unregister the worker on provider errors: that also disrupts
    // working subscriptions and cannot repair browser-level push settings.
    return pushStep(registration.pushManager.subscribe(options), 'Push registration');
  }, [getRegistration]);

  useEffect(() => {
    let active = true;
    const inspect = async () => {
      if (desktopApp) {
        if (active) {
          setStatus('unsupported');
          setMessage('Cue for Windows uses its own tray alerts and saved alarms. Browser push is unavailable inside the desktop app. Open Cue in a browser to enable browser push there.');
        }
        return;
      }
      if (!browserSupportsPush() || needsInstall) {
        if (active) {
          setStatus('unsupported');
          setMessage(needsInstall ? 'On iPhone or iPad, add Cue to your Home Screen, open it from its icon, then enable push. Requires iOS 16.4 or later.'
            : !window.isSecureContext ? 'Open Cue using its HTTPS address to enable notifications.'
              : 'Background notifications are unavailable in this browser or browsing mode. You can still use Cue and receive in-app reminders while it is open.');
        }
        return;
      }
      if (Notification.permission === 'denied') {
        if (active) {
          setStatus('denied');
          setMessage('Notifications are blocked for Cue. Allow them in your browser’s site settings, then try again.');
        }
        return;
      }
      try {
        const config = await pushStep(api.getPushConfig(), 'Loading notification configuration');
        if (!config.supported || !config.public_key) throw new Error('Push notifications are not configured on the server yet.');
        const registration = await getRegistration();
        let subscription = await pushStep(registration.pushManager.getSubscription(), 'Checking browser subscription');
        if (subscription && !matchesKey(subscription, config.public_key)) {
          await pushStep(api.removePushSubscription(subscription.endpoint), 'Removing saved subscription');
          await pushStep(subscription.unsubscribe(), 'Removing browser subscription');
          subscription = null;
        }
        if (subscription) {
          await pushStep(api.savePushSubscription(subscription.toJSON()), 'Saving notification subscription');
          localStorage.setItem('cue_push_enabled', 'true');
        }
        else localStorage.removeItem('cue_push_enabled');
        if (active) setStatus(subscription ? 'enabled' : 'available');
      } catch (error) {
        localStorage.removeItem('cue_push_enabled');
        if (active) {
          setStatus('error');
          setMessage(pushFailureMessage(error));
        }
      }
    };
    void inspect();
    return () => { active = false; };
  }, [desktopApp, getRegistration, needsInstall]);

  const enable = useCallback(async () => {
    if (desktopApp) {
      const message = 'Cue for Windows uses tray alerts and saved alarms. Open Cue in a browser to enable browser push there.';
      setStatus('unsupported');
      setMessage(message);
      return { enabled: false, message };
    }
    if (!browserSupportsPush() || needsInstall) {
      setStatus('unsupported');
      const message = !window.isSecureContext ? 'Open Cue using its HTTPS address to enable notifications.'
        : needsInstall ? 'Add Cue to your Home Screen and open it from its icon before enabling background notifications.'
          : 'Background notifications are unavailable in this browser or browsing mode. In-app reminders remain available while Cue is open.';
      setMessage(message);
      return { enabled: false, message };
    }
    setBusy(true);
    setMessage('');
    try {
      setMessage('Allow notifications if your browser asks.');
      const permission = Notification.permission === 'default'
        ? await pushStep(Notification.requestPermission(), 'Waiting for notification permission', 30_000)
        : Notification.permission;
      if (permission !== 'granted') {
        setStatus(permission === 'denied' ? 'denied' : 'available');
        const message = permission === 'denied'
          ? 'Notifications are blocked for Cue. Allow them in your browser’s site settings, then try again.'
          : pushPermissionHelp();
        setMessage(message);
        return {
          enabled: false,
          message,
        };
      }
      setMessage('Setting up background notifications…');
      const config = await pushStep(api.getPushConfig(), 'Loading notification configuration');
      if (!config.supported || !config.public_key) throw new Error('Push notifications are not configured on the server yet.');
      const registration = await getRegistration();
      let existing = await pushStep(registration.pushManager.getSubscription(), 'Checking browser subscription');
      if (existing && !matchesKey(existing, config.public_key)) {
        await pushStep(api.removePushSubscription(existing.endpoint), 'Removing saved subscription');
        await pushStep(existing.unsubscribe(), 'Removing browser subscription');
        existing = null;
      }
      const subscription = existing || await subscribe(config.public_key);
      await pushStep(api.savePushSubscription(subscription.toJSON()), 'Saving notification subscription');
      localStorage.setItem('cue_push_enabled', 'true');
      setStatus('enabled');
      setMessage('');
      return { enabled: true };
    } catch (error) {
      setStatus('error');
      const message = pushFailureMessage(error);
      setMessage(message);
      return { enabled: false, message };
    } finally {
      setBusy(false);
    }
  }, [desktopApp, getRegistration, subscribe, needsInstall]);

  const disable = useCallback(async () => {
    if (!browserSupportsPush()) return;
    setBusy(true);
    try {
      const registration = await getRegistration();
      const subscription = await pushStep(registration.pushManager.getSubscription(), 'Checking browser subscription');
      if (subscription) {
        await pushStep(api.removePushSubscription(subscription.endpoint), 'Removing saved subscription');
        await pushStep(subscription.unsubscribe(), 'Removing browser subscription');
      }
      localStorage.removeItem('cue_push_enabled');
      setStatus('available');
      setMessage('');
    } finally {
      setBusy(false);
    }
  }, [getRegistration]);

  const test = useCallback(async () => {
    setBusy(true);
    try {
      const registration = await getRegistration();
      const subscription = await pushStep(registration.pushManager.getSubscription(), 'Checking browser subscription');
      if (!subscription) throw new Error('Enable push on this device first.');
      await pushStep(api.testPush(subscription.endpoint), 'Sending test notification');
    } finally {
      setBusy(false);
    }
  }, [getRegistration]);

  return { status, busy, message, needsInstall, desktopApp, enable, disable, test };
}

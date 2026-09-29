import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';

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
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

function matchesKey(subscription: PushSubscription, publicKey: string) {
  const current = subscription.options.applicationServerKey;
  if (!current) return false;
  const expected = applicationServerKey(publicKey);
  const actual = new Uint8Array(current);
  return actual.length === expected.length && actual.every((value, index) => value === expected[index]);
}

export function usePushNotifications() {
  const [status, setStatus] = useState<PushStatus>('loading');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const isAppleMobile = /iPad|iPhone|iPod/.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const needsInstall = isAppleMobile && !window.matchMedia('(display-mode: standalone)').matches
    && !(navigator as Navigator & { standalone?: boolean }).standalone;

  const getRegistration = useCallback(async () => {
    const registration = await navigator.serviceWorker.register('/sw.js', {
      scope: '/', updateViaCache: 'none',
    });
    // navigator.serviceWorker.ready can briefly resolve to the registration
    // that was just unregistered. Wait on the newly returned registration.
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
    let registration = await getRegistration();
    try {
      return await registration.pushManager.subscribe(options);
    } catch (error) {
      // Chromium can retain broken push-provider state after a key change or
      // interrupted registration. Rebuild this origin's worker once before
      // surfacing the provider error to the user.
      if (!(error instanceof Error) || !/push service error/i.test(error.message)) throw error;
      const stale = await registration.pushManager.getSubscription();
      await stale?.unsubscribe().catch(() => false);
      await registration.unregister();
      await new Promise((resolve) => window.setTimeout(resolve, 500));
      registration = await getRegistration();
      return registration.pushManager.subscribe(options);
    }
  }, [getRegistration]);

  useEffect(() => {
    let active = true;
    const inspect = async () => {
      if (!browserSupportsPush() || needsInstall) {
        if (active) {
          setStatus('unsupported');
          setMessage(needsInstall ? 'On iPhone or iPad, add Cue to your Home Screen, open it from its icon, then enable push. Requires iOS 16.4 or later.'
            : !window.isSecureContext ? 'Open Cue using its HTTPS address to enable notifications.'
              : 'This browser does not support push. Open Cue in a browser that supports notifications.');
        }
        return;
      }
      if (Notification.permission === 'denied') {
        if (active) {
          setStatus('denied');
          setMessage('Notifications are blocked. Allow notifications for Cue in your browser or device settings, then reload.');
        }
        return;
      }
      try {
        const config = await api.getPushConfig();
        if (!config.supported || !config.public_key) throw new Error('Push notifications are not configured on the server yet.');
        const registration = await getRegistration();
        let subscription = await registration.pushManager.getSubscription();
        if (subscription && !matchesKey(subscription, config.public_key)) {
          await api.removePushSubscription(subscription.endpoint);
          await subscription.unsubscribe();
          subscription = null;
        }
        if (subscription) {
          await api.savePushSubscription(subscription.toJSON());
          localStorage.setItem('cue_push_enabled', 'true');
        }
        else localStorage.removeItem('cue_push_enabled');
        if (active) setStatus(subscription ? 'enabled' : 'available');
      } catch (error) {
        localStorage.removeItem('cue_push_enabled');
        if (active) {
          setStatus('error');
          setMessage(error instanceof Error ? error.message : 'Could not check notification setup.');
        }
      }
    };
    void inspect();
    return () => { active = false; };
  }, [getRegistration, needsInstall]);

  const enable = useCallback(async () => {
    if (!browserSupportsPush()) {
      setStatus('unsupported');
      return { enabled: false, message: 'This browser does not support background push notifications.' };
    }
    setBusy(true);
    setMessage('');
    try {
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        setStatus(permission === 'denied' ? 'denied' : 'available');
        const message = permission === 'denied'
          ? 'Notifications are blocked. Allow notifications for Cue in your browser or device settings, then reload.'
          : 'Notification permission was not granted.';
        setMessage(message);
        return {
          enabled: false,
          message,
        };
      }
      const config = await api.getPushConfig();
      if (!config.supported || !config.public_key) throw new Error('Push notifications are not configured on the server yet.');
      const registration = await getRegistration();
      let existing = await registration.pushManager.getSubscription();
      if (existing && !matchesKey(existing, config.public_key)) {
        await api.removePushSubscription(existing.endpoint);
        await existing.unsubscribe();
        existing = null;
      }
      const subscription = existing || await subscribe(config.public_key);
      await api.savePushSubscription(subscription.toJSON());
      localStorage.setItem('cue_push_enabled', 'true');
      setStatus('enabled');
      return { enabled: true };
    } catch (error) {
      setStatus('error');
      const message = !window.isSecureContext
        ? 'Open Cue using its HTTPS address to enable notifications.'
        : error instanceof Error && /push service error/i.test(error.message)
          ? 'Chrome’s Google push service rejected registration after Cue reset and retried it. Try Cue in a new Chrome profile. If that works, this Chrome profile’s push storage or policy is the problem.'
          : error instanceof Error && error.message
            ? `Push setup failed: ${error.message}`
          : 'Push setup failed in this browser.';
      setMessage(message);
      return { enabled: false, message };
    } finally {
      setBusy(false);
    }
  }, [getRegistration, subscribe]);

  const disable = useCallback(async () => {
    if (!browserSupportsPush()) return;
    setBusy(true);
    try {
      const registration = await getRegistration();
      const subscription = await registration.pushManager.getSubscription();
      if (subscription) {
        await api.removePushSubscription(subscription.endpoint);
        await subscription.unsubscribe();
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
      const subscription = await registration.pushManager.getSubscription();
      if (!subscription) throw new Error('Enable push on this device first.');
      await api.testPush(subscription.endpoint);
    } finally {
      setBusy(false);
    }
  }, [getRegistration]);

  return { status, busy, message, needsInstall, enable, disable, test };
}

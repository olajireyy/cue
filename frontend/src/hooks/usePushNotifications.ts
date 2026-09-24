import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';

export type PushStatus = 'loading' | 'unsupported' | 'available' | 'enabled' | 'denied' | 'error';
export type PushEnableResult = { enabled: boolean; message?: string };

function applicationServerKey(value: string) {
  const padded = value + '='.repeat((4 - value.length % 4) % 4);
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (character) => character.charCodeAt(0));
}

function browserSupportsPush() {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

export function usePushNotifications() {
  const [status, setStatus] = useState<PushStatus>('loading');
  const [busy, setBusy] = useState(false);

  const getRegistration = useCallback(async () => {
    return navigator.serviceWorker.register('/sw.js');
  }, []);

  useEffect(() => {
    let active = true;
    const inspect = async () => {
      if (!browserSupportsPush()) {
        if (active) setStatus('unsupported');
        return;
      }
      if (Notification.permission === 'denied') {
        if (active) setStatus('denied');
        return;
      }
      try {
        const registration = await getRegistration();
        const subscription = await registration.pushManager.getSubscription();
        if (subscription) {
          await api.savePushSubscription(subscription.toJSON());
          localStorage.setItem('cue_push_enabled', 'true');
        }
        if (active) setStatus(subscription ? 'enabled' : 'available');
      } catch {
        if (active) setStatus('error');
      }
    };
    void inspect();
    return () => { active = false; };
  }, [getRegistration]);

  const enable = useCallback(async () => {
    if (!browserSupportsPush()) {
      setStatus('unsupported');
      return { enabled: false, message: 'This browser does not support background push notifications.' };
    }
    setBusy(true);
    try {
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        setStatus(permission === 'denied' ? 'denied' : 'available');
        return {
          enabled: false,
          message: permission === 'denied'
            ? 'Notifications are blocked. Open the site controls beside the address bar and allow notifications for Cue.'
            : 'Notification permission was not granted.',
        };
      }
      const config = await api.getPushConfig();
      if (!config.supported || !config.public_key) throw new Error('Push is not configured');
      const registration = await getRegistration();
      const existing = await registration.pushManager.getSubscription();
      const subscription = existing || await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: applicationServerKey(config.public_key),
      });
      await api.savePushSubscription(subscription.toJSON());
      localStorage.setItem('cue_push_enabled', 'true');
      setStatus('enabled');
      return { enabled: true };
    } catch (error) {
      setStatus('error');
      const message = !window.isSecureContext
        ? 'Background push requires localhost or HTTPS. Open Cue using http://localhost:5173.'
        : error instanceof Error && error.message
          ? `Push setup failed: ${error.message}`
          : 'Push setup failed in this browser.';
      return { enabled: false, message };
    } finally {
      setBusy(false);
    }
  }, [getRegistration]);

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
    } finally {
      setBusy(false);
    }
  }, [getRegistration]);

  return { status, busy, enable, disable };
}

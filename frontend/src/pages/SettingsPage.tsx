import React, { useState, useEffect } from 'react';
import {
  Settings as SettingsIcon,
  Save,
  AlertTriangle,
  Trash2,
  Bell,
  User,
  Shield,
  CheckCircle2,
  LogOut,
  Volume2,
  Monitor,
  Send,
  Loader2,
  Download,
  Smartphone,
} from 'lucide-react';
import { api } from '../services/api';
import { UserPreferences } from '../types';
import { useToast } from '../hooks/useToast';
import { useAuth } from '../hooks/useAuth';
import { usePushNotifications } from '../hooks/usePushNotifications';
import { usePwaInstall } from '../hooks/usePwaInstall';
import { PageHeader } from '../components/PageHeader';
import { isAndroidNativeApp, isNativeApp, nativeAlarmStatus, enableNativeAlarms, requestExactNativeAlarms, requestFullScreenNativeAlarms } from '../services/nativeAlarms';

interface SettingsPageProps {
  onPreviewAlarm?: (soundEnabled?: boolean, showDesktopNotification?: boolean, previewOptions?: UserPreferences) => Promise<NotificationPermission | 'unsupported'>;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onPreviewAlarm }) => {
  const { user: profile, logout } = useAuth();
  const [prefs, setPrefs] = useState<UserPreferences>({
    trigger_keywords: '',
    ignore_keywords: '',
    reminder_minutes_before: 15,
    auto_alarm: false,
    sound_enabled: true,
    alarm_sound: 'morning',
    snooze_minutes: 5,
    repeat_chime: true,
    immersive_alarm: true,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [previewingAlarm, setPreviewingAlarm] = useState(false);
  const { showToast } = useToast();
  const push = usePushNotifications();
  const pwa = usePwaInstall();
  const [nativeStatus, setNativeStatus] = useState({ enabled: false, exact: false, fullScreen: false });

  useEffect(() => {
    if (!isNativeApp) return;
    const refresh = () => { void nativeAlarmStatus().then(setNativeStatus); };
    refresh();
    window.addEventListener('focus', refresh);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      window.removeEventListener('focus', refresh);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  useEffect(() => {
    api
      .getRules()
      .then((data) => {
        if (data) {
          setPrefs(data);
        }
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.updateRules(prefs);
      window.dispatchEvent(new Event('cue:alarm-preferences-changed'));
      showToast(res.message || 'Preferences updated successfully!', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to update preferences', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleResetAll = async () => {
    if (
      !window.confirm(
        '⚠️ CRITICAL WARNING: This will permanently wipe ALL scanned messages, detected meetings, inbox items, and scheduled alarms across the entire app. Are you sure you want to reset everything?'
      )
    ) {
      return;
    }

    setResetting(true);
    try {
      const res = await api.resetAllData();
      showToast(res.message || 'All application data has been reset!', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to reset app data', 'error');
    } finally {
      setResetting(false);
    }
  };

  const handlePreviewAlarm = async () => {
    if (!onPreviewAlarm || previewingAlarm) return;
    setPreviewingAlarm(true);
    try {
      await onPreviewAlarm(prefs.sound_enabled, false, prefs);
    } catch (err: any) {
      showToast(err.message || 'Could not open the alarm preview.', 'error');
    } finally {
      setPreviewingAlarm(false);
    }
  };

  return (
    <div className="cue-page mx-auto w-full max-w-5xl space-y-5">
      <PageHeader
        eyebrow="Personal setup"
        title="Settings"
        description="Manage your account, sound, reminder timing, and application data."
        icon={SettingsIcon}
        tone="rose"
      />

      <form onSubmit={handleSave} className="space-y-6">
        {/* User Account Profile Card */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
            <User className="w-4 h-4 text-amber-700" />
            <h2 className="text-base font-bold text-slate-900">
              Account Profile
            </h2>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex min-w-0 items-start gap-4">
              <div className="w-14 h-14 shrink-0 rounded-2xl bg-[#101b2d] text-teal-300 font-extrabold text-lg flex items-center justify-center shadow-md">
                {profile?.initials || 'CU'}
              </div>
              <div className="min-w-0">
                <div className="text-base font-extrabold text-slate-900">
                  {profile?.display_name || 'Cue User'}
                </div>
                <div className="text-xs text-slate-500 font-medium">
                  {profile?.email || 'user@cue.app'} &bull; @{profile?.username || 'user'}
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-rose-50 hover:text-rose-600 hover:border-rose-200 text-slate-700 text-xs font-bold border border-slate-200 transition-all self-start sm:self-auto"
            >
              <LogOut className="w-4 h-4" />
              <span>Sign Out</span>
            </button>
          </div>
        </section>

        {/* Reminder & Notification Options */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-5">
          <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
            <Bell className="w-4 h-4 text-teal-600" />
            <h2 className="text-base font-bold text-slate-900">
              Alarm & Reminder Preferences
            </h2>
          </div>

          {/* Reminder Duration */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <div className="text-sm font-bold text-slate-900">
                Reminder Lead Duration
              </div>
              <div className="text-xs text-slate-500">
                How long before the meeting to trigger the alarm sound and full-screen alert
              </div>
            </div>

            <select
              value={prefs.reminder_minutes_before}
              onChange={(e) =>
                setPrefs({ ...prefs, reminder_minutes_before: parseInt(e.target.value) || 15 })
              }
              className="bg-slate-50 border border-slate-200 text-xs font-bold text-slate-800 p-2.5 rounded-xl outline-none focus:border-teal-500"
            >
              <option value="5">5 minutes before</option>
              <option value="10">10 minutes before</option>
              <option value="15">15 minutes before</option>
              <option value="30">30 minutes before</option>
              <option value="60">1 hour before</option>
            </select>
          </div>

          {/* Auto-alarm mode */}
          <div className="flex items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div>
              <div className="text-sm font-bold text-slate-900">
                Auto-Alarm Mode
              </div>
              <div className="text-xs text-slate-500">
                Automatically confirm and schedule alarms without manual inbox review
              </div>
            </div>

            <label className="relative inline-flex items-center cursor-pointer flex-shrink-0">
              <input
                type="checkbox"
                checked={prefs.auto_alarm}
                onChange={(e) => setPrefs({ ...prefs, auto_alarm: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-teal-600"></div>
            </label>
          </div>

          {/* Sound enabled */}
          <div className="flex items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div>
              <div className="text-sm font-bold text-slate-900">
                Play alarm sound
              </div>
              <div className="text-xs text-slate-500">
                Play your selected alarm sound while Cue is open
              </div>
            </div>

            <label className="relative inline-flex items-center cursor-pointer flex-shrink-0">
              <input
                type="checkbox"
                checked={prefs.sound_enabled}
                onChange={(e) => setPrefs({ ...prefs, sound_enabled: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-teal-600"></div>
            </label>
          </div>

          <div className="grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-2">
            <div>
              <label htmlFor="alarm-sound" className="block text-sm font-bold text-slate-900">Alarm sound</label>
              <p className="mt-0.5 text-xs text-slate-500">Choose the alarm sound you hear in Cue.</p>
              <select id="alarm-sound" value={prefs.alarm_sound || 'morning'} disabled={!prefs.sound_enabled} onChange={(event) => setPrefs({ ...prefs, alarm_sound: event.target.value as UserPreferences['alarm_sound'] })} className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-800 disabled:opacity-50">
                <option value="morning">Morning chimes</option><option value="crystal">Crystal bells</option><option value="cue">Cue classic</option><option value="soft">Soft bells</option><option value="urgent">Urgent signal</option>
              </select>
            </div>
            <div>
              <label htmlFor="alarm-snooze" className="block text-sm font-bold text-slate-900">Default snooze</label>
              <p className="mt-0.5 text-xs text-slate-500">Used by the alarm and notification action.</p>
              <select id="alarm-snooze" value={prefs.snooze_minutes || 5} onChange={(event) => setPrefs({ ...prefs, snooze_minutes: Number(event.target.value) as UserPreferences['snooze_minutes'] })} className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-800">
                <option value="5">5 minutes</option><option value="10">10 minutes</option><option value="15">15 minutes</option><option value="30">30 minutes</option>
              </select>
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <div><div className="text-sm font-bold text-slate-900">Continuous alarm sound</div><div className="text-xs text-slate-500">Keep ringing while Cue is open until you snooze or dismiss. Background notification sound follows device rules.</div></div>
            <label className="relative inline-flex shrink-0 cursor-pointer items-center"><input type="checkbox" checked={prefs.repeat_chime ?? true} onChange={(event) => setPrefs({ ...prefs, repeat_chime: event.target.checked })} className="peer sr-only" /><div className="h-6 w-11 rounded-full bg-slate-200 after:absolute after:left-[2px] after:top-[2px] after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:bg-teal-600 peer-checked:after:translate-x-full" /></label>
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <div><div className="text-sm font-bold text-slate-900">Full-screen alarm in Cue</div><div className="text-xs text-slate-500">Fill the screen when an alarm fires while the app is open.</div></div>
            <label className="relative inline-flex shrink-0 cursor-pointer items-center"><input type="checkbox" checked={prefs.immersive_alarm ?? true} onChange={(event) => setPrefs({ ...prefs, immersive_alarm: event.target.checked })} className="peer sr-only" /><div className="h-6 w-11 rounded-full bg-slate-200 after:absolute after:left-[2px] after:top-[2px] after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:bg-teal-600 peer-checked:after:translate-x-full" /></label>
          </div>

          <div className="space-y-4 pt-4 border-t border-slate-100">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="text-sm font-bold text-slate-900">Preview alarm</div>
                <div className="text-xs text-slate-500">Test the full-screen alarm and unlock sound on this device before relying on it.</div>
              </div>
              <button
                type="button"
                onClick={handlePreviewAlarm}
                disabled={previewingAlarm || !onPreviewAlarm}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-amber-300 px-4 py-2.5 text-xs font-black text-amber-950 transition hover:bg-amber-200 disabled:opacity-50"
              >
                {previewingAlarm ? <Loader2 className="h-4 w-4 animate-spin" /> : <Bell className="h-4 w-4" />}
                {previewingAlarm ? 'Opening…' : 'Preview alarm'}
              </button>
            </div>

            <div className="grid gap-2 sm:grid-cols-3">
              <div className="flex items-center gap-2 rounded-xl bg-teal-50 px-3 py-2.5 text-xs font-semibold text-teal-800">
                <Monitor className="h-4 w-4" /> On-screen enabled
              </div>
              <div className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-xs font-semibold ${prefs.sound_enabled ? 'bg-teal-50 text-teal-800' : 'bg-slate-100 text-slate-500'}`}>
                <Volume2 className="h-4 w-4" /> Sound {prefs.sound_enabled ? 'enabled' : 'disabled'}
              </div>
              <div className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-xs font-semibold ${isNativeApp ? nativeStatus.enabled ? 'bg-teal-50 text-teal-800' : 'bg-amber-50 text-amber-800' : push.status === 'enabled' ? 'bg-teal-50 text-teal-800' : push.status === 'denied' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-800'}`}>
                <Send className="h-4 w-4" /> {isNativeApp ? `Device permission ${nativeStatus.enabled ? 'enabled' : 'setup needed'}` : `Push ${push.status === 'enabled' ? 'enabled' : push.status === 'denied' ? 'blocked' : push.status === 'unsupported' ? 'unsupported' : 'setup needed'}`}
              </div>
            </div>
            {!isNativeApp && !pwa.installed && (
              <div className="flex flex-col gap-3 rounded-2xl border border-teal-200 bg-teal-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <Smartphone className="h-4 w-4 text-teal-700" /> Install Cue on this device
                  </div>
                  <div className="mt-1 text-xs leading-5 text-slate-600">
                    {pwa.isAppleMobile
                      ? 'In Safari, tap Share, choose Add to Home Screen, then open Cue from its new icon before enabling push.'
                      : pwa.isAndroid
                        ? 'Install Cue for a cleaner app view and more reliable access. Chrome may also show Install app in its menu.'
                        : 'Install Cue from Chrome or Edge so it opens like an app and stays easy to reach.'}
                  </div>
                </div>
                {pwa.canInstall && (
                  <button
                    type="button"
                    onClick={async () => {
                      const result = await pwa.install();
                      if (result === 'accepted') showToast('Cue installed on this device.', 'success');
                      else if (result === 'dismissed') showToast('Installation cancelled. You can install Cue later from Settings.', 'info');
                    }}
                    className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-xs font-black text-white transition hover:bg-teal-800"
                  >
                    <Download className="h-4 w-4" /> Install Cue
                  </button>
                )}
              </div>
            )}
            {isNativeApp ? <div className="flex flex-col gap-3 rounded-2xl bg-slate-50 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div><div className="text-sm font-bold text-slate-900">Device alarms</div><div className="text-xs text-slate-500">Schedule known reminders on this device. New reminders discovered while Cue is closed require server push setup. The system controls how prominently alerts appear.</div>{nativeStatus.enabled && !nativeStatus.exact && <div className="mt-1 text-xs text-amber-700">Precise alarm timing is not enabled on this device.</div>}</div>
              <div className="flex shrink-0 flex-wrap gap-2"><button type="button" onClick={async () => { const enabled = await enableNativeAlarms(); setNativeStatus(await nativeAlarmStatus()); showToast(enabled ? 'Device alarms enabled.' : 'Device notification permission was not granted.', enabled ? 'success' : 'warning'); }} className="rounded-xl bg-teal-600 px-4 py-2.5 text-xs font-black text-white">{nativeStatus.enabled ? 'Resync alarms' : 'Enable device alarms'}</button>{nativeStatus.enabled && !nativeStatus.exact && <button type="button" onClick={async () => { await requestExactNativeAlarms(); setNativeStatus(await nativeAlarmStatus()); }} className="rounded-xl bg-amber-200 px-4 py-2.5 text-xs font-black text-amber-950">Enable precise timing</button>}{nativeStatus.enabled && isAndroidNativeApp && !nativeStatus.fullScreen && <button type="button" onClick={async () => { await requestFullScreenNativeAlarms(); showToast('Allow full-screen alarms for Cue, then return to the app.', 'info'); }} className="rounded-xl bg-amber-200 px-4 py-2.5 text-xs font-black text-amber-950">Enable lock-screen alarms</button>}</div>
            </div> :
            <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="text-sm font-bold text-slate-900">Background push reminders</div>
                <div className="text-xs text-slate-500">Allow Cue to notify this device after the app tab is closed. The device controls the notification sound and how it appears over other apps.</div>
                {push.status === 'enabled' && pwa.isAndroid && <p className="mt-2 text-xs leading-5 text-teal-800">For a banner over other apps, long-press a Cue notification, choose Settings, then set it to Alert and enable Pop on screen.</p>}
                {push.message && <p role="status" className="mt-2 text-xs text-amber-800">{push.message}</p>}
              </div>
              <div className="flex shrink-0 flex-wrap gap-2 sm:max-w-56">
              <button
                type="button"
                disabled={push.busy || push.status === 'loading' || push.status === 'unsupported' || push.status === 'denied'}
                onClick={async () => {
                  try {
                    if (push.status === 'enabled') {
                      await push.disable();
                      showToast('Push reminders disabled on this device.', 'info');
                    } else {
                      const result = await push.enable();
                      showToast(result.enabled ? 'Push reminders enabled on this device.' : result.message || 'Cue could not enable push.', result.enabled ? 'success' : 'warning');
                    }
                  } catch (error) {
                    showToast(error instanceof Error ? error.message : 'Could not update push reminders.', 'warning');
                  }
                }}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-2.5 text-xs font-black text-white transition hover:bg-teal-700 disabled:opacity-50"
              >
                {push.busy && <Loader2 className="h-4 w-4 animate-spin" />}
                {push.status === 'loading' ? 'Checking…' : push.status === 'enabled' ? 'Disable push' : push.status === 'denied' ? 'Blocked in browser' : push.needsInstall ? 'Add to Home Screen first' : 'Enable push'}
              </button>
              {push.status === 'enabled' && <button type="button" disabled={push.busy}
                onClick={async () => {
                  try {
                    await push.test();
                    showToast('Test sent. Check this device’s notifications.', 'success');
                  } catch (error) {
                    showToast(error instanceof Error ? error.message : 'The test notification failed.', 'warning');
                  }
                }}
                className="rounded-xl border border-teal-600 px-4 py-2.5 text-xs font-black text-teal-700 disabled:opacity-50"
              >Test notification</button>}
              </div>
            </div>
            }
          </div>
        </section>

        {/* Save button */}
        <div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-black text-sm shadow-md shadow-teal-500/20 transition-all disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : 'Save All Preferences'}</span>
          </button>
        </div>
      </form>

      {/* Danger Zone Card */}
      <section className="rounded-2xl bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-rose-700">
          <AlertTriangle className="w-5 h-5 flex-shrink-0" />
          <h2 className="text-base font-extrabold">
            Danger Zone: Clear Application Data
          </h2>
        </div>

        <p className="text-xs text-slate-600 leading-relaxed">
          Permanently deletes all scanned message logs, detected meetings, inbox items, and scheduled alarms across your account.
        </p>

        <button
          type="button"
          onClick={handleResetAll}
          disabled={resetting}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-rose-100 text-rose-700 font-bold text-xs border border-rose-300 shadow-sm transition-all disabled:opacity-50"
        >
          <Trash2 className="w-3.5 h-3.5" />
          <span>{resetting ? 'Resetting...' : 'Clear All History, Meetings & Alarms'}</span>
        </button>
      </section>
    </div>
  );
};

import { friendlyError } from '../services/friendlyError';
import { DurationSlider, IntervalSlider } from '../components/DurationSlider';
import { SoundLibrary, useSoundCatalog } from '../components/SoundLibrary';
import { SOUNDS, previewSound, stopSoundPreview } from '../services/sounds';
import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Settings as SettingsIcon,
  Save,
  AlertTriangle,
  Trash2,
  Bell,
  User,
  LogOut,
  Loader2,
  Smartphone,
  Sparkles,
  Check,
  Zap,
  Clock,
  Sliders,
  ShieldCheck,
  CircleHelp,
  Volume2,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { api } from '../services/api';
import { UserPreferences } from '../types';
import { useToast } from '../hooks/useToast';
import { useAuth } from '../hooks/useAuth';
import { usePushNotifications } from '../hooks/usePushNotifications';
import { InstallChoices } from '../components/InstallChoices';
import { usePwaInstall } from '../hooks/usePwaInstall';
import { PageHeader } from '../components/PageHeader';
import { CueAbout } from '../components/CueAbout';
import { ChangePasswordCard } from '../components/ChangePasswordCard';
import { ContactsManagerCard } from '../components/ContactsManagerCard';
import { isAndroidNativeApp, isNativeApp, nativeAlarmStatus, enableNativeAlarms, requestExactNativeAlarms, requestFullScreenNativeAlarms } from '../services/nativeAlarms';


interface SettingsPageProps {
  onPreviewAlarm?: (soundEnabled?: boolean, showDesktopNotification?: boolean, previewOptions?: UserPreferences, kind?: 'alarm' | 'heads_up') => Promise<NotificationPermission | 'unsupported'>;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onPreviewAlarm }) => {
  const { user: profile, logout } = useAuth();
  useEffect(() => stopSoundPreview, []);
  const soundCatalog=useSoundCatalog();
  const [prefs, setPrefs] = useState<UserPreferences>({
    trigger_keywords: '',
    ignore_keywords: '',
    reminder_minutes_before: 15,
    default_reminder_tier: 'standard',
    default_custom_advance: 'weekly',
    default_custom_same_day: '2_hours',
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
  const [collapsed, setCollapsed] = useState({
    account: true,
    reminders: false,
    sounds: true,
    devices: true,
    danger: true,
  });

  const toggleSection = (key: keyof typeof collapsed) => {
    setCollapsed((prev) => ({ ...prev, [key]: !prev[key] }));
  };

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
      // Settings must not overwrite detection words edited on the Rules page.
      const { trigger_keywords, ignore_keywords, ...settingsPrefs } = prefs;
      const res = await api.updateRules({...settingsPrefs,reminder_minutes_before:Math.min(30,settingsPrefs.reminder_minutes_before)});
      setPrefs(res.preferences);
      window.dispatchEvent(new Event('cue:alarm-preferences-changed'));
      showToast(res.message || 'Preferences updated successfully!', 'success');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to update preferences'), 'error');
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
      showToast(friendlyError(err, 'Failed to reset app data'), 'error');
    } finally {
      setResetting(false);
    }
  };

  const handlePreviewAlarm = async (kind: 'alarm' | 'heads_up' = 'alarm') => {
    if (!onPreviewAlarm || previewingAlarm) return;
    if (push.desktopApp) {
      const desktop = window as Window & { chrome?: { webview?: { postMessage: (message: unknown) => void } } };
      if (desktop.chrome?.webview) {
        desktop.chrome.webview.postMessage({ type: 'cue:preview', kind, options: {
          sound_enabled: prefs.sound_enabled,
          alarm_sound: prefs.alarm_sound,
          notification_sound: prefs.notification_sound,
          alarm_duration_seconds: prefs.alarm_duration_seconds ?? 60,
          notification_duration_seconds: prefs.notification_duration_seconds ?? 3,
          repeat_chime: prefs.repeat_chime ?? true,
          immersive_alarm: prefs.immersive_alarm ?? true,
        } });
        return;
      }
    }
    setPreviewingAlarm(true);
    try {
      await onPreviewAlarm(prefs.sound_enabled, false, prefs, kind);
    } catch (err: any) {
      showToast(friendlyError(err, 'Could not open the alarm preview.'), 'error');
    } finally {
      setPreviewingAlarm(false);
    }
  };

  return (
    <div className="cue-page mx-auto w-full max-w-5xl space-y-5">
      <PageHeader
        eyebrow="Personal setup"
        title="Settings"
        description="Your Cue preferences."
        icon={SettingsIcon}
        tone="rose"
      ><Link to="/help" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-teal-800"><CircleHelp className="h-4 w-4" /> Help</Link></PageHeader>

      <form onSubmit={handleSave} className="space-y-6">
        {/* User Account Profile Card */}
        <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-slate-100 transition-all">
          <div
            role="button"
            tabIndex={0}
            onClick={() => toggleSection('account')}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleSection('account');
              }
            }}
            className={`flex items-center justify-between gap-3 cursor-pointer select-none ${
              collapsed.account ? '' : 'border-b border-slate-100 pb-3 mb-4'
            }`}
          >
            <div className="flex items-center gap-2.5 text-slate-900">
              <User className="w-5 h-5 text-amber-600 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-extrabold">Account & Profile</h2>
                  <span className="text-[10px] font-bold text-slate-600 bg-slate-100 px-2 py-0.5 rounded-full border border-slate-200">
                    @{profile?.username || 'user'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">Your profile identity and active login session.</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-500 hidden sm:inline-block">
                {collapsed.account ? 'Click to expand' : 'Collapse'}
              </span>
              <button
                type="button"
                aria-label={collapsed.account ? 'Expand account section' : 'Collapse account section'}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
              >
                {collapsed.account ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {!collapsed.account && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-1">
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
          )}
        </section>

        {/* 1. Alarms & Reminders Cadence Card */}
        <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-slate-100 transition-all">
          <div
            role="button"
            tabIndex={0}
            onClick={() => toggleSection('reminders')}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleSection('reminders');
              }
            }}
            className={`flex items-center justify-between gap-3 cursor-pointer select-none ${
              collapsed.reminders ? '' : 'border-b border-slate-100 pb-3 mb-4'
            }`}
          >
            <div className="flex items-center gap-2.5 text-slate-900">
              <Bell className="w-5 h-5 text-teal-600 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-extrabold">Alarms & Reminders Cadence</h2>
                  <span className="text-[10px] font-bold text-teal-800 bg-teal-50 px-2.5 py-0.5 rounded-full border border-teal-200 capitalize">
                    {prefs.default_reminder_tier || 'standard'} · {Math.min(30, prefs.reminder_minutes_before)}m advance
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">Timing patterns, advance warnings, and automatic confirmation.</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-500 hidden sm:inline-block">
                {collapsed.reminders ? 'Click to expand' : 'Collapse'}
              </span>
              <button
                type="button"
                aria-label={collapsed.reminders ? 'Expand reminders section' : 'Collapse reminders section'}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
              >
                {collapsed.reminders ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {!collapsed.reminders && (
            <div className="space-y-5 pt-1">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-sky-50 px-4 py-3 text-xs font-semibold text-sky-950">
                <span>{push.desktopApp ? 'Windows app · tray alerts' : isAndroidNativeApp ? 'Android app · device alarms' : isNativeApp ? 'Native app · device alerts' : pwa.isAppleMobile ? 'iPhone · system sounds' : 'Browser · system sounds'}</span>
                <Link to="/help#devices" className="text-teal-800 underline underline-offset-2">How alerts work</Link>
              </div>

              {/* Default reminder profile selection */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                      <Bell className="w-4 h-4 text-teal-600" />
                      <span>Reminder pattern</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 flex items-center gap-1">
                    <ShieldCheck className="w-3 h-3" />
                    30m reminder included
                  </span>
                </div>

                {/* 3 Presets + Custom Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {/* Standard (Default) */}
                  <button
                    type="button"
                    onClick={() => setPrefs({ ...prefs, default_reminder_tier: 'standard' })}
                    className={`p-3 rounded-xl border text-left transition-all ${
                      (prefs.default_reminder_tier || 'standard') === 'standard'
                        ? 'bg-teal-50 border-teal-500 ring-2 ring-teal-500/20 text-teal-950'
                        : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-bold flex items-center gap-1">
                        <Sparkles className="w-3.5 h-3.5 text-teal-600" />
                        <span>Standard</span>
                      </div>
                      {(prefs.default_reminder_tier || 'standard') === 'standard' && (
                        <Check className="w-3.5 h-3.5 text-teal-600" />
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      7d · 3d · 1d · 2h · 30m
                    </div>
                  </button>

                  {/* Intensive (High Urgency) */}
                  <button
                    type="button"
                    onClick={() => setPrefs({ ...prefs, default_reminder_tier: 'intensive' })}
                    className={`p-3 rounded-xl border text-left transition-all ${
                      prefs.default_reminder_tier === 'intensive'
                        ? 'bg-amber-50 border-amber-500 ring-2 ring-amber-500/20 text-amber-950'
                        : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-bold flex items-center gap-1">
                        <Zap className="w-3.5 h-3.5 text-amber-600" />
                        <span>Frequent</span>
                      </div>
                      {prefs.default_reminder_tier === 'intensive' && (
                        <Check className="w-3.5 h-3.5 text-amber-600" />
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      30d · 14d · 7d · 3d · 1d · 6h · 3h · 1h · 30m
                    </div>
                  </button>

                  {/* Gentle (Low Urgency) */}
                  <button
                    type="button"
                    onClick={() => setPrefs({ ...prefs, default_reminder_tier: 'gentle' })}
                    className={`p-3 rounded-xl border text-left transition-all ${
                      prefs.default_reminder_tier === 'gentle'
                        ? 'bg-emerald-50 border-emerald-500 ring-2 ring-emerald-500/20 text-emerald-950'
                        : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-bold flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-emerald-600" />
                        <span>Gentle</span>
                      </div>
                      {prefs.default_reminder_tier === 'gentle' && (
                        <Check className="w-3.5 h-3.5 text-emerald-600" />
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      1d · 30m
                    </div>
                  </button>

                  {/* Custom Cadence */}
                  <button
                    type="button"
                    onClick={() => setPrefs({ ...prefs, default_reminder_tier: 'custom' })}
                    className={`p-3 rounded-xl border text-left transition-all ${
                      prefs.default_reminder_tier === 'custom'
                        ? 'bg-indigo-50 border-indigo-500 ring-2 ring-indigo-500/20 text-indigo-950'
                        : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-bold flex items-center gap-1">
                        <Sliders className="w-3.5 h-3.5 text-indigo-600" />
                        <span>Custom</span>
                      </div>
                      {prefs.default_reminder_tier === 'custom' && (
                        <Check className="w-3.5 h-3.5 text-indigo-600" />
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      Your intervals · 30m
                    </div>
                  </button>
                </div>

                {/* Custom dropdowns */}
                {prefs.default_reminder_tier === 'custom' && (
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div>
                      <label className="block text-[10px] font-bold text-slate-600 mb-1">
                        Advance Cadence (Days Before)
                      </label>
                      <IntervalSlider label="Advance cadence" value={prefs.default_custom_advance || 'weekly'} onChange={next => setPrefs({ ...prefs, default_custom_advance: next })} choices={[["daily", "Every day to the event"], ["2_days", "Every 2 days to the event"], ["weekly", "Every week (7 days)"], ["2_weeks", "Every 2 weeks (14 days)"], ["monthly", "Every month (30 days)"]]} />
                    </div>

                    <div>
                      <label className="block text-[10px] font-bold text-slate-600 mb-1">
                        Same-Day Cadence (Hours Before)
                      </label>
                      <IntervalSlider label="Same-day cadence" value={prefs.default_custom_same_day || '2_hours'} onChange={next => setPrefs({ ...prefs, default_custom_same_day: next })} choices={[["1_hour", "Every 1 hour"], ["2_hours", "Every 2 hours"], ["5_hours", "Every 5 hours"], ["none", "No same-day hourly alert"]]} />
                    </div>
                  </div>
                )}
              </div>

              {/* Advance alert Duration */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
                <div>
                  <div className="text-sm font-bold text-slate-900">
                    Advance alert
                  </div>
                </div>

                <div className="w-full sm:max-w-sm"><DurationSlider label="Advance alert" value={Math.min(30,prefs.reminder_minutes_before)} max={30} onChange={value=>setPrefs({...prefs,reminder_minutes_before:value})}/></div>
              </div>

              {/* Auto-alarm mode */}
              <div className="flex items-center justify-between gap-3 pt-3 border-t border-slate-100">
                <div>
                  <div className="text-sm font-bold text-slate-900">
                    Auto-confirm
                  </div>
                  <p className="text-xs text-slate-500">Possible duplicates and clashes still need review.</p>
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

              {/* Repeat notices */}
              <div className="block text-sm font-bold pt-3 border-t border-slate-100">
                <span>Repeat review and approval notices</span>
                <div className="mt-2">
                  <IntervalSlider label="Repeat review and approval notices" value={prefs.notice_repeat || 'auto'} onChange={next => setPrefs({...prefs, notice_repeat: next as UserPreferences['notice_repeat']})} choices={[["off", "Off"], ["auto", "Automatic · closer events repeat more often"], ["30m", "Every 30 minutes"], ["1h", "Hourly"], ["6h", "Every 6 hours"], ["12h", "Every 12 hours"], ["1d", "Daily"], ["7d", "Weekly"]]} />
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 2. Sounds & Ringing Behavior Card */}
        <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-slate-100 transition-all">
          <div
            role="button"
            tabIndex={0}
            onClick={() => toggleSection('sounds')}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleSection('sounds');
              }
            }}
            className={`flex items-center justify-between gap-3 cursor-pointer select-none ${
              collapsed.sounds ? '' : 'border-b border-slate-100 pb-3 mb-4'
            }`}
          >
            <div className="flex items-center gap-2.5 text-slate-900">
              <Volume2 className="w-5 h-5 text-indigo-600 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-extrabold">Sounds & Ringing</h2>
                  <span className="text-[10px] font-bold text-indigo-800 bg-indigo-50 px-2.5 py-0.5 rounded-full border border-indigo-200 capitalize">
                    {prefs.sound_enabled ? 'Sounds on' : 'Muted'} · {prefs.alarm_sound || 'morning'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">Tones, ringing length, vibration, snooze, and alarm preview.</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-500 hidden sm:inline-block">
                {collapsed.sounds ? 'Click to expand' : 'Collapse'}
              </span>
              <button
                type="button"
                aria-label={collapsed.sounds ? 'Expand sounds section' : 'Collapse sounds section'}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
              >
                {collapsed.sounds ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {!collapsed.sounds && (
            <div className="space-y-5 pt-1">
              {/* Sound enabled */}
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-bold text-slate-900">
                    Play sounds
                  </div>
                </div>

                <label className="relative inline-flex items-center cursor-pointer flex-shrink-0">
                  <input
                    type="checkbox"
                    aria-label="Play sounds"
                    checked={prefs.sound_enabled}
                    onChange={(e) => setPrefs({ ...prefs, sound_enabled: e.target.checked })}
                    className="sr-only peer"
                  />
                  <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-teal-600"></div>
                </label>
              </div>

              <SoundLibrary />

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <DurationSlider label="Notification sound length" value={prefs.notification_duration_seconds ?? 3} max={10} unit="seconds" zeroLabel="Silent" onChange={value=>setPrefs({...prefs,notification_duration_seconds:value})}/>
                  <button type="button" className="mt-1 text-xs font-semibold text-teal-700 underline" onClick={()=>previewSound(prefs.notification_sound || 'cue',prefs.notification_duration_seconds ?? 3)}>Preview length</button>
                </div>
                <div>
                  <DurationSlider label="Alarm ringing length" value={prefs.alarm_duration_seconds ?? 60} min={5} max={120} unit="seconds" onChange={value=>setPrefs({...prefs,alarm_duration_seconds:value})}/>
                </div>
                <label className="text-sm flex items-center justify-between sm:justify-start">
                  <span>Missed alarm retries</span>
                  <select aria-label="Missed alarm retries" value={prefs.missed_alarm_retries ?? 2} onChange={e=>setPrefs({...prefs,missed_alarm_retries:Number(e.target.value)})} className="ml-3 rounded-xl p-2 border border-slate-200 bg-slate-50 text-sm font-semibold text-slate-800">
                    <option value="0">Off</option>
                    <option value="1">Once</option>
                    <option value="2">Twice</option>
                  </select>
                </label>
                <label className="flex items-center gap-3 text-sm font-bold text-slate-800">
                  <input type="checkbox" checked={prefs.vibration_enabled ?? true} onChange={e=>setPrefs({...prefs,vibration_enabled:e.target.checked})} className="rounded text-teal-600 focus:ring-teal-500 h-4 w-4"/>
                  <span>Vibration</span>
                </label>
              </div>

              <label className="block text-sm font-bold">Notification sound
                <select aria-label="Notification sound" value={prefs.notification_sound || 'cue'} className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-800" onChange={event => { const sound=event.target.value as NonNullable<UserPreferences['notification_sound']>; setPrefs({...prefs,notification_sound:sound}); previewSound(sound,prefs.notification_duration_seconds ?? 3); }}>
                  {soundCatalog.map(sound => <option key={sound.id} value={sound.id}>{sound.label}</option>)}
                </select>
              </label>

              <div className="grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="alarm-sound" className="block text-sm font-bold text-slate-900">Alarm sound</label>
                  <select id="alarm-sound" value={prefs.alarm_sound || 'morning'} disabled={!prefs.sound_enabled} onChange={(event) => { const sound = event.target.value as NonNullable<UserPreferences['alarm_sound']>; setPrefs({ ...prefs, alarm_sound: sound }); previewSound(sound,Math.min(10,prefs.alarm_duration_seconds ?? 60)); }} className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-800 disabled:opacity-50">
                    {soundCatalog.map(sound => <option key={sound.id} value={sound.id}>{sound.label}</option>)}
                  </select>
                </div>
                <div>
                  <DurationSlider label="Default snooze" value={prefs.snooze_minutes ?? 5} min={1} max={1440} onChange={value=>setPrefs({...prefs,snooze_minutes:value})}/>
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
                <div className="text-sm font-bold text-slate-900">Keep ringing</div>
                <label className="relative inline-flex shrink-0 cursor-pointer items-center"><input type="checkbox" checked={prefs.repeat_chime ?? true} onChange={(event) => setPrefs({ ...prefs, repeat_chime: event.target.checked })} className="peer sr-only" /><div className="h-6 w-11 rounded-full bg-slate-200 after:absolute after:left-[2px] after:top-[2px] after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:bg-teal-600 peer-checked:after:translate-x-full" /></label>
              </div>

              <div className="flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
                <div className="text-sm font-bold text-slate-900">Full-screen alarm</div>
                <label className="relative inline-flex shrink-0 cursor-pointer items-center"><input type="checkbox" checked={prefs.immersive_alarm ?? true} onChange={(event) => setPrefs({ ...prefs, immersive_alarm: event.target.checked })} className="peer sr-only" /><div className="h-6 w-11 rounded-full bg-slate-200 after:absolute after:left-[2px] after:top-[2px] after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:bg-teal-600 peer-checked:after:translate-x-full" /></label>
              </div>

              <div className="space-y-4 pt-4 border-t border-slate-100">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="text-sm font-bold text-slate-900">Preview alarm</div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => handlePreviewAlarm('alarm')}
                      disabled={previewingAlarm || !onPreviewAlarm}
                      className="inline-flex items-center justify-center gap-2 rounded-xl bg-amber-300 px-4 py-2.5 text-xs font-black text-amber-950 transition hover:bg-amber-200 disabled:opacity-50"
                    >
                      {previewingAlarm ? <Loader2 className="h-4 w-4 animate-spin" /> : <Bell className="h-4 w-4" />}
                      {previewingAlarm ? 'Opening…' : 'Preview alarm'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handlePreviewAlarm('heads_up')}
                      disabled={previewingAlarm || !onPreviewAlarm}
                      className="inline-flex items-center justify-center rounded-xl border border-teal-200 bg-teal-50 px-4 py-2.5 text-xs font-bold text-teal-800 transition hover:bg-teal-100 disabled:opacity-50"
                    >
                      Preview advance alert
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 3. Device Alerts & Background Push Card */}
        <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-slate-100 transition-all">
          <div
            role="button"
            tabIndex={0}
            onClick={() => toggleSection('devices')}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleSection('devices');
              }
            }}
            className={`flex items-center justify-between gap-3 cursor-pointer select-none ${
              collapsed.devices ? '' : 'border-b border-slate-100 pb-3 mb-4'
            }`}
          >
            <div className="flex items-center gap-2.5 text-slate-900">
              <Smartphone className="w-5 h-5 text-sky-600 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-extrabold">Device Alerts & Background Push</h2>
                  <span className="text-[10px] font-bold text-sky-800 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200 capitalize">
                    {push.desktopApp ? 'Windows app' : isNativeApp ? 'Native device' : push.status === 'enabled' ? 'Push active' : 'Push off'}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">Native device alarm permissions and background push sync.</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-500 hidden sm:inline-block">
                {collapsed.devices ? 'Click to expand' : 'Collapse'}
              </span>
              <button
                type="button"
                aria-label={collapsed.devices ? 'Expand devices section' : 'Collapse devices section'}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
              >
                {collapsed.devices ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {collapsed.devices && !isNativeApp && !push.desktopApp && (
            <div className="mt-4 flex flex-col gap-3 rounded-2xl border border-teal-200 bg-teal-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="text-sm font-bold text-slate-900">Install or download Cue</div>
                <div className="mt-1 text-xs text-slate-600">Get the app for this device or install the web app.</div>
              </div>
              <InstallChoices compact />
            </div>
          )}

          {!collapsed.devices && (
            <div className="space-y-4 pt-1">
              {!isNativeApp && !push.desktopApp && (
                <div className="flex flex-col gap-3 rounded-2xl border border-teal-200 bg-teal-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                      <Smartphone className="h-4 w-4 text-teal-700" /> Install Cue on this device
                    </div>
                    <div className="mt-1 text-xs text-slate-600">Choose the version for your device.</div>
                  </div>
                  <InstallChoices />
                </div>
              )}

              {isNativeApp ? (
                <div className="flex flex-col gap-3 rounded-2xl bg-slate-50 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="text-sm font-bold text-slate-900">Device alarms</div>
                    {nativeStatus.enabled && !nativeStatus.exact && <div className="mt-1 text-xs text-amber-700">Precise timing is off.</div>}
                  </div>
                  <div className="flex shrink-0 flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={async () => {
                        const enabled = await enableNativeAlarms();
                        setNativeStatus(await nativeAlarmStatus());
                        showToast(enabled ? 'Device alarms enabled.' : 'Device notification permission was not granted.', enabled ? 'success' : 'warning');
                      }}
                      className="rounded-xl bg-teal-600 px-4 py-2.5 text-xs font-black text-white"
                    >
                      {nativeStatus.enabled ? 'Resync alarms' : 'Enable device alarms'}
                    </button>
                    {nativeStatus.enabled && !nativeStatus.exact && (
                      <button
                        type="button"
                        onClick={async () => {
                          await requestExactNativeAlarms();
                          setNativeStatus(await nativeAlarmStatus());
                        }}
                        className="rounded-xl bg-amber-200 px-4 py-2.5 text-xs font-black text-amber-950"
                      >
                        Enable precise timing
                      </button>
                    )}
                    {nativeStatus.enabled && isAndroidNativeApp && !nativeStatus.fullScreen && (
                      <button
                        type="button"
                        onClick={async () => {
                          await requestFullScreenNativeAlarms();
                          showToast('Allow full-screen alarms for Cue, then return to the app.', 'info');
                        }}
                        className="rounded-xl bg-amber-200 px-4 py-2.5 text-xs font-black text-amber-950"
                      >
                        Enable lock-screen alarms
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                <div className="grid min-w-0 gap-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 xl:grid-cols-[minmax(0,1fr)_auto] xl:items-center">
                  <div className="min-w-0">
                    <div className="text-sm font-bold text-slate-900">{push.desktopApp ? 'Windows desktop alerts' : 'Background push'}</div>
                    <div className="mt-1 text-xs text-slate-600">{push.desktopApp ? 'New items: checks every 5 min · Alarms: local' : push.status === 'enabled' ? 'On' : push.status === 'denied' ? 'Blocked' : push.status === 'loading' ? 'Checking…' : 'Off'}</div>
                    {push.desktopApp && <a href={`${window.location.origin}/settings`} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block text-xs font-semibold text-teal-700 underline underline-offset-2">Faster notices: enable browser push ↗</a>}
                    {!push.desktopApp && push.message && push.status !== 'enabled' && <p role="status" className="mt-2 text-xs text-amber-800">{push.message}</p>}
                  </div>
                  {!push.desktopApp && (
                    <div className="flex flex-wrap gap-2 xl:min-w-80">
                      <button
                        type="button"
                        disabled={push.busy || push.status === 'loading' || push.status === 'unsupported'}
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
                            showToast(friendlyError(error, 'Could not update push reminders.'), 'warning');
                          }
                        }}
                        className="inline-flex min-h-11 flex-1 basis-36 items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-2.5 text-center text-xs font-black text-white transition hover:bg-teal-700 disabled:opacity-50"
                      >
                        {push.busy && <Loader2 className="h-4 w-4 animate-spin" />}
                        {push.status === 'loading' ? 'Checking…' : push.status === 'enabled' ? 'Disable push' : push.needsInstall ? 'Add to Home Screen first' : 'Enable push'}
                      </button>
                      {push.status === 'enabled' && (
                        <button
                          type="button"
                          disabled={push.busy}
                          onClick={async () => {
                            try {
                              await push.test();
                              showToast('Test sent. Check this device’s notifications.', 'success');
                            } catch (error) {
                              showToast(friendlyError(error, 'The test notification failed.'), 'warning');
                            }
                          }}
                          className="inline-flex min-h-11 flex-1 basis-36 items-center justify-center rounded-xl border border-teal-600 px-4 py-2.5 text-center text-xs font-black text-teal-700 disabled:opacity-50"
                        >
                          Test notification
                        </button>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>

        {/* Save button */}
        <div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-black text-sm shadow-md shadow-teal-500/20 transition-all disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : 'Save settings'}</span>
          </button>
        </div>
      </form>

      {/* Account Security: Password Change */}
      <ChangePasswordCard />

      {/* Contact Aliases & .vcf Import */}
      <ContactsManagerCard />

      {/* Danger Zone Card */}
      <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-rose-100 transition-all">
        <div
          role="button"
          tabIndex={0}
          onClick={() => toggleSection('danger')}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              toggleSection('danger');
            }
          }}
          className={`flex items-center justify-between gap-3 cursor-pointer select-none ${
            collapsed.danger ? '' : 'border-b border-rose-100 pb-3 mb-4'
          }`}
        >
          <div className="flex items-center gap-2.5 text-rose-700">
            <AlertTriangle className="w-5 h-5 flex-shrink-0" />
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-extrabold">Data Reset & Privacy</h2>
                <span className="text-[10px] font-bold text-rose-700 bg-rose-50 px-2 py-0.5 rounded-full border border-rose-200">
                  Danger zone
                </span>
              </div>
              <p className="text-xs text-rose-600/80 mt-0.5">Wipe scanned messages, meetings, and scheduled alarms.</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-slate-500 hidden sm:inline-block">
              {collapsed.danger ? 'Click to expand' : 'Collapse'}
            </span>
            <button
              type="button"
              aria-label={collapsed.danger ? 'Expand danger zone' : 'Collapse danger zone'}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
            >
              {collapsed.danger ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {!collapsed.danger && (
          <div className="space-y-4 pt-1">
            <p className="text-xs text-slate-600 leading-relaxed">
              Permanently deletes all scanned message logs, detected meetings, inbox items, and scheduled alarms across your account.
            </p>

            <button
              type="button"
              onClick={handleResetAll}
              disabled={resetting}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-rose-100 text-rose-700 font-bold text-xs border border-rose-300 shadow-xs transition-all disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>{resetting ? 'Resetting...' : 'Clear All History, Meetings & Alarms'}</span>
            </button>
          </div>
        )}
      </section>
      <CueAbout card />
    </div>
  );
};

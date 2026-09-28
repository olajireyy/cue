import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Save,
  Bell,
  Volume2,
  ShieldAlert,
  Check,
  Zap,
  Clock,
  Sliders,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import { UserPreferences } from '../types';
import { useToast } from '../hooks/useToast';
import { PageHeader } from '../components/PageHeader';
import { useAuth } from '../hooks/useAuth';

export const RulesPage: React.FC = () => {
  const { user, refreshAuth } = useAuth();
  const navigate = useNavigate();
  const needsSetup = user?.onboarding_completed === false;
  const [error, setError] = useState('');
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [prefs, setPrefs] = useState<UserPreferences>({
    trigger_keywords: '',
    ignore_keywords: '',
    reminder_minutes_before: 15,
    default_reminder_tier: 'standard',
    default_custom_advance: 'weekly',
    default_custom_same_day: '2_hours',
    auto_alarm: false,
    sound_enabled: true,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  useEffect(() => {
    setLoading(true);
    setError('');
    api
      .getRules()
      .then((data) => {
        setPrefs({
          ...data,
          default_reminder_tier: data.default_reminder_tier || 'standard',
          default_custom_advance: data.default_custom_advance || 'weekly',
          default_custom_same_day: data.default_custom_same_day || '2_hours',
        });
        setLoading(false);
      })
      .catch((err) => { setError(err.message || 'Could not load your rules.'); setLoading(false); });
  }, [loadAttempt]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading || error || saving) return;
    setSaving(true);
    try {
      const res = await api.updateRules(prefs);
      window.dispatchEvent(new Event('cue:alarm-preferences-changed'));
      showToast(res.message || 'Detection rules saved successfully!', 'success');
      if (needsSetup) {
        await refreshAuth();
        navigate('/setup');
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to save rules', 'error');
    } finally {
      setSaving(false);
    }
  };

  const triggerChips = prefs.trigger_keywords
    ? prefs.trigger_keywords.split(',').map((k) => k.trim()).filter(Boolean)
    : [];

  return (
    <div className="cue-page mx-auto w-full max-w-6xl space-y-5">
      <PageHeader
        eyebrow="Cue intelligence"
        title="Detection rules"
        description="Teach Cue which messages matter and how often it should remind you."
        icon={Sparkles}
        tone="plum"
      />

      {loading && <p role="status" className="text-sm text-slate-500">Loading your rules…</p>}
      {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-rose-50 p-4 text-sm text-rose-800"><span>{error}</span><button type="button" onClick={() => { api.retryNow(); setLoadAttempt((value) => value + 1); }} className="font-bold underline">Retry</button></div>}
      <form onSubmit={handleSave}>
        <fieldset disabled={loading || !!error || saving} className="min-w-0 space-y-6 disabled:opacity-50">
        {/* Trigger Keywords */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Trigger Keywords
            </h2>
            <p className="text-slate-500 text-xs mt-0.5">
              Messages containing any of these keywords will be analyzed for date, time, and location
            </p>
          </div>

          <textarea
            aria-label="Trigger keywords"
            rows={3}
            value={prefs.trigger_keywords}
            onChange={(e) => setPrefs({ ...prefs, trigger_keywords: e.target.value })}
            placeholder="schedule, meeting, standup, zoom, teams, class, interview..."
            className="w-full bg-white text-slate-800 text-xs p-3.5 rounded-xl border border-amber-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
          />

          {triggerChips.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {triggerChips.slice(0, 15).map((chip) => (
                <span
                  key={chip}
                  className="rounded-md bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                >
                  {chip}
                </span>
              ))}
              {triggerChips.length > 15 && (
                <span className="text-xs text-slate-400 self-center font-medium">
                  +{triggerChips.length - 15} more
                </span>
              )}
            </div>
          )}
        </section>

        {/* Ignore Filter Keywords */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Ignore Filter Keywords
            </h2>
            <p className="text-slate-500 text-xs mt-0.5">
              Messages matching these phrases will be skipped immediately (e.g. promotional emails, auto-replies)
            </p>
          </div>

          <textarea
            aria-label="Ignore filter keywords"
            rows={2}
            value={prefs.ignore_keywords}
            onChange={(e) => setPrefs({ ...prefs, ignore_keywords: e.target.value })}
            placeholder="forwarded, out of office, auto-reply, unsubscribe, promo..."
            className="w-full bg-white text-slate-800 text-xs p-3.5 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
          />
        </section>

        {/* Reminder Options */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-5">
          <h2 className="text-base font-bold text-slate-900 pb-2 border-b border-slate-100">
            Reminder & Sound Controls
          </h2>

          {/* Default reminder profile selection */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                  <Bell className="w-4 h-4 text-teal-600" />
                  <span>Default Reminder Profile</span>
                </div>
                <div className="text-xs text-slate-500">
                  Global notification schedule automatically assigned to newly detected meetings
                </div>
              </div>
              <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 flex items-center gap-1">
                <ShieldCheck className="w-3 h-3" />
                30m Fixed Final Alert Included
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
                    <span>Standard (Default / Balanced)</span>
                  </div>
                  {(prefs.default_reminder_tier || 'standard') === 'standard' && (
                    <Check className="w-3.5 h-3.5 text-teal-600" />
                  )}
                </div>
                <div className="text-[11px] text-slate-500 mt-1">
                  7d, 3d, 1d, 2h + 30m before meeting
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
                    <span>Intensive (High Urgency)</span>
                  </div>
                  {prefs.default_reminder_tier === 'intensive' && (
                    <Check className="w-3.5 h-3.5 text-amber-600" />
                  )}
                </div>
                <div className="text-[11px] text-slate-500 mt-1">
                  30d, 14d, 7d, 3d, 1d, 6h, 3h, 1h + 30m before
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
                    <span>Gentle (Low Urgency)</span>
                  </div>
                  {prefs.default_reminder_tier === 'gentle' && (
                    <Check className="w-3.5 h-3.5 text-emerald-600" />
                  )}
                </div>
                <div className="text-[11px] text-slate-500 mt-1">
                  1 day (24h) + 30m before meeting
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
                    <span>Custom Cadence</span>
                  </div>
                  {prefs.default_reminder_tier === 'custom' && (
                    <Check className="w-3.5 h-3.5 text-indigo-600" />
                  )}
                </div>
                <div className="text-[11px] text-slate-500 mt-1">
                  Custom recurring intervals + 30m alert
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
                  <select
                    value={prefs.default_custom_advance || 'weekly'}
                    onChange={(e) => setPrefs({ ...prefs, default_custom_advance: e.target.value })}
                    className="w-full bg-white text-xs font-semibold px-2.5 py-1.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                  >
                    <option value="daily">Every day to the event</option>
                    <option value="2_days">Every 2 days to the event</option>
                    <option value="weekly">Every week (7 days)</option>
                    <option value="2_weeks">Every 2 weeks (14 days)</option>
                    <option value="monthly">Every month (30 days)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[10px] font-bold text-slate-600 mb-1">
                    Same-Day Cadence (Hours Before)
                  </label>
                  <select
                    value={prefs.default_custom_same_day || '2_hours'}
                    onChange={(e) => setPrefs({ ...prefs, default_custom_same_day: e.target.value })}
                    className="w-full bg-white text-xs font-semibold px-2.5 py-1.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                  >
                    <option value="1_hour">Every 1 hour</option>
                    <option value="2_hours">Every 2 hours</option>
                    <option value="5_hours">Every 5 hours</option>
                    <option value="none">No same-day hourly alert</option>
                  </select>
                </div>
              </div>
            )}
          </div>

          {/* Auto-alarm mode toggle */}
          <div className="flex items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div>
              <div className="text-sm font-bold text-slate-900">
                Auto-Alarm Mode
              </div>
              <div className="text-xs text-slate-500">
                Automatically confirm and schedule alarms without waiting for manual confirmation in Inbox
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

          {/* Sound enabled toggle */}
          <div className="flex items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div>
              <div className="text-sm font-bold text-slate-900">
                Synthesizer Sound Chimes
              </div>
              <div className="text-xs text-slate-500">
                Play the selected alarm sound when a reminder is due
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
        </section>

        {/* Submit */}
        <div className="pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-black text-sm shadow-md shadow-teal-500/20 transition-all disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : needsSetup ? 'Save rules and continue' : 'Save All Rules & Preferences'}</span>
          </button>
        </div>
        </fieldset>
      </form>
    </div>
  );
};

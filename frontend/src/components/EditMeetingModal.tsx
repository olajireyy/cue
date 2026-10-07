import React, { useState, useEffect, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Calendar,
  MapPin,
  Clock,
  Save,
  Loader2,
  Edit,
  AlertCircle,
  Bell,
  Check,
  ShieldCheck,
  Zap,
  Sparkles,
  Sliders,
} from 'lucide-react';
import { AlarmOverridesEditor } from './AlarmOverridesEditor';
import { stopSoundPreview } from '../services/sounds';
import { Meeting, AlarmOverrides } from '../types';

interface EditMeetingModalProps {
  meeting: Meeting | null;
  isOpen: boolean;
  onClose: () => void;
  onSave: (meetingId: number, data: {
    title: string;
    starts_at: string;
    location: string;
    alarm_options?: AlarmOverrides;
    reminder_minutes?: number;
    reminder_tier?: string;
    custom_advance_interval?: string;
    custom_same_day_interval?: string;
  }) => Promise<void>;
}

type ReminderTier = 'standard' | 'intensive' | 'gentle' | 'custom';

export const EditMeetingModal: React.FC<EditMeetingModalProps> = ({
  meeting,
  isOpen,
  onClose,
  onSave,
}) => {
  const [alarmOverrides, setAlarmOverrides] = useState<AlarmOverrides>({});
  useEffect(() => stopSoundPreview, []);
  const [leadMinutes, setLeadMinutes] = useState(15);
  const [title, setTitle] = useState('');
  const [startsAt, setStartsAt] = useState('');
  const [location, setLocation] = useState('');
  const [reminderTier, setReminderTier] = useState<ReminderTier>('standard');
  const [customAdvance, setCustomAdvance] = useState<'daily' | '2_days' | 'weekly' | '2_weeks' | 'monthly'>('weekly');
  const [customSameDay, setCustomSameDay] = useState<'1_hour' | '2_hours' | '5_hours' | 'none'>('2_hours');
  const [errorMsg, setErrorMsg] = useState('');
  const [saving, setSaving] = useState(false);

  // Compute minimum selectable datetime (now)
  const now = new Date();
  const minNowIso = new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);

  useEffect(() => {
    if (meeting) {
      setAlarmOverrides(meeting.alarm_options || {});
      setLeadMinutes(meeting.reminder_minutes ?? 15);
      setTitle(meeting.title || '');
      setLocation(meeting.location || '');
      setReminderTier((meeting.reminder_tier as ReminderTier) || 'standard');
      setCustomAdvance((meeting.custom_advance_interval as any) || 'weekly');
      setCustomSameDay((meeting.custom_same_day_interval as any) || '2_hours');
      setErrorMsg('');

      if (meeting.starts_at) {
        try {
          const dt = new Date(meeting.starts_at);
          const localIso = new Date(dt.getTime() - dt.getTimezoneOffset() * 60000)
            .toISOString()
            .slice(0, 16);
          setStartsAt(localIso);
        } catch {
          setStartsAt('');
        }
      } else {
        setStartsAt('');
      }
    }
  }, [meeting]);

  // Compute calculated timeline of advance notifications
  const reminderTimeline = useMemo(() => {
    if (!startsAt) return [];
    try {
      const targetTime = new Date(startsAt).getTime();
      const nowMs = Date.now();
      const list: { label: string; dateStr: string; isFixed?: boolean }[] = [];

      const seen = new Set<number>();
      const addPoint = (msBefore: number, label: string, isFixed = false) => {
        const notifyMs = targetTime - msBefore;
        if (notifyMs > nowMs && !seen.has(notifyMs)) {
          seen.add(notifyMs);
          const d = new Date(notifyMs);
          list.push({
            label,
            dateStr: d.toLocaleString('en-US', {
              weekday: 'short',
              month: 'short',
              day: 'numeric',
              hour: 'numeric',
              minute: '2-digit',
              hour12: true,
            }),
            isFixed,
          });
        }
      };

      if (reminderTier === 'gentle') {
        addPoint(24 * 3600000, '1 day before');
      } else if (reminderTier === 'intensive') {
        addPoint(30 * 24 * 3600000, '30 days before');
        addPoint(14 * 24 * 3600000, '14 days before');
        addPoint(7 * 24 * 3600000, '7 days before');
        addPoint(3 * 24 * 3600000, '3 days before');
        addPoint(24 * 3600000, '1 day before');
        addPoint(6 * 3600000, '6 hours before');
        addPoint(3 * 3600000, '3 hours before');
        addPoint(1 * 3600000, '1 hour before');
      } else if (reminderTier === 'custom') {
        const dayStep = customAdvance === '2_days' ? 2 : customAdvance === 'weekly' ? 7 : customAdvance === '2_weeks' ? 14 : customAdvance === 'monthly' ? 30 : 1;
        const totalDays = Math.floor((targetTime - nowMs) / (24 * 3600000));
        let cur = dayStep;
        while (cur <= totalDays) {
          addPoint(cur * 24 * 3600000, `${cur} day${cur > 1 ? 's' : ''} before`);
          cur += dayStep;
        }

        const hours = customSameDay === '1_hour' ? [1,2,3,4,5,6,7,8,9,10,11] : customSameDay === '2_hours' ? [2,4,6,8,10] : customSameDay === '5_hours' ? [5,10] : [];
        hours.forEach(h => addPoint(h * 3600000, `${h} hour${h > 1 ? 's' : ''} before`));
      } else {
        // Standard (default)
        addPoint(7 * 24 * 3600000, '7 days before');
        addPoint(3 * 24 * 3600000, '3 days before');
        addPoint(24 * 3600000, '1 day before');
        addPoint(2 * 3600000, '2 hours before');
      }

      // Hardcoded Mandatory 30-min alert
      addPoint(30 * 60000, '30 mins before', true);

      addPoint(targetTime - leadMinutes * 60000 > nowMs ? leadMinutes * 60000 : 0, 'Alarm lead time');
      return list.sort((a, b) => new Date(a.dateStr).getTime() - new Date(b.dateStr).getTime());
    } catch {
      return [];
    }
  }, [startsAt, reminderTier, customAdvance, customSameDay, leadMinutes]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || !meeting) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');

    if (!title.trim()) {
      setErrorMsg('Event title is required.');
      return;
    }

    if (!startsAt) {
      setErrorMsg('Date and time are required.');
      return;
    }

    const selectedTime = new Date(startsAt).getTime();
    const sameTime = Math.abs(selectedTime - new Date(meeting.starts_at).getTime()) < 60000;
    if (!sameTime && selectedTime < Date.now() - 60000) {
      setErrorMsg('Cannot schedule a meeting or set reminders for a past time.');
      return;
    }

    setSaving(true);
    try {
      await onSave(meeting.id, {
        title: title.trim(),
        starts_at: sameTime ? meeting.starts_at : new Date(startsAt).toISOString(),
        alarm_options: alarmOverrides,
        reminder_minutes: leadMinutes !== (meeting.reminder_minutes ?? 15) ? leadMinutes : undefined,
        location: location.trim(),
        reminder_tier: reminderTier,
        custom_advance_interval: reminderTier === 'custom' ? customAdvance : undefined,
        custom_same_day_interval: reminderTier === 'custom' ? customSameDay : undefined,
      });
      onClose();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to save changes.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <AnimatePresence>
      <div
        onClick={onClose}
        className="fixed inset-0 !m-0 z-[100] flex h-[100dvh] items-center justify-center overflow-y-auto bg-slate-950/60 p-2 backdrop-blur-md sm:p-4"
      >
        <motion.div
          role="dialog"
          aria-modal="true"
          onClick={(e) => e.stopPropagation()}
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          className="cue-modal flex max-h-[calc(100dvh-1rem)] w-full max-w-lg flex-col overflow-y-auto rounded-2xl border border-white/70 bg-[#f8faf9] p-0 shadow-2xl shadow-slate-950/30 sm:max-h-[90vh] sm:rounded-[2rem]"
        >
          {/* Header */}
          <div className="sm:sticky top-0 z-10 flex items-start justify-between gap-3 bg-[#101b2d] px-4 py-5 sm:px-6 text-white">
            <div className="flex min-w-0 items-center gap-2">
              <div className="w-9 h-9 shrink-0 rounded-xl bg-teal-300 text-slate-950 flex items-center justify-center font-bold">
                <Edit className="w-4 h-4" />
              </div>
              <h2 className="text-base font-bold text-white sm:text-lg">
                Edit event
              </h2>
            </div>

            <button
              onClick={onClose}
              className="p-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {errorMsg && (
            <div className="mx-6 mt-5 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 px-4 py-4 sm:px-6 sm:py-5">
            {/* Title */}
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Event title
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Project Review, 1-on-1 Sync"
                required
                className="w-full bg-white text-slate-900 text-xs px-3 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-semibold"
              />
            </div>

            {/* Compact Date & Time */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-bold text-slate-700">
                  Date and time
                </label>
                <span className="text-[10px] font-semibold text-slate-400">Cannot be in the past</span>
              </div>
              <div className="relative">
                <Calendar className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="datetime-local"
                  value={startsAt}
                  min={meeting && new Date(meeting.starts_at).getTime() < Date.now() ? undefined : minNowIso}
                  onChange={(e) => {
                    setStartsAt(e.target.value);
                    setErrorMsg('');
                  }}
                  required
                  className="w-full bg-white text-slate-900 text-xs pl-8 pr-2.5 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-semibold"
                />
              </div>
            </div>

            {/* Location */}
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Location or link
              </label>
              <div className="relative">
                <MapPin className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Room 302, Starbucks, or https://meet.google.com/..."
                  className="w-full bg-white text-slate-900 text-xs pl-8 pr-2.5 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-semibold"
                />
              </div>
            </div>

            {/* Progressive Reminder Cadence Selector */}
            <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <label className="block text-xs font-bold text-slate-900 flex items-center gap-1.5">
                    <Bell className="w-3.5 h-3.5 text-teal-600" />
                    <span>Reminders</span>
                  </label>
                </div>

                <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200 flex items-center gap-1">
                  <ShieldCheck className="w-3 h-3" />
                  30m alarm
                </span>
              </div>

              {/* 3 Presets + Custom Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {/* Standard (Medium - Default) */}
                <button
                  type="button"
                  onClick={() => setReminderTier('standard')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    reminderTier === 'standard'
                      ? 'bg-teal-50 border-teal-500 ring-2 ring-teal-500/20 text-teal-950'
                      : 'bg-white border-slate-200 hover:bg-slate-100/80 text-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="text-xs font-bold flex items-center gap-1">
                      <Sparkles className="w-3.5 h-3.5 text-teal-600" />
                      <span>Standard</span>
                    </div>
                    {reminderTier === 'standard' && <Check className="w-3.5 h-3.5 text-teal-600" />}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1">
                    7d, 3d, 1d, 2h + 30m before
                  </div>
                </button>

                {/* Intensive (High Urgency) */}
                <button
                  type="button"
                  onClick={() => setReminderTier('intensive')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    reminderTier === 'intensive'
                      ? 'bg-amber-50 border-amber-500 ring-2 ring-amber-500/20 text-amber-950'
                      : 'bg-white border-slate-200 hover:bg-slate-100/80 text-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="text-xs font-bold flex items-center gap-1">
                      <Zap className="w-3.5 h-3.5 text-amber-600" />
                      <span>Frequent</span>
                    </div>
                    {reminderTier === 'intensive' && <Check className="w-3.5 h-3.5 text-amber-600" />}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1">
                    30d, 14d, 7d, 3d, 1d, 6h, 3h, 1h + 30m
                  </div>
                </button>

                {/* Gentle (Low Urgency) */}
                <button
                  type="button"
                  onClick={() => setReminderTier('gentle')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    reminderTier === 'gentle'
                      ? 'bg-emerald-50 border-emerald-500 ring-2 ring-emerald-500/20 text-emerald-950'
                      : 'bg-white border-slate-200 hover:bg-slate-100/80 text-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="text-xs font-bold flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-emerald-600" />
                      <span>Gentle (Low)</span>
                    </div>
                    {reminderTier === 'gentle' && <Check className="w-3.5 h-3.5 text-emerald-600" />}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1">
                    1 day (24h) + 30m before
                  </div>
                </button>

                {/* Custom Cadence */}
                <button
                  type="button"
                  onClick={() => setReminderTier('custom')}
                  className={`p-2.5 rounded-xl border text-left transition-all ${
                    reminderTier === 'custom'
                      ? 'bg-indigo-50 border-indigo-500 ring-2 ring-indigo-500/20 text-indigo-950'
                      : 'bg-white border-slate-200 hover:bg-slate-100/80 text-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="text-xs font-bold flex items-center gap-1">
                      <Sliders className="w-3.5 h-3.5 text-indigo-600" />
                      <span>Custom Cadence</span>
                    </div>
                    {reminderTier === 'custom' && <Check className="w-3.5 h-3.5 text-indigo-600" />}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-1">
                    Select advance & same-day intervals
                  </div>
                </button>
              </div>

              {/* Custom Interval Dropdowns */}
              {reminderTier === 'custom' && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  className="pt-2 border-t border-slate-200/80 space-y-2"
                >
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <label className="block text-[10px] font-bold text-slate-600 mb-1">
                        Advance Interval (Days Before)
                      </label>
                      <select
                        value={customAdvance}
                        onChange={(e) => setCustomAdvance(e.target.value as any)}
                        className="w-full bg-white text-xs font-semibold px-2 py-1.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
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
                        On Event Day (Hours Before)
                      </label>
                      <select
                        value={customSameDay}
                        onChange={(e) => setCustomSameDay(e.target.value as any)}
                        className="w-full bg-white text-xs font-semibold px-2 py-1.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                      >
                        <option value="1_hour">Every 1 hour</option>
                        <option value="2_hours">Every 2 hours</option>
                        <option value="5_hours">Every 5 hours</option>
                        <option value="none">No same-day hourly alert</option>
                      </select>
                    </div>
                  </div>
                </motion.div>
              )}

              {/* Live Preview Timeline */}
              {reminderTimeline.length > 0 && (
                <div className="pt-2 border-t border-slate-200/60 space-y-1.5">
                  <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                    Scheduled Notification Cadence ({reminderTimeline.length} alerts)
                  </div>
                  <div className="space-y-1 max-h-28 overflow-y-auto pr-1">
                    {reminderTimeline.map((item, idx) => (
                      <div
                        key={idx}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-medium flex items-center justify-between ${
                          item.isFixed
                            ? 'bg-emerald-50 text-emerald-800 font-bold border border-emerald-200'
                            : 'bg-white text-slate-700 border border-slate-200'
                        }`}
                      >
                        <span>{item.label}</span>
                        <span className="text-[10px] text-slate-500">{item.dateStr}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <label className="block text-sm font-semibold">Remind before event (minutes)<input type="number" min="0" max="525600" step="1" value={leadMinutes} onChange={event => setLeadMinutes(Number(event.target.value))} className="mt-1 w-full rounded-xl border border-slate-200 p-2" /></label>
            <AlarmOverridesEditor value={alarmOverrides} onChange={setAlarmOverrides} />

            {/* Buttons */}
            <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                disabled={saving}
                className="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold transition-all"
              >
                Cancel
              </button>

              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-black shadow-md shadow-teal-500/20 transition-all disabled:opacity-50"
              >
                {saving ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Saving...</span>
                  </>
                ) : (
                  <>
                    <Save className="w-3.5 h-3.5" />
                    <span>Save Changes</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </motion.div>
      </div>
    </AnimatePresence>
  );
};

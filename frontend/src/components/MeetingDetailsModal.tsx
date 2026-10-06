import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Calendar,
  Clock,
  MapPin,
  ExternalLink,
  User,
  Users,
  Bell,
  BellOff,
  Sparkles,
  Edit3,
  Trash2,
  Download,
  RotateCcw,
  MessageSquare,
  Compass,
  History,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';
import { Meeting } from '../types';
import { ChannelIcon } from './ChannelIcon';

interface MeetingDetailsModalProps {
  meeting: Meeting | null;
  isOpen: boolean;
  onClose: () => void;
  onEdit?: (meeting: Meeting) => void;
  onDelete?: (meetingId: number) => void;
  onToggleAlarm?: (alarmId: number) => void;
  onSnooze?: (alarmId: number, minutes?: number) => void;
  onExportIcs?: (meeting: Meeting) => void;
  onConflictAction?: (meetingId: number, action: 'confirm' | 'dismiss') => Promise<void>;
  conflictBusy?: boolean;
}

export const MeetingDetailsModal: React.FC<MeetingDetailsModalProps> = ({
  meeting,
  isOpen,
  onClose,
  onEdit,
  onDelete,
  onToggleAlarm,
  onSnooze,
  onExportIcs,
  onConflictAction,
  conflictBusy = false,
}) => {
  const [now, setNow] = useState(Date.now());
  const [showOriginal, setShowOriginal] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(timer);
  }, []);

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

  // Calculate live countdown and passed state
  const targetTime = meeting.starts_at ? new Date(meeting.starts_at).getTime() : 0;
  const diffMs = targetTime - now;
  const isPassed = targetTime > 0 && diffMs < 0;

  const getCountdown = () => {
    if (meeting.alarm_status && ['snoozed', 'ringing', 'dismissed', 'missed'].includes(meeting.alarm_status)) {
      return { label: meeting.alarm_status.charAt(0).toUpperCase() + meeting.alarm_status.slice(1), color: 'bg-teal-50 text-teal-700 border-teal-200' };
    }
    if (!meeting.starts_at) return null;
    try {
      if (diffMs > 0) {
        const diffMins = Math.floor(diffMs / 60000);
        const hours = Math.floor(diffMins / 60);
        const mins = diffMins % 60;
        const days = Math.floor(hours / 24);

        if (days > 0) {
          return { label: `Starts in ${days}d ${hours % 24}h`, color: 'bg-teal-50 text-teal-700 border-teal-200' };
        } else if (hours > 0) {
          return { label: `Starts in ${hours}h ${mins}m`, color: 'bg-indigo-50 text-indigo-700 border-indigo-200' };
        } else {
          return { label: `Starts in ${mins} min${mins === 1 ? '' : 's'}`, color: 'bg-amber-50 text-amber-800 border-amber-300 animate-pulse font-extrabold' };
        }
      } else if (diffMs > -3600000) {
        return { label: '🟢 Started', color: 'bg-emerald-50 text-emerald-700 border-emerald-300 font-extrabold' };
      } else {
        return { label: 'Ended', color: 'bg-slate-100 text-slate-500 border-slate-200' };
      }
    } catch {
      return null;
    }
  };

  const countdown = getCountdown();

  const isLink =
    meeting.location &&
    (meeting.location.startsWith('http') ||
      meeting.location.includes('zoom.us') ||
      meeting.location.includes('meet.google') ||
      meeting.location.includes('teams.microsoft'));

  const linkUrl = isLink
    ? meeting.location?.startsWith('http')
      ? meeting.location
      : `https://${meeting.location}`
    : null;

  const mapsUrl =
    meeting.location && !isLink
      ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(meeting.location)}`
      : null;

  const theme = meeting.keyword_theme || {
    bg: '#EFF6FF',
    color: '#1D4ED8',
    border: '#BFDBFE',
  };
  const conflict = meeting.match_status === 'conflict' && meeting.related_meeting ? meeting.related_meeting : null;
  const evidence = Array.from(new Map((meeting.source_evidence || []).map((item) => [item.message_id || item.id, item])).values());
  const showEvidence = evidence.length > 1;
  const sourceText = meeting.original_message || meeting.body_snippet || 'No raw message text saved.';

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
          className={`cue-modal relative flex max-h-[calc(100dvh-1rem)] w-full flex-col overflow-y-auto rounded-2xl border border-white/70 bg-[#f8faf9] p-0 shadow-2xl shadow-slate-950/30 sm:max-h-[90vh] sm:rounded-[2rem] ${conflict ? 'max-w-4xl' : 'max-w-2xl'}`}
        >
          {/* Header Bar */}
          <div className="sm:sticky top-0 z-10 flex items-start justify-between gap-3 bg-[#101b2d] px-4 py-5 sm:px-6 text-white">
            <div className="space-y-1.5 flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span
                  style={{
                    backgroundColor: theme.bg,
                    color: theme.color,
                    borderColor: theme.border,
                  }}
                  className="hidden items-center gap-1 rounded-md border px-2.5 py-0.5 text-xs font-semibold sm:inline-flex"
                >
                  <Sparkles className="w-3 h-3" />
                  {meeting.keyword || 'Meeting'}
                </span>

                {countdown && (
                  <span
                    className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${countdown.color}`}
                  >
                    {countdown.label}
                  </span>
                )}

                {meeting.is_edited && (
                  <span className="hidden items-center gap-1 rounded-md border border-purple-200 bg-purple-50 px-2.5 py-0.5 text-xs font-semibold text-purple-700 sm:inline-flex">
                    <Edit3 className="w-3 h-3" />
                    Edited
                  </span>
                )}

                <span className="hidden items-center gap-1.5 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700 sm:inline-flex">
                  <ChannelIcon channel={meeting.channel} className="h-3.5 w-3.5" />
                  {meeting.channel || 'Direct Ingest'}
                </span>
              </div>

              <h2 className="text-lg font-bold leading-tight text-white sm:text-2xl sm:font-black">
                {meeting.title}
              </h2>
            </div>

            <button
              onClick={onClose}
              className="p-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Details Grid */}
          <div className="space-y-4 px-4 py-4 text-sm sm:px-6 sm:py-5">
            {/* Time & Schedule */}
            <div className="p-3.5 rounded-2xl bg-teal-50/80 border border-teal-100 flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-teal-600 text-white flex items-center justify-center flex-shrink-0 shadow-sm">
                <Calendar className="w-4 h-4" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-bold text-teal-900 uppercase tracking-wider">
                  {meeting.status === 'pending' ? 'Proposed time' : 'Scheduled time'}
                </div>
                <div className="text-sm font-extrabold text-teal-950 mt-0.5">
                  {meeting.starts_at_display}
                </div>
              </div>
            </div>

            {conflict && (
              <section className="rounded-2xl border border-rose-200 bg-rose-50/70 p-4 space-y-3" aria-label="Same-time clash comparison">
                <div>
                  <h3 className="flex items-center gap-2 text-sm font-extrabold text-rose-950"><AlertTriangle className="h-4 w-4" /> Same-time clash</h3>
                  <p className="mt-1 hidden text-xs text-rose-800 sm:block">Compare the two events, then schedule or dismiss either one.</p>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  {[
                    { id: meeting.id, title: meeting.title, starts_at_display: meeting.starts_at_display, location: meeting.location, sender: meeting.sender, group: meeting.group, channel: meeting.channel, original_message: sourceText, status: meeting.status, is_expired: meeting.is_expired, label: 'This event' },
                    { ...conflict, label: 'Clashing event' },
                  ].map((item) => (
                    <div key={item.id} className="min-w-0 rounded-xl border border-rose-200 bg-white p-3.5 space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0"><p className="text-[11px] font-bold uppercase tracking-wide text-rose-700">{item.label}</p><h4 className="mt-0.5 font-extrabold text-slate-950 break-words">{item.title}</h4></div>
                        <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold capitalize text-slate-600">{item.status}</span>
                      </div>
                      <p className="flex items-center gap-1.5 text-xs font-bold text-slate-800"><Clock className="h-3.5 w-3.5 shrink-0" />{item.starts_at_display}</p>
                      <p className="flex items-start gap-1.5 text-xs text-slate-600"><MapPin className="h-3.5 w-3.5 shrink-0" />{item.location || 'No location or link supplied'}</p>
                      <p className="text-xs text-slate-600">{item.channel || 'Message'} from <strong>{item.sender || 'Unknown sender'}</strong>{item.group ? ` · ${item.group}` : ''}</p>
                      <div className="rounded-lg bg-slate-900 p-3 text-xs leading-relaxed text-slate-100 whitespace-pre-wrap break-words select-text">{item.original_message || 'No source message saved.'}</div>
                      {onConflictAction && item.status !== 'dismissed' && (
                        <div className="flex flex-wrap gap-2 pt-1">
                          {item.status === 'pending' && !item.is_expired && <button type="button" disabled={conflictBusy} onClick={() => onConflictAction(item.id, 'confirm')} className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-teal-800 disabled:opacity-50">Schedule this</button>}
                          <button type="button" disabled={conflictBusy} onClick={() => onConflictAction(item.id, 'dismiss')} className="rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-bold text-rose-800 hover:bg-rose-100 disabled:opacity-50">Dismiss this</button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Location & Links */}
            {meeting.location ? (
              <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row items-start justify-between gap-3">
                <div className="flex w-full items-start gap-3 min-w-0 flex-1">
                  <div className="w-9 h-9 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center flex-shrink-0">
                    <MapPin className="w-4 h-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      Location / Venue
                    </div>
                    <div className="text-sm font-bold text-slate-900 mt-0.5 break-words">
                      {meeting.location}
                    </div>
                  </div>
                </div>

                {linkUrl && (
                  isPassed ? (
                    <button
                      disabled
                      title="Event has already passed"
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 text-slate-400 font-bold text-xs border border-slate-200 cursor-not-allowed opacity-60 flex-shrink-0"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>Passed</span>
                    </button>
                  ) : (
                    <a
                      href={linkUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-sm transition-colors flex-shrink-0"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>Join Call</span>
                    </a>
                  )
                )}

                {mapsUrl && (
                  <a
                    href={mapsUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-200 hover:bg-slate-300 text-slate-800 font-bold text-xs transition-colors flex-shrink-0"
                  >
                    <Compass className="w-3.5 h-3.5" />
                    <span>Maps</span>
                  </a>
                )}
              </div>
            ) : (
              <div className="p-3 rounded-xl bg-slate-50 border border-dashed border-slate-200 text-xs text-slate-500 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-slate-400" />
                <span>No location or link specified for this meeting.</span>
              </div>
            )}

            {/* Original Extraction Diff (If Edited) */}
            {meeting.is_edited && (
              <div className="p-3.5 rounded-2xl bg-purple-50/50 border border-purple-100 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-purple-900 uppercase tracking-wider">
                    <History className="w-3.5 h-3.5" />
                    <span>Original Extracted Details</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowOriginal(!showOriginal)}
                    className="text-xs font-bold text-purple-700 hover:text-purple-900"
                  >
                    {showOriginal ? 'Hide' : 'Show Original'}
                  </button>
                </div>

                {showOriginal && (
                  <div className="pt-2 border-t border-purple-200/60 text-xs space-y-1 text-purple-950 font-medium">
                    <div><strong>Original Title:</strong> {meeting.original_title || 'N/A'}</div>
                    <div><strong>Original Time:</strong> {meeting.original_starts_at_display || 'N/A'}</div>
                    {meeting.original_location && <div><strong>Original Location:</strong> {meeting.original_location}</div>}
                  </div>
                )}
              </div>
            )}

            {/* Unified Alarm & Reminder Cadence Card */}
            <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0 flex-1">
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 ${
                    meeting.status === 'confirmed' && meeting.alarm_active !== false && (!isPassed || meeting.alarm_status === 'snoozed')
                      ? 'bg-teal-600 text-white shadow-sm'
                      : 'bg-slate-200 text-slate-500'
                  }`}
                >
                  {meeting.status === 'confirmed' && meeting.alarm_active !== false && (!isPassed || meeting.alarm_status === 'snoozed') ? (
                    <Bell className="w-4 h-4" />
                  ) : (
                    <BellOff className="w-4 h-4" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      {meeting.status === 'pending' ? 'Reminder plan' : 'Alarm & Reminders'}
                    </span>
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                        meeting.status === 'pending'
                          ? 'bg-amber-100 text-amber-800'
                          : isPassed
                          ? 'bg-slate-200 text-slate-500'
                          : meeting.alarm_active !== false
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-200 text-slate-600'
                      }`}
                    >
                      {meeting.alarm_status ? meeting.alarm_status.charAt(0).toUpperCase() + meeting.alarm_status.slice(1) : meeting.status === 'pending'
                        ? 'After scheduling'
                        : isPassed
                        ? 'Completed'
                        : meeting.alarm_active !== false
                        ? 'Active'
                        : 'Inactive'}
                    </span>
                  </div>

                  <div className="text-xs font-extrabold text-slate-900 mt-0.5">
                    {meeting.reminder_tier_display || 'Standard Cadence'}
                  </div>
                  <div className="text-[11px] text-slate-600 font-medium">
                    {meeting.alarm_status === 'snoozed' ? `Snoozed until ${meeting.remind_at_display || (meeting.remind_at ? new Date(meeting.remind_at).toLocaleString() : 'the next alarm')}` : meeting.reminder_schedule_summary || '7d, 3d, 1d, 2h & 30m before'}
                  </div>
                </div>
              </div>

              {meeting.alarm_id && onToggleAlarm && !isPassed && (
                <button
                  type="button"
                  onClick={() => onToggleAlarm(meeting.alarm_id!)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex-shrink-0 ${
                    meeting.alarm_active !== false
                      ? 'bg-slate-200 hover:bg-slate-300 text-slate-700'
                      : 'bg-teal-600 hover:bg-teal-700 text-white shadow-sm'
                  }`}
                >
                  {meeting.alarm_active !== false ? 'Deactivate' : 'Activate'}
                </button>
              )}
            </div>

            {/* Each source message appears once, even when sources were merged. */}
            {!conflict && <div className="space-y-2">
              <div className="flex items-center justify-between text-xs font-bold text-slate-500 gap-2 flex-wrap">
                <div className="flex items-center gap-1.5 whitespace-nowrap flex-shrink-0">
                  <MessageSquare className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                  <span className="whitespace-nowrap">{showEvidence ? `Source messages (${evidence.length})` : 'Captured Message Text'}</span>
                </div>
                {!showEvidence && meeting.sender && (
                  <div className="flex items-center gap-1.5 text-slate-700 flex-wrap justify-end">
                    <User className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                    <span className="min-w-0 font-bold">{meeting.sender}</span>
                    {meeting.group && <span className="min-w-0 text-slate-500 font-medium">({meeting.group})</span>}
                    {(meeting.received_at || meeting.received_at_display) && (
                      <span className="text-slate-400 font-normal text-[11px]">
                        (Received at: {meeting.received_at || meeting.received_at_display})
                      </span>
                    )}
                  </div>
                )}
              </div>

              {meeting.capture_status === 'preview' && (
                <p className="text-xs font-semibold text-amber-800">Preview only — Cue is trying to recover the full WhatsApp message.</p>
              )}

              {showEvidence ? evidence.map((item, index) => (
                <div key={item.message_id || item.id} className="rounded-2xl border border-slate-200 overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-1 bg-white px-4 py-2 text-xs text-slate-600">
                    <strong>{index === 0 ? 'Original message' : 'Supporting message'} · {item.sender}</strong>
                    <span>{item.channel}{item.received_at_display ? ` · ${item.received_at_display}` : ''}</span>
                  </div>
                  <div className="p-4 bg-slate-900 text-slate-100 font-sans text-xs leading-relaxed whitespace-pre-wrap break-words select-text">{item.body || item.body_snippet}</div>
                </div>
              )) : <div className="p-4 rounded-2xl bg-slate-900 text-slate-100 font-sans text-xs leading-relaxed whitespace-pre-wrap break-words border border-slate-800 select-text">{sourceText}</div>}
            </div>}
          </div>

          {/* Footer Action Buttons */}
          <div className="mx-6 pb-6 pt-4 border-t border-slate-200 flex items-center justify-between gap-2 flex-wrap">
            <div className="flex flex-wrap items-center gap-2">
              {onEdit && (
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onEdit(meeting);
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-teal-50 hover:bg-teal-100 text-teal-800 text-xs font-bold border border-teal-200 transition-colors"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  <span>Edit Event</span>
                </button>
              )}

              {onExportIcs && (
                <button
                  type="button"
                  onClick={() => onExportIcs(meeting)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold transition-colors"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Export .ics</span>
                </button>
              )}
            </div>

            <div className="flex items-center gap-2">
              {onDelete && (
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm(`Delete "${meeting.title}" from your schedule?`)) {
                      onDelete(meeting.id);
                      onClose();
                    }
                  }}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-bold border border-rose-200 transition-colors"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Delete</span>
                </button>
              )}
            </div>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
};

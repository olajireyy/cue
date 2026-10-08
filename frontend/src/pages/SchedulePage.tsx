import { friendlyError } from '../services/friendlyError';
import { peekResponse } from '../services/offline';
import { pollWhileVisible } from '../services/polling';
import { useSearchParams } from 'react-router-dom';
import React, { useState, useEffect, useMemo, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Calendar as CalendarIcon,
  Bell,
  BellOff,
  Clock,
  MapPin,
  ExternalLink,
  Volume2,
  Download,
  Search,
  Sparkles,
  User,
  Users,
  Edit3,
  Trash2,
  Eye,
  CheckCircle2,
  GitMerge,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../services/api';
import { Meeting } from '../types';
import { useToast } from '../hooks/useToast';
import { playChimeSound } from '../hooks/useAlarms';
import { MeetingCardSkeleton } from '../components/Skeletons';
import { MeetingDetailsModal } from '../components/MeetingDetailsModal';
import { EditMeetingModal } from '../components/EditMeetingModal';
import { PageHeader } from '../components/PageHeader';
import { ChannelIcon } from '../components/ChannelIcon';

function downloadIcs(meetings: Meeting[], filename = 'cue-schedule.ics') {
  if (meetings.length === 0) return;

  const formatDate = (isoStr: string) => {
    try {
      const dt = new Date(isoStr);
      return dt.toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
    } catch {
      return '';
    }
  };

  const icsContent = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Cue//Schedule & Alarms//EN',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
  ];

  meetings.forEach((m) => {
    const startStr = formatDate(m.starts_at);
    if (!startStr) return;
    const endStr = m.starts_at
      ? formatDate(new Date(new Date(m.starts_at).getTime() + 60 * 60 * 1000).toISOString())
      : startStr;

    icsContent.push(
      'BEGIN:VEVENT',
      `UID:cue-${m.id}-${Date.now()}@cue.app`,
      `DTSTAMP:${formatDate(new Date().toISOString())}`,
      `DTSTART:${startStr}`,
      `DTEND:${endStr}`,
      `SUMMARY:${m.title}`,
      `DESCRIPTION:${m.original_message || m.body_snippet || ''}`,
      `LOCATION:${m.location || ''}`,
      'STATUS:CONFIRMED',
      'END:VEVENT'
    );
  });

  icsContent.push('END:VCALENDAR');

  const blob = new Blob([icsContent.join('\r\n')], { type: 'text/calendar;charset=utf-8' });
  const link = document.createElement('a');
  link.href = window.URL.createObjectURL(blob);
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

// Live Countdown Helper
function getCountdownBadge(startsAtStr: string, nowMs: number) {
  if (!startsAtStr) return null;
  try {
    const target = new Date(startsAtStr).getTime();
    const diffMs = target - nowMs;

    if (diffMs > 0) {
      const diffMins = Math.floor(diffMs / 60000);
      const hours = Math.floor(diffMins / 60);
      const mins = diffMins % 60;
      const days = Math.floor(hours / 24);

      if (days > 0) {
        return { label: `in ${days}d ${hours % 24}h`, color: 'bg-teal-50 text-teal-700 border-teal-200' };
      } else if (hours > 0) {
        return { label: `in ${hours}h ${mins}m`, color: 'bg-indigo-50 text-indigo-700 border-indigo-200' };
      } else {
        return { label: `in ${mins}m`, color: 'bg-amber-50 text-amber-800 border-amber-300 font-extrabold animate-pulse' };
      }
    } else if (diffMs > -3600000) {
      return { label: '🟢 Started', color: 'bg-emerald-50 text-emerald-700 border-emerald-300 font-extrabold' };
    } else {
      return { label: 'Ended', color: 'bg-slate-100 text-slate-500 border-slate-200' };
    }
  } catch {
    return null;
  }
}

export const SchedulePage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const detailId = Number(searchParams.get('meeting'));
  const requestedDetail = useRef<number | null>(null);
  const [meetings, setMeetings] = useState<Meeting[]>(() => peekResponse<{meetings: Meeting[]}>('/api/upcoming/?section=active')?.meetings || []);
  const [loading, setLoading] = useState(() => !peekResponse('/api/upcoming/?section=active'));
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(() => peekResponse<{count:number}>('/api/upcoming/?section=active')?.count || 0);
  const [reachedEnd, setReachedEnd] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fetchingRef = useRef(false);
  const generation = useRef(0);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTab, setActiveTab] = useState<'active' | 'today' | 'completed'>('active');
  const section = activeTab === 'completed' ? 'completed' : 'active';
  const sectionRef = useRef(section); sectionRef.current = section;
  const [nowMs, setNowMs] = useState(Date.now());

  // Modals state
  const [selectedDetailsMeeting, setSelectedDetailsMeeting] = useState<Meeting | null>(null);
  const [editingMeeting, setEditingMeeting] = useState<Meeting | null>(null);

  const { showToast } = useToast();

  useEffect(() => {
    if (!Number.isSafeInteger(detailId) || detailId <= 0) { requestedDetail.current = null; return; }
    const matching = meetings.find((meeting) => meeting.id === detailId);
    if (matching) { setSelectedDetailsMeeting(matching); return; }
    if (loading || requestedDetail.current === detailId) return;
    requestedDetail.current = detailId;
    let cancelled = false;
    void api.getMeetingDetails(detailId).then((meeting) => {
      if (!cancelled && meeting) setSelectedDetailsMeeting(meeting);
    }).catch((error) => { if (!cancelled) showToast(friendlyError(error, 'Details are not saved on this device.'), 'error'); });
    return () => { cancelled = true; };
  }, [detailId, loading, showToast]);

  const loadSchedule = (isInitial = false) => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    const requestedSection = section;
    const requestGeneration = generation.current;
    api
      .getUpcoming(undefined, requestedSection)
      .then((res) => {
        if (sectionRef.current !== requestedSection || requestGeneration !== generation.current) return;
        const incoming = res.meetings || [];
        setReachedEnd(!res.has_more);
        setSelectedDetailsMeeting((current) => current ? incoming.find((meeting) => meeting.id === current.id) || current : null);
        setMeetings(incoming);
        setTotal(res.count);
        setError(null);
        if (isInitial) setLoading(false);
      })
      .catch((err) => {
        if (requestGeneration !== generation.current) return;
        setError(friendlyError(err, 'Could not load the schedule.'));
        if (isInitial) setLoading(false);
      })
      .finally(() => { if (requestGeneration === generation.current) fetchingRef.current = false; });
  };

  const loadMore = async () => {
    if (fetchingRef.current || loadingMore || reachedEnd || meetings.length >= total) return;
    fetchingRef.current = true;
    setLoadingMore(true);
    const requestGeneration = generation.current;
    try {
      const res = await api.getUpcoming(meetings[meetings.length - 1], section);
      if (requestGeneration !== generation.current) return;
      setMeetings((current) => {
        const seen = new Set(current.map((meeting) => meeting.id));
        return [...current, ...res.meetings.filter((meeting) => !seen.has(meeting.id))];
      });
      setTotal(res.count);
      setReachedEnd(!res.has_more);
      setError(null);
    } catch (err) {
      if (requestGeneration !== generation.current) return;
      setError(friendlyError(err, 'Could not load more events.'));
    } finally {
      if (requestGeneration === generation.current) { setLoadingMore(false); fetchingRef.current = false; }
    }
  };

  useEffect(() => {
    generation.current++;
    const saved = peekResponse<{meetings: Meeting[]; count:number}>(`/api/upcoming/?section=${section}`);
    setMeetings(saved?.meetings || []); setTotal(saved?.count || 0); setLoading(!saved); setLoadingMore(false); setReachedEnd(false);
    fetchingRef.current = false;
    loadSchedule(true);
    const stopPolling = pollWhileVisible(() => loadSchedule(false), 60000);
    const refresh = () => loadSchedule(false);
    window.addEventListener('cue:device-alarms-synced', refresh);
    window.addEventListener('cue:counts-changed', refresh);
    const clockInterval = setInterval(() => setNowMs(Date.now()), 10000);
    return () => {
      stopPolling();
      window.removeEventListener('cue:device-alarms-synced', refresh);
      window.removeEventListener('cue:counts-changed', refresh);
      clearInterval(clockInterval);
    };
  }, [section]);

  // Filtered list
  const filteredMeetings = useMemo(() => {
    const now = new Date(nowMs);
    const todayStr = now.toDateString();

    return meetings.filter((m) => {
      // Search match
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesTitle = m.title.toLowerCase().includes(q);
        const matchesLoc = m.location?.toLowerCase().includes(q);
        const matchesSender = m.sender?.toLowerCase().includes(q);
        if (!matchesTitle && !matchesLoc && !matchesSender) return false;
      }

      const mDate = m.starts_at ? new Date(m.starts_at) : null;
      if (!mDate) return activeTab === 'active';
      const completed = ['dismissed', 'missed'].includes(m.alarm_status || '') || (m.alarm_status !== 'snoozed' && !!m.is_completed);
      if (completed !== (activeTab === 'completed')) return false;

      if (activeTab === 'today') {
        return mDate.toDateString() === todayStr;
      }

      return true;
    }).sort((a, b) => {
      const aTime = new Date(a.alarm_status === 'snoozed' ? a.remind_at || a.starts_at : a.starts_at).getTime();
      const bTime = new Date(b.alarm_status === 'snoozed' ? b.remind_at || b.starts_at : b.starts_at).getTime();
      return activeTab === 'completed' ? bTime - aTime : aTime - bTime;
    });
  }, [meetings, searchQuery, activeTab, nowMs]);

  // Actions
  const handleToggleAlarm = async (alarmId: number) => {
    const meeting = meetings.find((m) => m.alarm_id === alarmId);
    if (meeting && meeting.starts_at && new Date(meeting.starts_at).getTime() < Date.now()) {
      showToast('Cannot activate alarm for an event that has already passed.', 'error');
      return;
    }

    try {
      const res = await api.toggleAlarm(alarmId);
      setMeetings((prev) =>
        prev.map((m) =>
          m.alarm_id === alarmId ? { ...m, alarm_active: !res.triggered, alarm_status: res.triggered ? 'dismissed' : 'scheduled' } : m
        )
      );
      showToast(res.message || 'Alarm updated', 'info');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to toggle alarm'), 'error');
    }
  };

  const handleSnooze = async (alarmId: number, minutes = 5) => {
    try {
      const res = await api.snoozeAlarm(alarmId, minutes);
      showToast(`Alarm snoozed by ${minutes} minutes`, 'success');
      loadSchedule(false);
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to snooze alarm'), 'error');
    }
  };

  const handleSaveEdit = async (
    meetingId: number,
    data: {
      title: string;
      starts_at: string;
      location: string;
      reminder_minutes?: number;
    use_default_lead?: boolean;
    reminder_uses_default?: boolean;
      reminder_tier?: string;
      custom_advance_interval?: string;
      custom_same_day_interval?: string;
    }
  ) => {
    try {
      const res = await api.editMeeting(meetingId, data);
      showToast(res.message || 'Meeting updated!', 'success');
      loadSchedule(false);
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to update meeting'), 'error');
      throw err;
    }
  };

  const handleDeleteMeeting = async (meetingId: number) => {
    try {
      const res = await api.deleteMeeting(meetingId);
      setMeetings((prev) => prev.filter((m) => m.id !== meetingId));
      setTotal((count) => Math.max(0, count - 1));
      showToast(res.message || 'Meeting deleted', 'info');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to delete meeting'), 'error');
    }
  };

  const handlePreviewChime = () => {
    playChimeSound();
    showToast('Playing an alarm sound preview', 'info');
  };

  const handleExportAll = () => {
    downloadIcs(filteredMeetings, 'cue-schedule.ics');
    showToast(`Exported ${filteredMeetings.length} event(s) to .ics`, 'success');
  };

  return (
    <div className="cue-page space-y-5">
      <PageHeader
        eyebrow="Your time"
        title="Schedule & alarms"
        description="Your events and alarms."
        icon={CalendarIcon}
        tone="sage"
      >
        <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:items-center">
          <button
            type="button"
            onClick={handlePreviewChime}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-100 px-3 py-2.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-200 sm:px-3.5 sm:font-semibold"
          >
            <Volume2 className="w-4 h-4 text-teal-700" />
            <span>Preview</span>
          </button>

          {filteredMeetings.length > 0 && (
            <button
              type="button"
              onClick={handleExportAll}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-teal-700 px-3 py-2.5 text-xs font-medium text-white transition-colors hover:bg-teal-800 sm:px-3.5 sm:font-semibold"
            >
              <Download className="w-4 h-4" />
              <span>Export</span>
            </button>
          )}
        </div>
      </PageHeader>

      {/* Filter Tabs & Search Bar */}
      <section className="flex flex-col items-stretch justify-between gap-3 border-b border-slate-200 pb-4 sm:flex-row sm:items-center">
        {/* Tabs */}
        <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl overflow-x-auto">
          {[
            { key: 'active', label: 'Active' },
            { key: 'today', label: 'Today' },
            { key: 'completed', label: 'Completed' },
          ].map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium transition-all ${
                activeTab === tab.key
                  ? 'bg-white text-teal-700 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Search */}
        <div className="relative flex-1 max-w-xs">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search events"
            className="w-full text-xs font-medium pl-9 pr-3 py-2 rounded-xl border border-slate-200 focus:outline-none focus:ring-4 focus:ring-teal-500/10 focus:border-teal-500 bg-slate-50 focus:bg-white transition-all"
          />
        </div>
      </section>

      {/* Event Cards Grid / List */}
      {meetings.length < total && <p className="hidden text-xs text-slate-500 sm:block">Showing {meetings.length} loaded events. Load more for the rest.</p>}
      {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-950"><span>{error}</span><button type="button" onClick={() => { api.retryNow(); loadSchedule(false); }} className="font-semibold underline">Retry</button></div>}
      <div className="space-y-3.5">
        {loading ? (
          Array(3)
            .fill(0)
            .map((_, i) => <MeetingCardSkeleton key={i} />)
        ) : filteredMeetings.length > 0 ? (
          <AnimatePresence>
            {filteredMeetings.map((meeting) => {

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

              const isPassed = meeting.starts_at
                ? new Date(meeting.starts_at).getTime() < nowMs
                : false;

              const isAlarmActive = meeting.alarm_active !== false && !isPassed;
              const countdown = ['snoozed', 'dismissed', 'missed', 'ringing'].includes(meeting.alarm_status || '') ? null : getCountdownBadge(meeting.starts_at, nowMs);

              return (
                <motion.div
                  key={meeting.id}
                  layout
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.95 }}
                  className={`rounded-2xl bg-white p-4 shadow-sm transition-shadow hover:shadow-md sm:p-5 ${isPassed ? 'opacity-75' : ''}`}
                >
                  <div className="flex flex-col items-stretch justify-between gap-3 lg:flex-row lg:items-center lg:gap-4">
                    {/* Left: WhatsApp/Email Avatar + Meeting Info */}
                    <div className="flex w-full min-w-0 flex-1 items-start gap-3 sm:gap-3.5">
                      {/* WhatsApp / Email Channel Icon Avatar on Left */}
                      <div className="mt-0.5 hidden h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600 sm:flex">
                        <ChannelIcon channel={meeting.channel} className="h-5 w-5" />
                      </div>

                      <div className="space-y-1.5 min-w-0 flex-1">
                        {/* Tags Row */}
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500">
                            <Sparkles className="w-3 h-3" />
                            {meeting.keyword || 'Meeting'}
                          </span>

                          {meeting.is_edited && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <Edit3 className="w-2.5 h-2.5" />
                              Edited
                            </span>
                          )}

                          {meeting.match_status === 'merged' && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <GitMerge className="w-3 h-3" /> {meeting.source_count || 2} sources
                            </span>
                          )}
                          {meeting.match_status === 'updated' && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <Edit3 className="w-3 h-3" /> Updated by message
                            </span>
                          )}
                          {meeting.match_status === 'conflict' && (
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
                              <ShieldAlert className="w-3 h-3" /> Same-start clash
                            </span>
                          )}

                          {meeting.sender && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <User className="w-3 h-3 text-slate-500" />
                              {meeting.sender}
                            </span>
                          )}

                          {meeting.group && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <Users className="w-3 h-3 text-indigo-500" />
                              {meeting.group}
                            </span>
                          )}
                        </div>

                        {/* Title */}
                        <h3 className="text-[15px] font-semibold leading-snug text-slate-900 sm:text-base sm:font-bold">
                          {meeting.title}
                        </h3>

                        {/* Date, Location Row */}
                        <div className="flex flex-col items-start gap-1.5 text-xs text-slate-600 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
                          <span className="inline-flex items-center gap-1 font-semibold text-teal-700">
                            <Clock className="w-3.5 h-3.5" />
                            {meeting.starts_at_display}
                          </span>

                          {meeting.location && (
                            <span className="inline-flex min-w-0 max-w-full items-start gap-1 font-normal text-slate-600">
                              <MapPin className="w-3.5 h-3.5 text-slate-400" />
                              <span className="min-w-0 break-words">{meeting.location}</span>
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Right: Top Row (Countdown + Alarm Toggle), Bottom Row (Actions) */}
                    <div className="flex w-full flex-shrink-0 flex-row flex-wrap items-center justify-between gap-2.5 border-t border-slate-100 pt-3 lg:w-auto lg:flex-col lg:items-end lg:border-0 lg:pt-0">
                      {/* Top sub-row: Time left to meeting countdown + Alarm activate/deactivate icon button */}
                      <div className="flex flex-wrap items-center gap-2">
                        {meeting.alarm_status && <span className="rounded-lg bg-teal-50 px-2.5 py-1 text-xs font-semibold capitalize text-teal-900">{meeting.alarm_status}</span>}
                        {countdown && (
                          <span className={`rounded-lg border px-2.5 py-1 text-xs font-semibold shadow-sm ${countdown.color}`}>
                            {countdown.label}
                          </span>
                        )}

                        {/* Alarm Activate/Deactivate Toggle Button (Icon only) */}
                        <button
                          type="button"
                          disabled={isPassed}
                          onClick={() => meeting.alarm_id && handleToggleAlarm(meeting.alarm_id)}
                          title={
                            isPassed
                              ? 'Event has passed (Alarm inactive)'
                              : isAlarmActive
                              ? 'Alarm Active (Click to Deactivate)'
                              : 'Alarm Inactive (Click to Activate)'
                          }
                          className={`p-1.5 rounded-xl transition-all flex-shrink-0 ${
                            isPassed
                              ? 'bg-slate-100 text-slate-300 border border-slate-200 cursor-not-allowed'
                              : isAlarmActive
                              ? 'bg-teal-600 text-white shadow-md shadow-teal-500/20 hover:bg-teal-700'
                              : 'bg-slate-100 text-slate-500 hover:bg-slate-200 border border-slate-200'
                          }`}
                        >
                          {isAlarmActive ? <Bell className="w-4 h-4" /> : <BellOff className="w-4 h-4 text-slate-400" />}
                        </button>
                      </div>

                      {/* Bottom sub-row: Actions (Join, Details, Edit) */}
                      <div className="flex flex-wrap items-center gap-2">
                        {linkUrl && (
                          isPassed ? (
                            <button
                              disabled
                              title="Event has passed"
                              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-400 opacity-60"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                              <span>Passed</span>
                            </button>
                          ) : (
                            <a
                              href={linkUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-emerald-700"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                              <span>Join</span>
                            </a>
                          )
                        )}

                        {/* Details Modal Trigger */}
                        <button
                          type="button"
                          onClick={() => setSelectedDetailsMeeting(meeting)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-200"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>Details</span>
                        </button>

                        {/* Edit Modal Trigger */}
                        <button
                          type="button"
                          onClick={() => setEditingMeeting(meeting)}
                          title="Edit Meeting & Alarm"
                          className="p-1.5 rounded-xl text-slate-500 hover:text-teal-700 hover:bg-teal-50 transition-colors"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        ) : !error && (
          <div className="space-y-3 rounded-2xl bg-white p-8 text-center shadow-sm sm:p-12">
            <div className="w-14 h-14 rounded-2xl bg-white text-sky-700 flex items-center justify-center mx-auto shadow-sm">
              <CalendarIcon className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              {meetings.length ? 'No matching events' : 'No events yet'}
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              Confirm an inbox event to schedule it.
            </p>
          </div>
        )}
      </div>
      {!reachedEnd && meetings.length < total && <button type="button" disabled={loadingMore} onClick={loadMore} className="w-full rounded-lg bg-white py-3 text-sm font-semibold text-teal-800 shadow-sm hover:bg-slate-50 disabled:opacity-50">{loadingMore ? 'Loading…' : `Load more events (${meetings.length} of ${total})`}</button>}

      {/* Details Modal */}
      <MeetingDetailsModal
        meeting={selectedDetailsMeeting}
        isOpen={!!selectedDetailsMeeting}
        onClose={() => {
          setSelectedDetailsMeeting(null);
          if (searchParams.has('meeting')) { const next = new URLSearchParams(searchParams); next.delete('meeting'); setSearchParams(next, { replace: true }); }
        }}
        onEdit={(m) => setEditingMeeting(m)}
        onDelete={handleDeleteMeeting}
        onToggleAlarm={handleToggleAlarm}
        onSnooze={handleSnooze}
        onExportIcs={(m) => downloadIcs([m], `${m.title.replace(/[^a-zA-Z0-9]/g, '_')}.ics`)}
      />

      {/* Edit Modal */}
      <EditMeetingModal
        meeting={editingMeeting}
        isOpen={!!editingMeeting}
        onClose={() => setEditingMeeting(null)}
        onSave={handleSaveEdit}
      />
    </div>
  );
};

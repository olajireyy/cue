import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Calendar as CalendarIcon,
  Clock,
  MapPin,
  Download,
  ExternalLink,
  Bell,
  User,
  Users,
  Sparkles,
  Inbox,
} from 'lucide-react';
import { api } from '../services/api';
import { Meeting } from '../types';
import { MeetingCardSkeleton } from '../components/Skeletons';
import { useToast } from '../hooks/useToast';
import { PageHeader } from '../components/PageHeader';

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

  let icsContent = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Cue//Automated Schedule//EN',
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
      `LOCATION:${m.location || 'Online'}`,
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

export const UpcomingPage: React.FC = () => {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);
  const { showToast } = useToast();

  useEffect(() => {
    let active = true;

    const loadUpcoming = (isInitial = false) => {
      api
        .getUpcoming()
        .then((res) => {
          if (active) {
            setMeetings(res.meetings || []);
            if (isInitial) setLoading(false);
          }
        })
        .catch(() => {
          if (active && isInitial) setLoading(false);
        });
    };

    loadUpcoming(true);
    const interval = setInterval(() => loadUpcoming(false), 4000);

    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  const handleExportAll = () => {
    downloadIcs(meetings, 'cue-all-upcoming-events.ics');
    showToast('Downloaded calendar .ics file!', 'success');
  };

  const handleExportSingle = (m: Meeting) => {
    downloadIcs([m], `${m.title.replace(/[^a-zA-Z0-9]/g, '_')}.ics`);
    showToast(`Exported "${m.title}" to .ics`, 'success');
  };

  return (
    <div className="cue-page space-y-5">
      <PageHeader eyebrow="Your time" title="Upcoming schedule" description="Confirmed meetings and their active reminder plans." icon={CalendarIcon} tone="sage">
        {meetings.length > 0 && (
          <button
            onClick={handleExportAll}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-300 hover:bg-emerald-200 text-emerald-950 font-black text-xs transition-all"
          >
            <Download className="w-4 h-4" />
            <span>Export Calendar (.ics)</span>
          </button>
        )}
      </PageHeader>

      {/* Confirmed Meetings Timeline Cards */}
      <div className="space-y-4">
        {loading ? (
          Array(3)
            .fill(0)
            .map((_, i) => <MeetingCardSkeleton key={i} />)
        ) : meetings.length > 0 ? (
          meetings.map((meeting) => {
            const theme = meeting.keyword_theme || {
              bg: '#EFF6FF',
              color: '#1D4ED8',
              border: '#BFDBFE',
            };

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

            return (
              <div
                key={meeting.id}
                className="bg-white rounded-[1.5rem] p-5 border border-slate-200/80 shadow-sm hover:-translate-y-0.5 hover:border-teal-200 hover:shadow-lg transition-all space-y-3"
              >
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                  <div className="flex items-start gap-3.5 flex-1 min-w-0">
                    <div className="w-10 h-10 rounded-xl bg-teal-600 text-white font-bold text-xs flex items-center justify-center flex-shrink-0 shadow-md shadow-teal-500/20 mt-0.5">
                      <CalendarIcon className="w-5 h-5" />
                    </div>

                    <div className="space-y-1.5 flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          style={{
                            backgroundColor: theme.bg,
                            color: theme.color,
                            borderColor: theme.border,
                          }}
                          className="text-xs font-bold px-2.5 py-0.5 rounded-md border inline-flex items-center gap-1"
                        >
                          <Sparkles className="w-3 h-3" />
                          {meeting.keyword || 'Meeting'}
                        </span>

                        {meeting.sender && (
                          <span className="text-xs font-bold text-slate-800 bg-slate-100 px-2 py-0.5 rounded-md border border-slate-200 inline-flex items-center gap-1">
                            <User className="w-3 h-3 text-slate-500" />
                            {meeting.sender}
                          </span>
                        )}

                        {meeting.group && (
                          <span className="text-xs font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-full border border-indigo-200 inline-flex items-center gap-1">
                            <Users className="w-3 h-3 text-indigo-500" />
                            {meeting.group}
                          </span>
                        )}

                        <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 inline-flex items-center gap-1">
                          <Bell className="w-2.5 h-2.5 text-emerald-600" />
                          Alarm Active
                        </span>
                      </div>

                      <h3 className="text-base font-extrabold text-slate-900 truncate">
                        {meeting.title}
                      </h3>

                      <div className="flex items-center gap-3 text-xs text-slate-600 flex-wrap">
                        <span className="font-bold text-teal-700 inline-flex items-center gap-1">
                          <Clock className="w-3.5 h-3.5" />
                          {meeting.starts_at_display}
                        </span>
                        {meeting.location && (
                          <span className="inline-flex items-center gap-1 text-slate-500 truncate max-w-xs">
                            <MapPin className="w-3.5 h-3.5 text-slate-400" />
                            {meeting.location}
                          </span>
                        )}
                        <span>&bull;</span>
                        <span className="text-slate-400 font-medium">
                          {meeting.channel || meeting.source}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Actions: Join & Export */}
                  <div className="flex items-center gap-2 flex-shrink-0 w-full sm:w-auto justify-end">
                    {linkUrl && (
                      <a
                        href={linkUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-700 font-bold text-xs border border-emerald-200 transition-colors"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                        <span>Join Call</span>
                      </a>
                    )}

                    <button
                      onClick={() => handleExportSingle(meeting)}
                      title="Download .ics Calendar File"
                      className="p-2 rounded-xl text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 transition-colors"
                    >
                      <Download className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })
        ) : (
          <div className="bg-[#e9f4ff] rounded-[1.75rem] border border-sky-200/70 p-12 text-center space-y-3">
            <div className="w-14 h-14 rounded-2xl bg-white text-sky-700 flex items-center justify-center mx-auto shadow-sm">
              <CalendarIcon className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">
              No Upcoming Meetings Confirmed Yet
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              Check your pending events in your Inbox and confirm them to automatically schedule audio alarms.
            </p>
            <div className="pt-2">
              <Link
                to="/inbox"
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-md shadow-teal-500/20 transition-all"
              >
                <Inbox className="w-4 h-4" />
                <span>Go to Inbox</span>
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

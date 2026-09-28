import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowUpRight,
  AlertCircle,
  Bell,
  CalendarDays,
  Check,
  ChevronRight,
  Clock3,
  Inbox,
  MessageSquareText,
} from 'lucide-react';
import { useDashboardStats } from '../hooks/useDashboardStats';
import { ChannelIcon, EmailIcon, WhatsAppIcon } from '../components/ChannelIcon';
import { DashboardSkeleton } from '../components/DashboardSkeleton';

const sourceTone = (source: string) => {
  if (source === 'WhatsApp') return 'bg-emerald-100 text-emerald-800';
  if (source === 'Email') return 'bg-rose-100 text-rose-800';
  return 'bg-sky-100 text-sky-800';
};

export const DashboardPage: React.FC = () => {
  const { stats, loading, error, refetch } = useDashboardStats();
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const firstName = (stats?.user?.display_name || 'Cue user').split(' ')[0];
  const timeline = [...(stats?.today_timeline || [])].sort(
    (a, b) => Number(a.status === 'ended') - Number(b.status === 'ended'),
  );
  const nextEvent = timeline[0];
  const reviewRate = stats?.accuracy?.rate;
  const reviewAngle = reviewRate == null ? 0 : Math.max(0, Math.min(100, reviewRate)) * 3.6;
  const pendingTotal = (stats?.pending_count || 0) + (stats?.needs_review_count || 0);

  if (loading && !stats) return <DashboardSkeleton />;
  if (!stats) return (
    <section role="alert" className="flex min-h-[45vh] flex-col items-center justify-center rounded-[2rem] border border-slate-200/70 bg-white px-6 py-12 text-center shadow-sm">
      <div className="grid h-14 w-14 place-items-center rounded-2xl bg-amber-50 text-amber-600"><AlertCircle className="h-6 w-6" /></div>
      <h1 className="mt-5 text-xl font-black tracking-tight text-slate-950">Your dashboard couldn’t load</h1>
      <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">{error || 'Please try again in a moment.'}</p>
      <button type="button" onClick={refetch} className="mt-6 rounded-xl bg-teal-700 px-5 py-3 text-sm font-bold text-white transition hover:bg-teal-800">Try again</button>
    </section>
  );

  return (
    <div className="space-y-5 pb-8">
      {error && <div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"><span>Updates are paused. Showing your last loaded dashboard.</span><button type="button" onClick={refetch} className="font-bold underline underline-offset-4">Retry</button></div>}
      <section className="relative overflow-hidden rounded-[2rem] bg-[#101b2d] px-6 py-7 text-white shadow-xl shadow-slate-900/10 sm:px-8 sm:py-9">
        <div className="cue-orb cue-orb-one" />
        <div className="cue-orb cue-orb-two" />
        <div className="relative grid gap-8 lg:grid-cols-[1.4fr_0.9fr] lg:items-end">
          <div>
            <div className="mb-7 flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.22em] text-teal-300">
              <span className="h-2 w-2 rounded-full bg-teal-300 shadow-[0_0_16px_rgba(94,234,212,.8)]" />
              Cue command centre
            </div>
            <p className="text-sm font-medium text-slate-300">{greeting}, {firstName}</p>
            <h1 className="mt-2 max-w-2xl text-3xl font-black leading-[1.08] tracking-[-0.035em] sm:text-5xl">
              Keep the important part.<br />Leave the noise behind.
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300">
              Cue watches connected messages, holds uncertain details for review, and schedules only what it can place in time.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="border-l border-white/20 py-2 pl-4">
              <div className="flex items-center gap-2 text-xs text-slate-300"><WhatsAppIcon className="h-4 w-4 text-[#25D366]" title="WhatsApp" /> WhatsApp</div>
              <div className="mt-3 text-sm font-bold">{stats?.whatsapp?.connected ? 'Listening' : 'Not linked'}</div>
            </div>
            <div className="border-l border-white/20 py-2 pl-4">
              <div className="flex items-center gap-2 text-xs text-slate-300"><EmailIcon className="h-4 w-4 text-rose-400" title="Email" /> Email</div>
              <div className="mt-3 text-sm font-bold">{stats?.email_connected ? 'Listening' : 'Not linked'}</div>
            </div>
            <Link to="/integrations" className="col-span-2 flex items-center justify-between rounded-2xl bg-teal-300 px-4 py-3 text-sm font-extrabold text-slate-950 transition hover:bg-teal-200">
              Manage sources <ArrowUpRight className="h-4 w-4" />
            </Link>
            <Link to="/scan" className="col-span-2 flex items-center justify-between rounded-2xl border border-white/25 px-4 py-3 text-sm font-bold text-white transition hover:bg-white/10">Scan message <MessageSquareText className="h-4 w-4" /></Link>
          </div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3">
        {[
          { label: 'Messages captured', value: stats?.total_scanned ?? 0, icon: MessageSquareText },
          { label: 'Waiting for review', value: pendingTotal, icon: Inbox },
          { label: 'Active reminders', value: stats?.active_alarms_count ?? 0, icon: Bell },
        ].map(({ label, value, icon: Icon }, index) => (
          <motion.div key={label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.05 }} className="flex items-center gap-4 rounded-2xl bg-white p-4 shadow-sm">
            <div className="grid h-11 w-11 place-items-center rounded-xl bg-slate-100 text-slate-600"><Icon className="h-5 w-5" /></div>
            <div><div className="text-2xl font-black tracking-tight text-slate-950">{loading ? '–' : value}</div><div className="text-xs font-semibold text-slate-500">{label}</div></div>
          </motion.div>
        ))}
      </section>

      <section className="grid gap-5 xl:grid-cols-[1.65fr_1fr]">
        <div className="overflow-hidden rounded-2xl bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400">Your signal</p>
              <h2 className="mt-1 text-lg font-black tracking-tight text-slate-950">Next up</h2>
            </div>
            <Link to="/schedule" className="grid h-9 w-9 place-items-center rounded-full bg-slate-100 text-slate-700 transition hover:bg-slate-200" aria-label="Open full schedule"><ArrowUpRight className="h-4 w-4" /></Link>
          </div>

          {nextEvent ? (
            <div className="grid sm:grid-cols-[190px_1fr]">
              <div className="flex min-h-44 flex-col justify-between bg-slate-100 p-6">
                <CalendarDays className="h-7 w-7 text-orange-700" />
                <div><div className="text-3xl font-black tracking-[-0.04em] text-slate-950">{nextEvent.time_str}</div><div className="mt-1 text-xs font-bold text-orange-800">{nextEvent.countdown_badge || 'On your schedule'}</div></div>
              </div>
              <div className="flex min-w-0 flex-col justify-center p-6 sm:p-7">
                <span className={`w-fit rounded-full px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-wider ${nextEvent.status === 'confirmed' ? 'bg-teal-100 text-teal-800' : 'bg-amber-100 text-amber-800'}`}>{nextEvent.status}</span>
                <h3 className="mt-3 text-2xl font-black tracking-tight text-slate-950">{nextEvent.title}</h3>
                <p className="mt-2 text-sm text-slate-500">{nextEvent.starts_at_display}{nextEvent.location ? ` · ${nextEvent.location}` : ''}</p>
                {(nextEvent.sender || nextEvent.group) && <p className="mt-4 text-xs font-semibold text-slate-400">From {[nextEvent.sender, nextEvent.group].filter(Boolean).join(' · ')}</p>}
              </div>
            </div>
          ) : (
            <div className="grid min-h-52 place-items-center px-6 text-center"><div><CalendarDays className="mx-auto h-8 w-8 text-slate-300" /><p className="mt-3 font-bold text-slate-700">Your schedule is clear</p><p className="mt-1 text-sm text-slate-400">New timed events will appear here.</p></div></div>
          )}

          {timeline.length > 1 && (
            <div className="border-t border-slate-100 px-5 py-2 sm:px-6">
              {timeline.slice(1, 5).map((item) => (
                <div key={item.id} className="flex items-center gap-4 border-b border-slate-100 py-3 last:border-0">
                  <div className="w-20 text-xs font-black text-slate-700">{item.time_str}</div>
                  <div className={`h-2 w-2 rounded-full ${item.status === 'ended' ? 'bg-slate-300' : 'bg-teal-500'}`} />
                  <div className="min-w-0 flex-1 truncate text-sm font-bold text-slate-800">{item.title}</div>
                  <div className="hidden text-xs text-slate-400 sm:block">{item.countdown_badge}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-5">
          <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-center gap-5">
              <div className="grid h-24 w-24 flex-none place-items-center rounded-full" style={{ background: `conic-gradient(#0f766e ${reviewAngle}deg, #e2e8f0 ${reviewAngle}deg)` }}>
                <div className="grid h-[72px] w-[72px] place-items-center rounded-full bg-white text-xl font-black text-slate-950">{stats?.accuracy?.display || '—'}</div>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-teal-700">Review accuracy</p>
                <h2 className="mt-1 text-lg font-black text-slate-950">Real feedback only</h2>
                <p className="mt-1 text-xs leading-5 text-slate-500">{stats?.accuracy?.sublabel || 'No reviewed detections yet'}</p>
              </div>
            </div>
            <div className="mt-5 grid grid-cols-3 gap-2 border-t border-slate-100 pt-4 text-center">
              <div><div className="font-black text-teal-700">{stats?.accuracy?.accepted || 0}</div><div className="text-[10px] font-bold text-slate-400">Exact</div></div>
              <div><div className="font-black text-amber-700">{stats?.accuracy?.corrected || 0}</div><div className="text-[10px] font-bold text-slate-400">Corrected</div></div>
              <div><div className="font-black text-rose-700">{stats?.accuracy?.rejected || 0}</div><div className="text-[10px] font-bold text-slate-400">Rejected</div></div>
            </div>
          </div>

          <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-start justify-between gap-3">
              <div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-sky-700">Needs review</p><h2 className="mt-1 text-lg font-black text-slate-950">Messages to check</h2></div>
              <span className="rounded-full bg-white px-2.5 py-1 text-xs font-black text-sky-800">{stats?.needs_review_count || 0}</span>
            </div>
            <div className="mt-4 space-y-3">
              {(stats?.needs_review_messages || []).slice(0, 2).map((message) => (
                <div key={message.id} className="border-b border-slate-100 py-3 last:border-0">
                  <div className="flex items-center justify-between gap-3 text-[10px] font-bold uppercase tracking-wider text-slate-400"><span>{message.channel} · {message.sender}</span><span>{message.received_at_relative}</span></div>
                  <p className="mt-2 line-clamp-2 text-xs leading-5 text-slate-700">“{message.body}”</p>
                </div>
              ))}
              {!stats?.needs_review_messages?.length && <div className="flex items-center gap-2 py-3 text-xs font-semibold text-slate-600"><Check className="h-4 w-4 text-teal-600" /> No messages waiting for review.</div>}
              {!!stats?.needs_review_messages?.length && <Link to="/inbox?tab=review" className="inline-flex text-xs font-bold text-sky-800 hover:underline">View review messages</Link>}
            </div>
          </div>
        </div>
      </section>

      <section>
        <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-6">
          <div className="mb-4 flex items-center justify-between">
            <div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">Recent</p><h2 className="mt-1 text-lg font-black text-slate-950">What Cue detected</h2></div>
            <Link to="/inbox" className="flex items-center gap-1 text-xs font-extrabold text-teal-700">Review inbox <ChevronRight className="h-4 w-4" /></Link>
          </div>
          <div className="divide-y divide-slate-100">
            {(stats?.recent_detections || []).slice(0, 4).map((item) => (
              <div key={item.id} className="flex items-center gap-3 py-3.5">
                <div className={`grid h-9 w-9 flex-none place-items-center rounded-xl ${sourceTone(item.source_label)}`}><ChannelIcon channel={item.source_label} className="h-4 w-4" /></div>
                <div className="min-w-0 flex-1"><p className="truncate text-sm font-extrabold text-slate-900">{item.title}</p><p className="mt-0.5 text-xs text-slate-400">{item.starts_at_display} · {item.review_label}</p></div>
                <Clock3 className="h-4 w-4 text-slate-300" />
              </div>
            ))}
            {!stats?.recent_detections?.length && <p className="py-8 text-center text-sm text-slate-400">No detections yet.</p>}
          </div>
        </div>
      </section>
    </div>
  );
};

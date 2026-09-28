import { Bell, CalendarDays, Inbox, MessageSquareText } from 'lucide-react';

const Placeholder = ({ className = '', dark = false }: { className?: string; dark?: boolean }) => (
  <div className={`cue-loading-placeholder rounded-lg ${dark ? 'bg-white/10' : 'bg-slate-100'} ${className}`} />
);

export const DashboardSkeleton = () => (
  <div role="status" aria-label="Loading your dashboard" className="space-y-5 pb-8">
    <span className="sr-only">Loading your messages, schedule, and reminders.</span>
    <div aria-hidden="true" className="space-y-5">
      <section className="relative overflow-hidden rounded-[2rem] bg-[#101b2d] px-6 py-7 text-white shadow-xl shadow-slate-900/10 sm:px-8 sm:py-9">
        <div className="cue-orb cue-orb-one" />
        <div className="cue-orb cue-orb-two" />
        <div className="relative grid gap-8 lg:grid-cols-[1.4fr_0.9fr] lg:items-end">
          <div>
            <div className="mb-7 flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.22em] text-teal-300">
              <span className="h-2 w-2 rounded-full bg-teal-300 motion-safe:animate-pulse" />
              Cue command centre
            </div>
            <Placeholder dark className="h-5 w-40" />
            <div className="mt-3 space-y-3">
              <Placeholder dark className="h-8 w-11/12 sm:h-12" />
              <Placeholder dark className="h-8 w-3/4 sm:h-12" />
            </div>
            <div className="mt-5 space-y-2">
              <Placeholder dark className="h-3 w-full max-w-lg" />
              <Placeholder dark className="h-3 w-2/3" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {['WhatsApp', 'Email'].map(source => (
              <div key={source} className="border-l border-white/20 py-2 pl-4">
                <p className="text-xs text-slate-300">{source}</p>
                <Placeholder dark className="mt-3 h-5 w-20" />
              </div>
            ))}
            <div className="col-span-2 flex h-11 items-center justify-center gap-2 rounded-2xl border border-teal-300/15 bg-teal-300/10 text-xs font-semibold text-teal-200">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-300 motion-safe:animate-pulse" />
              Bringing your day into view
            </div>
            <Placeholder dark className="col-span-2 h-11 rounded-2xl" />
          </div>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3">
        {[
          { label: 'Messages captured', icon: MessageSquareText },
          { label: 'Waiting for review', icon: Inbox },
          { label: 'Active reminders', icon: Bell },
        ].map(({ label, icon: Icon }) => (
          <div key={label} className="flex items-center gap-4 rounded-2xl bg-white p-4 shadow-sm">
            <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-400"><Icon className="h-5 w-5" /></div>
            <div className="min-w-0"><Placeholder className="mb-2 h-6 w-12" /><p className="text-xs font-semibold text-slate-500">{label}</p></div>
          </div>
        ))}
      </section>

      <section className="grid gap-5 xl:grid-cols-[1.65fr_1fr]">
        <div className="overflow-hidden rounded-2xl bg-white shadow-sm">
          <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
            <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400">Your signal</p>
            <h2 className="mt-1 text-lg font-black tracking-tight text-slate-950">Next up</h2>
          </div>
          <div className="grid sm:grid-cols-[190px_1fr]">
            <div className="flex min-h-44 flex-col justify-between bg-slate-50 p-6">
              <CalendarDays className="h-7 w-7 text-slate-300" />
              <div><Placeholder className="h-8 w-28" /><Placeholder className="mt-2 h-3 w-20" /></div>
            </div>
            <div className="space-y-4 p-6 sm:p-7"><Placeholder className="h-5 w-20 rounded-full" /><Placeholder className="h-6 w-4/5" /><Placeholder className="h-3 w-3/5" /><Placeholder className="h-3 w-2/5" /></div>
          </div>
          <div className="space-y-5 border-t border-slate-100 p-6">
            {[0, 1, 2].map(row => <div key={row} className="flex gap-5"><Placeholder className="h-4 w-16 shrink-0" /><Placeholder className="h-4 w-3/5" /></div>)}
          </div>
        </div>
        <div className="space-y-5">
          <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-center gap-5">
              <div className="cue-loading-placeholder h-24 w-24 shrink-0 rounded-full border-[12px] border-slate-100" />
              <div className="flex-1 space-y-3"><Placeholder className="h-3 w-24" /><Placeholder className="h-5 w-4/5" /><Placeholder className="h-3 w-full" /></div>
            </div>
            <div className="mt-5 grid grid-cols-3 gap-4 border-t border-slate-100 pt-4">{[0, 1, 2].map(item => <Placeholder key={item} className="mx-auto h-9 w-12" />)}</div>
          </div>
          <div className="space-y-5 rounded-2xl bg-white p-5 shadow-sm sm:p-6">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-sky-700">Needs review</p>
            <Placeholder className="h-5 w-40" />
            <Placeholder className="h-3 w-full" /><Placeholder className="h-3 w-3/4" />
          </div>
        </div>
      </section>

      <section className="rounded-2xl bg-white p-5 shadow-sm sm:p-6">
        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">Recent</p>
        <h2 className="mt-1 text-lg font-black text-slate-950">What Cue detected</h2>
        <div className="mt-4 divide-y divide-slate-100">
          {[0, 1, 2].map(row => <div key={row} className="flex items-center gap-3 py-3.5"><Placeholder className="h-9 w-9 shrink-0 rounded-xl" /><div className="flex-1 space-y-2"><Placeholder className="h-4 w-1/2" /><Placeholder className="h-3 w-1/3" /></div></div>)}
        </div>
      </section>
    </div>
  </div>
);

import { Bell, CalendarDays, Inbox, MessageSquareText } from 'lucide-react';

const Placeholder = ({ className = '', dark = false }: { className?: string; dark?: boolean }) => (
  <div className={`cue-loading-placeholder rounded-lg ${dark ? 'bg-white/10' : 'bg-slate-100'} ${className}`} />
);

export const DashboardSkeleton = () => (
  <div role="status" aria-label="Loading your dashboard" className="space-y-5 pb-8">
    <span className="sr-only">Loading your messages, schedule, and reminders.</span>
    <div aria-hidden="true" className="space-y-5">
      <section className="relative overflow-hidden rounded-2xl bg-[#101b2d] px-5 py-5 text-white shadow-xl shadow-slate-900/10 sm:px-7 sm:py-6">
        <div className="cue-orb cue-orb-one" />
        <div className="cue-orb cue-orb-two" />
        <div className="relative grid gap-5 lg:grid-cols-[1fr_auto] lg:items-center">
          <div>
            <Placeholder dark className="h-3 w-24" />
            <Placeholder dark className="mt-2 h-8 w-36" />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {['WhatsApp', 'Email'].map(source => (
              <div key={source} className="rounded-xl bg-white/10 px-3 py-2.5">
                <p className="text-xs text-slate-300">{source}</p>
                <Placeholder dark className="mt-2 h-3 w-16" />
              </div>
            ))}
            <Placeholder dark className="h-11 rounded-xl" />
            <Placeholder dark className="h-11 rounded-xl" />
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

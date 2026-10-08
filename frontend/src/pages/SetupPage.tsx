import { friendlyError } from '../services/friendlyError';
import React, { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ArrowRight, Check, ClipboardPaste, Link2, Sparkles, SlidersHorizontal } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
const actionClass = 'inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-sm font-bold text-white transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50';

export const SetupPage: React.FC<{ sourceConnected: boolean }> = ({ sourceConnected }) => {
  const { user, updateOnboarding } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sourceReady = sourceConnected || user?.onboarding_manual;
  const ready = sourceReady && user?.rules_reviewed;

  const save = async (action: 'manual' | 'complete') => {
    setBusy(true);
    setError('');
    try {
      await updateOnboarding(action);
      if (action === 'manual') navigate('/rules');
    } catch (err) {
      setError(friendlyError(err, 'Could not save setup. Please retry.'));
    } finally {
      setBusy(false);
    }
  };

  if (user?.onboarding_completed !== false) return <Navigate to={user?.onboarding_manual ? '/scan' : '/'} replace />;

  return (
    <div className="cue-page mx-auto max-w-5xl space-y-5 pb-8">
      <header className="relative overflow-hidden rounded-[1.75rem] bg-[#10282c] px-6 py-8 text-white sm:px-9 sm:py-10">
        <div className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-teal-300/15 blur-3xl" />
        <div className="relative"><span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-teal-100"><Sparkles className="h-3.5 w-3.5" /> Getting started</span>
          <h1 className="mt-5 max-w-xl text-3xl font-black tracking-tight sm:text-4xl">Make Cue yours</h1>
          <p className="mt-3 max-w-xl text-sm leading-6 text-slate-200">Choose how messages arrive, then tell Cue what to look for. You can change everything later.</p>
          <div className="mt-6 flex items-center gap-3" aria-label={`${Number(!!sourceReady) + Number(!!user?.rules_reviewed)} of 2 setup steps complete`}><div className={`h-1.5 flex-1 rounded-full ${sourceReady ? 'bg-teal-300' : 'bg-white/25'}`} /><div className={`h-1.5 flex-1 rounded-full ${user?.rules_reviewed ? 'bg-teal-300' : 'bg-white/25'}`} /><span className="text-xs font-semibold text-teal-100">{Number(!!sourceReady) + Number(!!user?.rules_reviewed)}/2</span></div>
        </div>
      </header>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-[1.5rem] border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex items-start justify-between gap-3"><span className="grid h-11 w-11 place-items-center rounded-2xl bg-teal-50 text-teal-800"><Link2 className="h-5 w-5" /></span><span className={`rounded-full px-3 py-1 text-xs font-bold ${sourceReady ? 'bg-teal-100 text-teal-800' : 'bg-slate-100 text-slate-600'}`}>{sourceReady ? 'Done' : 'Step 1'}</span></div>
          <h2 className="mt-5 text-xl font-bold tracking-tight">Choose a message source</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">Connect email or WhatsApp for automatic detection, or start by pasting a message yourself.</p>
          <div className="mt-6 flex flex-col gap-2 sm:flex-row lg:flex-col xl:flex-row"><Link to="/integrations" className={actionClass}>{sourceConnected ? 'Manage connections' : 'Connect a source'}<ArrowRight className="h-4 w-4" /></Link><button type="button" disabled={busy} onClick={() => void save('manual')} className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"><ClipboardPaste className="h-4 w-4" />Paste messages instead</button></div>
          {sourceReady && <p role="status" className="mt-4 flex items-center gap-2 text-xs font-semibold text-teal-800"><Check className="h-4 w-4" />{sourceConnected ? 'Your source is connected.' : 'Manual scanning is ready.'}</p>}
        </section>
        <section className="rounded-[1.5rem] border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex items-start justify-between gap-3"><span className="grid h-11 w-11 place-items-center rounded-2xl bg-amber-50 text-amber-800"><SlidersHorizontal className="h-5 w-5" /></span><span className={`rounded-full px-3 py-1 text-xs font-bold ${user?.rules_reviewed ? 'bg-teal-100 text-teal-800' : 'bg-slate-100 text-slate-600'}`}>{user?.rules_reviewed ? 'Done' : 'Step 2'}</span></div>
          <h2 className="mt-5 text-xl font-bold tracking-tight">Review detection words</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">Keep the starting words or adjust what Cue notices. Reminder timing and sounds live in Settings.</p>
          <Link to="/rules" className="mt-6 inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-bold text-slate-800 transition hover:bg-slate-50">{user?.rules_reviewed ? 'Edit detection words' : 'Review detection words'}<ArrowRight className="h-4 w-4" /></Link>
        </section>
      </div>
      {error && <p role="alert" className="rounded-xl bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between sm:px-6"><p className="text-sm font-medium text-slate-600">{ready ? 'You’re ready to start.' : 'Finish both steps to continue.'}</p><button type="button" disabled={!ready || busy} onClick={() => void save('complete')} className={actionClass}>{busy ? 'Saving…' : user?.onboarding_manual ? 'Scan my first message' : 'Open my dashboard'}<ArrowRight className="h-4 w-4" /></button></div>
    </div>
  );
};

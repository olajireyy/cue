import React, { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ArrowRight, Check, ClipboardPaste, Link2, Sparkles } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { PageHeader } from '../components/PageHeader';

const actionClass = 'inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-3 text-sm font-bold text-white hover:bg-teal-800 disabled:opacity-50';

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
      setError(err instanceof Error ? err.message : 'Could not save setup. Please retry.');
    } finally {
      setBusy(false);
    }
  };

  if (user?.onboarding_completed !== false) return <Navigate to={user?.onboarding_manual ? '/scan' : '/'} replace />;

  return (
    <div className="cue-page mx-auto max-w-4xl space-y-6">
      <PageHeader eyebrow="Welcome to Cue" title="Set up Cue" description="Connect a source and review your rules." icon={Sparkles} tone="sage" />
      <section className="overflow-hidden rounded-2xl bg-[#101b2d] p-5 text-white sm:rounded-3xl sm:p-8">
        <div className="flex items-center gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-teal-300 text-sm font-bold text-slate-950">{sourceReady ? <Check className="h-4 w-4" aria-label="Complete" /> : '1'}</span><h2 className="text-xl font-bold">Choose a message source</h2></div>
        <p className="mt-3 hidden text-sm text-slate-300 sm:block">Connect an account, or start by pasting a message.</p>
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          <Link to="/integrations" className="flex items-center justify-center gap-2 rounded-xl bg-teal-300 px-4 py-3 text-sm font-bold text-slate-950 hover:bg-teal-200"><Link2 className="h-4 w-4" />{sourceConnected ? 'Manage connected sources' : 'Connect email or WhatsApp'}</Link>
          <button type="button" disabled={busy} onClick={() => void save('manual')} className="flex items-center justify-center gap-2 rounded-xl border border-white/25 px-4 py-3 text-sm font-bold hover:bg-white/10 disabled:opacity-50"><ClipboardPaste className="h-4 w-4" />Paste a message instead</button>
        </div>
        {sourceReady && <p role="status" className="mt-4 text-sm text-teal-200">{sourceConnected ? 'Your source is connected.' : 'You’ll start by pasting messages. Connect an account anytime in Integrations.'}</p>}
      </section>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:rounded-3xl sm:p-8">
        <div className="flex items-center gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-teal-50 text-sm font-bold text-teal-800">{user?.rules_reviewed ? <Check className="h-4 w-4" aria-label="Complete" /> : '2'}</span><h2 className="text-xl font-bold">Review your detection rules</h2></div>
        <p className="mt-3 hidden text-sm text-slate-500 sm:block">Keep the defaults or adjust what Cue detects.</p>
        <Link to="/rules" className={`${actionClass} mt-5`}>{user?.rules_reviewed ? 'Edit rules' : 'Review and edit rules'}<ArrowRight className="h-4 w-4" /></Link>
      </section>
      {error && <p role="alert" className="rounded-xl bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-slate-500">{ready ? 'Ready to go.' : 'Complete both steps.'}</p>
        <button type="button" disabled={!ready || busy} onClick={() => void save('complete')} className={actionClass}>{busy ? 'Saving…' : user?.onboarding_manual ? 'Finish and scan a message' : 'Open my dashboard'}<ArrowRight className="h-4 w-4" /></button>
      </div>
    </div>
  );
};

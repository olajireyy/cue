import React, { useEffect, useMemo, useState } from 'react';
import { BellRing, Check, ChevronRight, Inbox, Link2, Sparkles, X } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import type { UserProfile } from '../types';
import { usePushNotifications } from '../hooks/usePushNotifications';
import { enableNativeAlarms, isNativeApp, nativeAlarmStatus } from '../services/nativeAlarms';

interface Props {
  user?: UserProfile;
  whatsappConnected: boolean;
  emailConnected: boolean;
}

export const Onboarding: React.FC<Props> = ({ user, whatsappConnected, emailConnected }) => {
  const navigate = useNavigate();
  const push = usePushNotifications();
  const storageKey = useMemo(() => `cue:onboarding:${user?.id || user?.username || 'user'}`, [user]);
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [enabling, setEnabling] = useState(false);
  const [nativeEnabled, setNativeEnabled] = useState(false);

  useEffect(() => {
    setOpen(localStorage.getItem(storageKey) !== 'complete');
    if (isNativeApp) void nativeAlarmStatus().then((status) => setNativeEnabled(status.enabled));
  }, [storageKey]);

  const finish = () => {
    localStorage.setItem(storageKey, 'complete');
    setOpen(false);
  };

  const enableAlerts = async () => {
    setEnabling(true);
    try {
      if (isNativeApp) setNativeEnabled(await enableNativeAlarms());
      else await push.enable();
    } finally {
      setEnabling(false);
    }
  };

  if (!open) return null;
  const notificationsReady = isNativeApp ? nativeEnabled : push.status === 'enabled';

  return (
    <div className="fixed inset-0 z-[90] grid place-items-end bg-slate-950/45 p-0 backdrop-blur-sm sm:place-items-center sm:p-5" role="dialog" aria-modal="true" aria-labelledby="cue-onboarding-title">
      <section className="w-full overflow-hidden rounded-t-[2rem] bg-white shadow-2xl sm:max-w-xl sm:rounded-[2rem]">
        <div className="flex items-center justify-between px-6 pt-6">
          <div className="flex gap-1.5" aria-label={`Step ${step + 1} of 3`}>
            {[0, 1, 2].map((item) => <span key={item} className={`h-1.5 rounded-full transition-all ${item === step ? 'w-8 bg-teal-600' : item < step ? 'w-4 bg-teal-200' : 'w-4 bg-slate-200'}`} />)}
          </div>
          <button type="button" onClick={finish} className="rounded-full p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700" aria-label="Set up later"><X className="h-4 w-4" /></button>
        </div>

        <div className="px-6 pb-7 pt-5 sm:px-8 sm:pb-8">
          {step === 0 && <>
            <div className="grid h-14 w-14 place-items-center rounded-2xl bg-[#10251f] text-teal-300"><Sparkles className="h-7 w-7" /></div>
            <p className="mt-6 text-xs font-black uppercase tracking-[0.18em] text-teal-700">Welcome to Cue</p>
            <h2 id="cue-onboarding-title" className="mt-2 text-3xl font-black tracking-tight text-slate-950">Turn messages into reminders.</h2>
            <p className="mt-3 max-w-md text-sm leading-6 text-slate-600">Cue watches the sources you connect, brings uncertain events to your Inbox, and alerts you before confirmed meetings.</p>
            <div className="mt-6 grid gap-2 sm:grid-cols-3">
              {[['Connect', Link2], ['Review', Inbox], ['Get alerted', BellRing]].map(([label, Icon]) => <div key={label as string} className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-3 text-xs font-bold text-slate-700"><Icon className="h-4 w-4 text-teal-700" />{label as string}</div>)}
            </div>
          </>}

          {step === 1 && <>
            <p className="text-xs font-black uppercase tracking-[0.18em] text-teal-700">1 · Connect a source</p>
            <h2 id="cue-onboarding-title" className="mt-2 text-2xl font-black tracking-tight text-slate-950">Where should Cue look?</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">Connect WhatsApp, email, or both. You can change these at any time.</p>
            <div className="mt-6 space-y-2">
              {[['WhatsApp', whatsappConnected], ['Email', emailConnected]].map(([label, connected]) => <div key={label as string} className="flex items-center justify-between rounded-2xl bg-slate-50 px-4 py-3"><span className="text-sm font-bold text-slate-800">{label as string}</span><span className={`inline-flex items-center gap-1 text-xs font-bold ${connected ? 'text-teal-700' : 'text-slate-400'}`}>{connected && <Check className="h-3.5 w-3.5" />}{connected ? 'Connected' : 'Not connected'}</span></div>)}
            </div>
            <button type="button" onClick={() => { finish(); navigate('/integrations'); }} className="mt-4 text-sm font-black text-teal-700 hover:text-teal-900">Open Integrations</button>
          </>}

          {step === 2 && <>
            <p className="text-xs font-black uppercase tracking-[0.18em] text-teal-700">2 · Allow alerts</p>
            <h2 id="cue-onboarding-title" className="mt-2 text-2xl font-black tracking-tight text-slate-950">Let Cue reach you on time.</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">Enable notifications for meeting approvals, automatically set alarms, reminders, snooze, and dismiss actions.</p>
            <div className={`mt-6 flex items-center justify-between rounded-2xl p-4 ${notificationsReady ? 'bg-teal-50 text-teal-900' : 'bg-amber-50 text-amber-950'}`}>
              <div><p className="text-sm font-black">{notificationsReady ? 'Notifications enabled' : 'Permission needed'}</p><p className="mt-1 text-xs opacity-75">{isNativeApp ? 'Device alarms and push alerts' : 'Browser push alerts, even when Cue is closed'}</p></div>
              {notificationsReady ? <Check className="h-5 w-5" /> : <button type="button" disabled={enabling || push.busy} onClick={() => void enableAlerts()} className="rounded-xl bg-amber-300 px-3 py-2 text-xs font-black disabled:opacity-50">{enabling ? 'Enabling…' : 'Enable'}</button>}
            </div>
          </>}

          <div className="mt-7 flex items-center justify-between border-t border-slate-100 pt-5">
            <button type="button" onClick={finish} className="text-xs font-bold text-slate-400 hover:text-slate-700">Set up later</button>
            <button type="button" onClick={() => step < 2 ? setStep(step + 1) : finish()} className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-sm font-black text-white hover:bg-teal-800">{step < 2 ? 'Continue' : 'Start using Cue'}<ChevronRight className="h-4 w-4" /></button>
          </div>
        </div>
      </section>
    </div>
  );
};

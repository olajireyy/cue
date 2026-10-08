import React, { useEffect, useState } from 'react';
import { Bell, X } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { usePushNotifications } from '../hooks/usePushNotifications';
import { isNativeApp, nativeAlarmStatus, enableNativeAlarms, requestExactNativeAlarms, requestFullScreenNativeAlarms } from '../services/nativeAlarms';
import { friendlyError } from '../services/friendlyError';

function Prompt({ step, title, body, enable }: {step: string; title: string; body: string; enable: () => Promise<unknown>}) {
  const { user } = useAuth(); const { showToast } = useToast();
  const key = `cue:permission:${user?.id}:${step}`;
  const [hidden, setHidden] = useState(() => Date.now() < Number(localStorage.getItem(key) || 0));
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if(hidden || Date.now() < Number(localStorage.getItem(`${key}:nudge`) || 0)) return;
    const timer=setTimeout(() => { localStorage.setItem(`${key}:nudge`,String(Date.now()+7*86400000)); showToast(title, 'info'); },90000);
    return () => clearTimeout(timer);
  }, [key, hidden, title, showToast]);
  if(hidden) return null;
  return <aside aria-label="Notification setup" className="mb-4 flex items-start gap-3 rounded-2xl border border-teal-100 bg-white p-4 shadow-sm">
    <Bell className="mt-1 h-5 w-5 shrink-0 text-teal-600" /><div className="min-w-0 flex-1"><p className="text-sm font-bold text-slate-900">{title}</p><p className="mt-1 text-xs leading-relaxed text-slate-600">{body}</p>
    <button disabled={busy} onClick={async () => { setBusy(true); try { await enable(); } catch(e) { showToast(friendlyError(e, 'Open Settings to finish setup.'), 'info'); } finally { setBusy(false); } }} className="mt-3 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50">{busy ? 'Checking…' : 'Enable'}</button></div>
    <button aria-label="Remind me tomorrow" onClick={() => { localStorage.setItem(key,String(Date.now()+86400000)); setHidden(true); }} className="rounded-full p-2 text-slate-500"><X className="h-4 w-4" /></button>
  </aside>;
}
function DevicePrompt() {
  const [status,setStatus]=useState<Awaited<ReturnType<typeof nativeAlarmStatus>> | null>(null);
  const { preferences }=useAuth();
  const refresh=() => { void nativeAlarmStatus().then(setStatus).catch(() => {}); };
  useEffect(() => { refresh(); window.addEventListener('focus',refresh); window.addEventListener('cue:device-alarms-synced',refresh); const visible=() => {if(!document.hidden) refresh();}; document.addEventListener('visibilitychange',visible); return () => {window.removeEventListener('focus',refresh);window.removeEventListener('cue:device-alarms-synced',refresh);document.removeEventListener('visibilitychange',visible);}; },[]);
  if(!status) return null;
  const step=!status.enabled ? 'notifications' : !status.exact ? 'timing' : !status.fullScreen && preferences?.immersive_alarm !== false ? 'fullscreen' : null;
  if(!step) return null;
  const content={notifications:['Enable notifications','Receive reminders and alarm alerts on this device.',enableNativeAlarms],timing:['Keep alarms on time','Allow precise timing so Android can ring saved alarms on schedule.',requestExactNativeAlarms],fullscreen:['Enable lock-screen alarms','Allow full-screen alarms when your phone is locked.',requestFullScreenNativeAlarms]}[step];
  return <Prompt key={step} step={step} title={content[0] as string} body={content[1] as string} enable={async () => {await (content[2] as () => Promise<unknown>)(); refresh();}} />;
}
function BrowserPrompt() {
  const push=usePushNotifications(); const navigate=useNavigate();
  if(!['available','denied','error'].includes(push.status)) return null;
  return <Prompt step="webpush" title="Enable notifications" body="Get event reminders while Cue is in the background." enable={async () => {if(push.needsInstall) {navigate('/settings');return;} const result=await push.enable(); if(!result.enabled) throw new Error(result.message || 'Open site notification settings to allow Cue.');}} />;
}
export function PermissionPrompt() { return isNativeApp ? <DevicePrompt /> : <BrowserPrompt />; }

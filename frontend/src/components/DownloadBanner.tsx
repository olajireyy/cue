import { useState } from 'react';
import { Download, X } from 'lucide-react';
import { isNativeApp } from '../services/nativeAlarms';
import { InstallChoices } from './InstallChoices';
import { Link } from 'react-router-dom';

export function DownloadBanner() {
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem('cue:downloads-dismissed') === '1');
  const installedWebApp = window.matchMedia('(display-mode: standalone)').matches
    || Boolean((navigator as Navigator & { standalone?: boolean }).standalone);
  if (dismissed || isNativeApp || installedWebApp || navigator.userAgent.includes('CueDesktop/')) return null;
  return <aside aria-label="Install Cue" className="mb-5 rounded-2xl border border-teal-200 bg-teal-50 px-4 py-4 text-slate-900">
    <div className="flex items-start justify-between gap-3"><div className="flex min-w-0 items-center gap-2"><Download className="h-5 w-5 shrink-0 text-teal-700" /><p className="text-sm font-bold">Install Cue</p></div><button type="button" aria-label="Hide install options" onClick={() => { sessionStorage.setItem('cue:downloads-dismissed', '1'); setDismissed(true); }} className="rounded-lg p-2 text-slate-500 hover:bg-teal-100"><X className="h-4 w-4" /></button></div>
    <div className="mt-2"><InstallChoices compact /></div>
    <Link to="/download" className="mt-2 inline-block text-xs font-semibold text-teal-800 underline underline-offset-2">Download options</Link>
  </aside>;
}

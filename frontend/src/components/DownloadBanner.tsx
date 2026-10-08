import { useEffect, useState } from 'react';
import { Download, X } from 'lucide-react';
import { isNativeApp } from '../services/nativeAlarms';
import { api } from '../services/api';

export function DownloadBanner() {
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem('cue:downloads-dismissed') === '1');
  const [urls, setUrls] = useState({ android: '', windows: '' });
  useEffect(() => { if (!isNativeApp) void api.getDownloadLinks().then(setUrls).catch(() => {}); }, []);
  if (dismissed || isNativeApp || navigator.userAgent.includes('CueDesktop/')) return null;
  const device = /Android/i.test(navigator.userAgent) ? 'android' : /Windows/i.test(navigator.userAgent) ? 'windows' : null;
  const links = [
    { kind: 'android', label: 'Download for Android', url: urls.android },
    { kind: 'windows', label: 'Download for Windows', url: urls.windows },
  ].filter((item) => item.url).sort((a, b) => Number(b.kind === device) - Number(a.kind === device));
  return <aside aria-label="Download Cue apps" className="mb-5 flex flex-col gap-3 rounded-2xl border border-teal-200 bg-teal-50 px-4 py-4 text-slate-900 sm:flex-row sm:items-center sm:justify-between">
    <div className="flex min-w-0 gap-3"><Download className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" /><div><p className="text-sm font-bold">Take Cue with you</p><p className="mt-1 text-xs leading-5 text-slate-600">{links.length ? 'Choose your device to download the app. These are test builds.' : 'Android and Windows direct downloads are being prepared.'}</p></div></div>
    <div className="flex flex-wrap items-center gap-2 sm:shrink-0">
      {links.map((item, index) => <a key={item.kind} href={item.url} className={index === 0 ? 'rounded-xl bg-teal-700 px-3 py-2 text-xs font-bold text-white' : 'rounded-xl border border-teal-700 px-3 py-2 text-xs font-bold text-teal-800'}>{item.label}</a>)}
      <button type="button" aria-label="Hide download banner" onClick={() => { sessionStorage.setItem('cue:downloads-dismissed', '1'); setDismissed(true); }} className="rounded-lg p-2 text-slate-500 hover:bg-teal-100"><X className="h-4 w-4" /></button>
    </div>
  </aside>;
}

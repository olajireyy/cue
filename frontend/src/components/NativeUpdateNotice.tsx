import { useEffect, useState } from 'react';
import { App } from '@capacitor/app';
import { X } from 'lucide-react';
import { api } from '../services/api';
import { isAndroidNativeApp } from '../services/nativeAlarms';

type AvailableUpdate = { platform: 'android' | 'windows'; url: string; version: string };

function compareVersions(a: string, b: string): number {
  const left = a.split('.').map(Number);
  const right = b.split('.').map(Number);
  for (let i = 0; i < Math.max(left.length, right.length); i++) {
    const difference = (left[i] || 0) - (right[i] || 0);
    if (difference) return difference;
  }
  return 0;
}

export function NativeUpdateNotice() {
  const [update, setUpdate] = useState<AvailableUpdate | null>(null);
  useEffect(() => {
    const desktopVersion = /CueDesktop\/([\d.]+)/.exec(navigator.userAgent)?.[1];
    if (!isAndroidNativeApp && !desktopVersion) return;
    let active = true;
    let checking = false;
    let lastCheckedAt = 0;
    const check = async () => {
      if (checking || Date.now() - lastCheckedAt < 6 * 60 * 60 * 1000) return;
      checking = true;
      lastCheckedAt = Date.now();
      try {
        const links = await api.getDownloadLinks();
        let available: AvailableUpdate | null = null;
        if (isAndroidNativeApp && links.android && links.android_version_code) {
          const info = await App.getInfo();
          const installed = Number.parseInt(info.build, 10);
          if (Number.isFinite(installed) && installed < links.android_version_code) {
            available = { platform: 'android', url: links.android, version: String(links.android_version_code) };
          }
        } else if (desktopVersion && links.windows && links.windows_version) {
          const installed = desktopVersion === '1' ? '0.1.0' : desktopVersion;
          if (compareVersions(links.windows_version, installed) > 0) {
            available = { platform: 'windows', url: links.windows, version: links.windows_version };
          }
        }
        if (active && available && sessionStorage.getItem(`cue:update-dismissed:${available.platform}:${available.version}`) !== '1') setUpdate(available);
      } catch { /* Update checks must not interrupt alarms or normal use. */ }
      finally { checking = false; }
    };
    const onReturn = () => { if (!document.hidden) void check(); };
    void check();
    window.addEventListener('focus', onReturn);
    document.addEventListener('visibilitychange', onReturn);
    return () => {
      active = false;
      window.removeEventListener('focus', onReturn);
      document.removeEventListener('visibilitychange', onReturn);
    };
  }, []);
  if (!update) return null;
  return <aside role="status" className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-200 bg-white px-4 py-3 shadow-sm">
    <div><p className="text-sm font-bold text-slate-900">A Cue update is ready</p><p className="text-xs text-slate-600">{update.platform === 'windows' ? 'Quit Cue from the tray before running the newer installer.' : 'Download the newer Android app when convenient.'}</p></div>
    <div className="flex items-center gap-2"><a href={update.url} className="rounded-xl bg-teal-700 px-4 py-2 text-xs font-bold text-white hover:bg-teal-800">Download update</a><button type="button" aria-label="Dismiss update notice" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" onClick={() => { sessionStorage.setItem(`cue:update-dismissed:${update.platform}:${update.version}`, '1'); setUpdate(null); }}><X className="h-4 w-4" /></button></div>
  </aside>;
}

import { useEffect, useRef, useState } from 'react';
import { App } from '@capacitor/app';
import { registerPlugin } from '@capacitor/core';
import { X } from 'lucide-react';
import { api } from '../services/api';
import { isAndroidNativeApp } from '../services/nativeAlarms';
import { androidUpdate, windowsUpdate, type NativeUpdate } from '../services/nativeUpdatePolicy';

const CueBrowser = registerPlugin<{ openDownload: (options: { url: string }) => Promise<void> }>('CueBrowser');

function DownloadAction({ update }: { update: NativeUpdate }) {
  const [browserUnavailable, setBrowserUnavailable] = useState(false);
  const className = 'inline-flex items-center justify-center rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-teal-800';
  if (update.platform === 'android') return <div className="flex flex-wrap items-center gap-3">
    <button type="button" className={className}
      onClick={() => { void CueBrowser.openDownload({ url: update.url }).catch(() => setBrowserUnavailable(true)); }}>
      Download update
    </button>
    {browserUnavailable && <a href={update.url} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-teal-800 underline">Open download link</a>}
  </div>;
  return <a href={update.url} target="_blank" rel="noopener noreferrer" className={className}>Download update</a>;
}

export function NativeUpdateNotice() {
  const [update, setUpdate] = useState<NativeUpdate | null>(null);
  const [connected, setConnected] = useState(() => navigator.onLine !== false);
  const requiredPanel = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!update?.required || !connected) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    requiredPanel.current?.querySelector<HTMLElement>('button, a[href]')?.focus();
    const keepFocus = (event: KeyboardEvent) => {
      if (event.key !== 'Tab') return;
      const actions = Array.from(requiredPanel.current?.querySelectorAll<HTMLElement>('button, a[href]') || []);
      if (!actions.length) return;
      const position = actions.indexOf(document.activeElement as HTMLElement);
      const next = event.shiftKey ? (position <= 0 ? actions.length - 1 : position - 1)
        : (position < 0 || position === actions.length - 1 ? 0 : position + 1);
      event.preventDefault();
      actions[next].focus();
    };
    document.addEventListener('keydown', keepFocus, true);
    return () => { document.removeEventListener('keydown', keepFocus, true); previousFocus?.focus(); };
  }, [update, connected]);
  useEffect(() => {
    const onConnection = (event: Event) => setConnected((event as CustomEvent<boolean>).detail);
    const onOffline = () => setConnected(false);
    const onOnline = () => setConnected(true);
    window.addEventListener('cue:connection', onConnection);
    window.addEventListener('offline', onOffline);
    window.addEventListener('online', onOnline);
    return () => {
      window.removeEventListener('cue:connection', onConnection);
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
    };
  }, []);
  useEffect(() => {
    const desktopVersion = /CueDesktop\/([\d.]+)/.exec(navigator.userAgent)?.[1];
    if (!isAndroidNativeApp && !desktopVersion) return;
    let active = true;
    let checking = false;
    let lastCheckedAt = 0;
    let retryAfter = 0;
    const check = async () => {
      if (checking || Date.now() < retryAfter || Date.now() - lastCheckedAt < 6 * 60 * 60 * 1000) return;
      checking = true;
      try {
        const links = await api.getDownloadLinks();
        let available: NativeUpdate | null = null;
        if (isAndroidNativeApp) {
          const info = await App.getInfo();
          available = androidUpdate(Number.parseInt(info.build, 10), links);
        } else if (desktopVersion) {
          available = windowsUpdate(desktopVersion === '1' ? '0.1.0' : desktopVersion, links);
        }
        lastCheckedAt = Date.now();
        if (active) setUpdate(available?.required || !available ||
          sessionStorage.getItem(`cue:update-dismissed:${available.platform}:${available.version}`) !== '1'
          ? available : null);
      } catch {
        // A failed check does not block normal use; retry after the connection recovers.
        retryAfter = Date.now() + 60_000;
      } finally { checking = false; }
    };
    const onReturn = () => { if (!document.hidden) void check(); };
    void check();
    const timer = window.setInterval(onReturn, 60 * 60 * 1000);
    window.addEventListener('focus', onReturn);
    document.addEventListener('visibilitychange', onReturn);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener('focus', onReturn);
      document.removeEventListener('visibilitychange', onReturn);
    };
  }, []);
  if (!update) return null;
  if (update.required && connected) return <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm">
    <section ref={requiredPanel} role="alertdialog" aria-modal="true" aria-labelledby="cue-required-update-title" aria-describedby="cue-required-update-description"
      className="max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto rounded-3xl border border-teal-100 bg-white p-6 shadow-2xl sm:p-8">
      <p className="text-xs font-bold uppercase tracking-[.18em] text-teal-700">Cue update</p>
      <h2 id="cue-required-update-title" className="mt-3 text-2xl font-black text-slate-900">Update required</h2>
      <p id="cue-required-update-description" className="mt-3 text-sm leading-6 text-slate-600">
        Install the latest Cue app to continue using online features. Alarms already saved on this device can still ring.
      </p>
      <div className="mt-6"><DownloadAction update={update} /></div>
    </section>
  </div>;
  if (update.required) return null;
  return <aside role="status" className="fixed right-4 top-4 z-[60] flex max-w-md flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-200 bg-white px-4 py-3 shadow-lg">
    <div><p className="text-sm font-bold text-slate-900">A Cue update is ready</p><p className="text-xs text-slate-600">{update.platform === 'windows' ? 'Quit Cue from the tray before running the newer installer.' : 'Download the newer Android app when convenient.'}</p></div>
    <div className="flex items-center gap-2"><DownloadAction update={update} /><button type="button" aria-label="Dismiss update notice" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" onClick={() => { sessionStorage.setItem(`cue:update-dismissed:${update.platform}:${update.version}`, '1'); setUpdate(null); }}><X className="h-4 w-4" /></button></div>
  </aside>;
}

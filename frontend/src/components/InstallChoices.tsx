import { useEffect, useState } from 'react';
import { Download, MonitorDown, Smartphone } from 'lucide-react';
import { api } from '../services/api';
import { usePwaInstall } from '../hooks/usePwaInstall';

type Links = { android: string; windows: string };
let linksRequest: Promise<Links> | null = null;
const downloadLinks = (retry = false) => {
  if (retry) linksRequest = null;
  return linksRequest ??= api.getDownloadLinks().catch(() => {
    linksRequest = null;
    return { android: '', windows: '' };
  });
};

export function InstallChoices({ compact = false, showAll = false }: { compact?: boolean; showAll?: boolean }) {
  const pwa = usePwaInstall();
  const [links, setLinks] = useState<Links>({ android: '', windows: '' });
  const [otherDevices, setOtherDevices] = useState(showAll);
  const [message, setMessage] = useState('');
  useEffect(() => { void downloadLinks().then(setLinks); }, []);

  const windows = /Windows/i.test(navigator.userAgent);
  const android = pwa.isAndroid;
  const iphone = pwa.isAppleMobile;
  const nativeKind = android ? 'android' : windows ? 'windows' : null;
  const nativeLink = nativeKind ? links[nativeKind] : '';
  const nativeLabel = android ? 'Download Android APK' : 'Download Windows app';
  const installPwa = async () => {
    const result = await pwa.install();
    setMessage(result === 'accepted' ? 'Web app installed.' : result === 'dismissed' ? 'Installation cancelled.' : 'Use your browser menu to install Cue.');
  };
  const linkClass = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-800';

  return <div className={`min-w-0 ${compact ? 'space-y-2' : 'space-y-3'}`}>
    <div className="flex flex-wrap items-center gap-2">
      {nativeKind && (nativeLink
        ? <a className={linkClass} href={nativeLink} download><Download className="h-4 w-4" />{nativeLabel}</a>
        : <span className="text-xs text-slate-600">{android ? 'Android APK' : 'Windows installer'} direct link coming soon.</span>)}
      {pwa.canInstall && !pwa.installed && <button type="button" onClick={() => { void installPwa(); }} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-teal-600 px-4 py-2.5 text-xs font-bold text-teal-800 hover:bg-teal-50"><Smartphone className="h-4 w-4" />Install web app</button>}
      {pwa.installed && <span className="text-xs font-semibold text-teal-800">Web app installed</span>}
      {iphone && <span className="text-xs text-slate-700">On iPhone: Share → Add to Home Screen.</span>}
      {!iphone && nativeKind && !pwa.canInstall && !pwa.installed && <span className="text-xs text-slate-600">For the web app, use your browser’s install menu if available.</span>}
      {!iphone && !nativeKind && !pwa.canInstall && !pwa.installed && <span className="text-xs text-slate-600">Use your browser menu to install the web app, if supported.</span>}
      {!showAll && nativeKind && (links.android || links.windows) && <button type="button" onClick={() => setOtherDevices(open => !open)} className="text-xs font-semibold text-teal-800 underline underline-offset-2" aria-expanded={otherDevices}>Other devices</button>}
    </div>
    {otherDevices && <div className="flex flex-wrap gap-2">{nativeKind !== 'android' && links.android && <a className={linkClass} href={links.android} download><Smartphone className="h-4 w-4" />Android APK</a>}{nativeKind !== 'windows' && links.windows && <a className={linkClass} href={links.windows} download><MonitorDown className="h-4 w-4" />Windows app</a>}</div>}
    {!links.android && !links.windows && <button type="button" onClick={() => { void downloadLinks(true).then(setLinks); }} className="text-xs font-semibold text-teal-800 underline underline-offset-2">Check downloads again</button>}
    <p className="text-xs leading-5 text-slate-600">{iphone ? 'The iPhone web app uses iOS notifications; it cannot run Cue’s offline device alarm screen.' : android ? 'The APK supports saved device alarms. The web app uses browser notifications.' : windows ? 'The Windows app runs alarms while Cue is in the tray. The web app uses browser notifications.' : 'Web app reminders depend on browser and device support.'}</p>
    {message && <p role="status" className="text-xs text-teal-800">{message}</p>}
  </div>;
}

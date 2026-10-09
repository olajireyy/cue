import { useEffect, useState } from 'react';
import { App } from '@capacitor/app';
import { isAndroidNativeApp } from '../services/nativeAlarms';

const projectCredit = 'Jibril Olajuwon Olajire · Department of Computer Science · Lagos State University';
const webBuild = `Web ${__CUE_WEB_VERSION__} · ${new Date(__CUE_WEB_BUILT_AT__).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })}`;

function useVersionLabel() {
  const desktopVersion = /CueDesktop\/([\d.]+)/.exec(navigator.userAgent)?.[1];
  const [label, setLabel] = useState(desktopVersion ? `Windows ${desktopVersion} · ${webBuild}` : webBuild);

  useEffect(() => {
    if (!isAndroidNativeApp) return;
    let active = true;
    void App.getInfo().then(info => {
      if (active) setLabel(`Android ${info.version} (build ${info.build})`);
    }).catch(() => {
      if (active) setLabel(`Android · ${webBuild}`);
    });
    return () => { active = false; };
  }, []);
  return label;
}

export function CueAbout({ appearance = 'light', card = false }: { appearance?: 'light' | 'dark'; card?: boolean }) {
  const version = useVersionLabel();
  const textColor = appearance === 'dark' ? 'text-slate-400' : 'text-slate-500';
  return <div className={`${card ? 'rounded-2xl bg-white p-4 shadow-sm sm:p-6' : ''} ${textColor}`}>
    {card && <h2 className="mb-3 text-base font-extrabold text-slate-900">About Cue</h2>}
    <p className="text-xs font-semibold">{version}</p>
    <p className="mt-1 text-xs leading-5">{projectCredit}</p>
    <p className="mt-1 text-xs">© {new Date().getFullYear()} Cue</p>
  </div>;
}

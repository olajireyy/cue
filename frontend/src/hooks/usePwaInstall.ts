import { useCallback, useEffect, useState } from 'react';

interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
}

type InstallState = {
  canInstall: boolean;
  installed: boolean;
};

let deferredPrompt: InstallPromptEvent | null = null;
const listeners = new Set<() => void>();
const standalone = () => window.matchMedia('(display-mode: standalone)').matches
  || Boolean((navigator as Navigator & { standalone?: boolean }).standalone);
const notify = () => listeners.forEach((listener) => listener());

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault();
  deferredPrompt = event as InstallPromptEvent;
  notify();
});

window.addEventListener('appinstalled', () => {
  deferredPrompt = null;
  notify();
});

export function usePwaInstall() {
  const read = (): InstallState => ({ canInstall: Boolean(deferredPrompt), installed: standalone() });
  const [state, setState] = useState<InstallState>(read);

  useEffect(() => {
    const update = () => setState(read());
    const displayMode = window.matchMedia('(display-mode: standalone)');
    listeners.add(update);
    displayMode.addEventListener('change', update);
    update();
    return () => {
      listeners.delete(update);
      displayMode.removeEventListener('change', update);
    };
  }, []);

  const install = useCallback(async () => {
    const prompt = deferredPrompt;
    if (!prompt) return 'unavailable' as const;
    await prompt.prompt();
    const choice = await prompt.userChoice;
    deferredPrompt = null;
    notify();
    return choice.outcome;
  }, []);

  const isAppleMobile = /iPad|iPhone|iPod/.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const isAndroid = /Android/i.test(navigator.userAgent);
  return { ...state, install, isAppleMobile, isAndroid };
}

/**
 * Detect whether Cue is running inside a native mobile shell, Windows desktop wrapper,
 * or an installed standalone PWA.
 */
export function isStandaloneApp(): boolean {
  if (typeof window === 'undefined') return false;

  const win = window as any;

  // 1. Android / iOS Capacitor native shell
  if (
    win.Capacitor?.isNativePlatform?.() ||
    win.Capacitor?.getPlatform?.() === 'android' ||
    win.Capacitor?.getPlatform?.() === 'ios'
  ) {
    return true;
  }

  // 2. User-Agent signatures for Cue Android or Cue Desktop
  const ua = navigator.userAgent || '';
  if (ua.includes('CueDesktop') || ua.includes('CueAndroid')) {
    return true;
  }

  // 3. Windows Companion WebView2
  if (win.chrome?.webview !== undefined) {
    return true;
  }

  // 4. Installed PWA in standalone display mode
  if (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) {
    return true;
  }
  if ((navigator as any).standalone === true) {
    return true;
  }

  // 5. Query parameter bypass for native shells
  if (
    window.location.search.includes('platform=windows') ||
    window.location.search.includes('platform=native')
  ) {
    return true;
  }

  return false;
}

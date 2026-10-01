// Background tabs do not need fresh lists. Refresh immediately on return.
// Alarm delivery uses its own timer and must not use this helper.
export function pollWhileVisible(callback: () => unknown, interval: number): () => void {
  const tick = () => { if (!document.hidden && navigator.onLine) void callback(); };
  const timer = window.setInterval(tick, interval);
  document.addEventListener('visibilitychange', tick);
  window.addEventListener('online', tick);
  return () => {
    window.clearInterval(timer);
    document.removeEventListener('visibilitychange', tick);
    window.removeEventListener('online', tick);
  };
}

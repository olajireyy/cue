// Device-local, account-scoped snapshots. Never cache credentials or live alarm polls.
const key = 'cue:offline:v1';
const allowed = /^\/api\/(auth\/me\/|upcoming\/|alarms\/|rules\/)(\?.*)?$/;
type Snapshot = { owner: number; saved: number; entries: Record<string, unknown> };
function read(): Snapshot | null {
  try { const value = JSON.parse(localStorage.getItem(key) || 'null');
    return value && Date.now() - value.saved < 7 * 86400000 ? value : null;
  } catch { return null; }
}
export function clearOffline() { localStorage.removeItem(key); }
export function cachedResponse(url: string): unknown {
  return allowed.test(url) ? read()?.entries[url] : undefined;
}
export function saveResponse(url: string, data: any) {
  if (!allowed.test(url)) return;
  let state = read();
  if (url === '/api/auth/me/') {
    if (!data.authenticated) { clearOffline(); return; }
    if (state?.owner !== data.user.id) state = { owner: data.user.id, saved: Date.now(), entries: {} };
  }
  if (!state) return;
  state.saved = Date.now(); state.entries[url] = data;
  // Bound pagination storage; quota failures must not break online use.
  const entries = Object.entries(state.entries);
  if (entries.length > 25) { const removable = entries.find(([name]) => name.includes('?')); if (removable) delete state.entries[removable[0]]; }
  try { localStorage.setItem(key, JSON.stringify(state)); } catch { /* Storage may be disabled/full. */ }
}
export function reportConnection(connected: boolean) {
  window.dispatchEvent(new CustomEvent('cue:connection', { detail: connected }));
}

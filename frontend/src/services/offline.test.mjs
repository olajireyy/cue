import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
function setup() {
  const entries = new Map(), exports = {};
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL('./offline.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, {
    exports, localStorage: { getItem: (k) => entries.get(k), setItem: (k,v) => entries.set(k,v), removeItem: (k) => entries.delete(k) }, Date,
  });
  return { api: exports, entries };
}
test('offline snapshots are isolated across accounts and cleared on logout', () => {
  const { api } = setup();
  api.saveResponse('/api/auth/me/', { authenticated: true, user: { id: 1 } });
  api.saveResponse('/api/upcoming/', { meetings: [{ title: 'Private event' }] });
  assert.equal(api.cachedResponse('/api/upcoming/').meetings[0].title, 'Private event');
  api.saveResponse('/api/auth/me/', { authenticated: true, user: { id: 2 } });
  assert.equal(api.cachedResponse('/api/upcoming/'), undefined);
  api.clearOffline();
  assert.equal(api.cachedResponse('/api/auth/me/'), undefined);
});
test('live alarm polls and credentials are never cached', () => {
  const { api } = setup();
  api.saveResponse('/api/auth/me/', { authenticated: true, user: { id: 1 } });
  for (const url of ['/api/alarms/due/', '/api/auth/login/', '/api/push/config/']) {
    api.saveResponse(url, { secret: true }); assert.equal(api.cachedResponse(url), undefined);
  }
});
test('expired offline data does not restore a session', () => {
  const { api, entries } = setup();
  entries.set('cue:offline:v1', JSON.stringify({ owner: 1, saved: Date.now()-8*86400000, entries: { '/api/auth/me/': { authenticated: true } } }));
  assert.equal(api.cachedResponse('/api/auth/me/'), undefined);
});


test('navigation snapshots clear on account change and never retain live polls', () => {
  const { api } = setup();
  api.saveResponse('/api/auth/me/', {authenticated:true,user:{id:1}});
  api.saveResponse('/api/dashboard/stats/', {count:7});
  assert.equal(api.peekResponse('/api/dashboard/stats/').count,7);
  api.saveResponse('/api/alarms/due/', {due_alarms:[{id:1}]});
  assert.equal(api.peekResponse('/api/alarms/due/'),undefined);
  api.saveResponse('/api/auth/me/', {authenticated:true,user:{id:2}});
  assert.equal(api.peekResponse('/api/dashboard/stats/'),undefined);
});

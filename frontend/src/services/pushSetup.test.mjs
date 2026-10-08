import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const pending = () => new Promise(() => {});
const flush = () => new Promise(setImmediate);

function setup(overrides = {}) {
  const timers = new Map();
  let timerId = 0;
  const state = [];
  const effects = [];
  const stored = new Map();
  const key = Buffer.alloc(65); key[0] = 4;
  const subscription = { toJSON: () => ({ endpoint: 'https://push.example/test' }) };
  const registration = {
    active: {},
    pushManager: { getSubscription: async () => null, subscribe: overrides.subscribe || (async () => subscription) },
    unregister: () => { throw new Error('Must not reset the worker'); },
  };
  const api = {
    getPushConfig: overrides.config || (async () => ({ supported: true, public_key: key.toString('base64url') })),
    savePushSubscription: overrides.save || (async () => {}),
  };
  const window = { isSecureContext: true, PushManager: {}, Notification: {},
    setTimeout: (fn) => { timers.set(++timerId, fn); return timerId; },
    clearTimeout: (id) => timers.delete(id) };
  if (overrides.unsupported) delete window.PushManager;
  const navigator = { userAgent: 'Edg/140', serviceWorker: { register: async () => registration }, ...overrides.navigator };
  const notification = { permission: overrides.permissionState || 'default', requestPermission: overrides.permission || (async () => 'granted') };
  const context = { window, navigator, Error, Promise, Uint8Array, atob,
    Notification: notification,
    localStorage: { setItem: (k, v) => stored.set(k, v), removeItem: (k) => stored.delete(k) } };
  function load(path, require = () => {}) {
    const exports = {};
    vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS },
    }).outputText, { ...context, exports, require });
    return exports;
  }
  const helpers = load('./pushSetup.ts');
  const hook = load('../hooks/usePushNotifications.ts', (name) => {
    if (name === 'react') return {
      useCallback: (fn) => fn,
      useEffect: (fn) => effects.push(fn),
      useState: (initial) => { const i = state.length; state.push(initial); return [initial, (v) => { state[i] = v; }]; },
    };
    if (name.endsWith('/api')) return { api };
    return helpers;
  }).usePushNotifications();
  return { hook, state, effects, helpers, stored, timers, notification, timeout: () => [...timers.values()].forEach((fn) => fn()) };
}

for (const stage of ['permission', 'config', 'subscribe', 'save']) {
  test(`hung ${stage} stops the spinner without reporting success`, async () => {
    const h = setup({ [stage]: pending });
    const result = h.hook.enable();
    await flush();
    assert.equal(h.state[1], true);
    h.timeout();
    assert.equal((await result).enabled, false);
    assert.equal(h.state[1], false);
    assert.equal(h.state[0], 'error');
    assert.equal(h.stored.has('cue_push_enabled'), false);
  });
}

test('initial inspection stops loading if the server never responds', async () => {
  const h = setup({ config: pending });
  h.effects[0]();
  h.timeout();
  await flush();
  assert.equal(h.state[0], 'error');
});

test('late permission after timeout cannot continue registration', async () => {
  let grant;
  let calls = 0;
  const h = setup({ permission: () => new Promise((resolve) => { grant = resolve; }), config: () => { calls++; return pending(); } });
  const result = h.hook.enable();
  h.timeout();
  await result;
  grant('granted');
  await flush();
  assert.equal(calls, 0);
  assert.equal(h.state[0], 'error');
});

test('provider failure names the optional push setting without assuming a browser', async () => {
  const h = setup({ navigator: { brave: {} }, subscribe: async () => { throw new Error('Registration failed - push service error'); } });
  const result = await h.hook.enable();
  assert.match(result.message, /push messaging setting/);
  assert.doesNotMatch(result.message, /Chrome|Edge|profile/);
  assert.equal(h.state[1], false);
});

test('unsupported push offers in-app reminders without requesting permission', async () => {
  const h = setup({ unsupported: true, permission: () => { throw new Error('Must not prompt'); } });
  assert.equal((await h.hook.enable()).enabled, false);
  assert.equal(h.state[0], 'unsupported');
  assert.match(h.state[2], /In-app reminders/);
  assert.equal(h.state[1], false);
});

test('Cue desktop explains native tray alerts without requesting browser push', async () => {
  const h = setup({ navigator: { userAgent: 'Mozilla/5.0 CueDesktop/1' }, permission: () => { throw new Error('Must not prompt'); } });
  h.effects[0]();
  assert.equal(h.state[0], 'unsupported');
  assert.match(h.state[2], /tray alerts/);
  assert.equal((await h.hook.enable()).enabled, false);
});

test('denied permission does not attempt registration', async () => {
  const h = setup({ permission: async () => 'denied', config: () => { throw new Error('Must not register'); } });
  assert.equal((await h.hook.enable()).enabled, false);
  assert.equal(h.state[0], 'denied');
  assert.equal(h.state[1], false);
});

test('standard permission and capability errors have actionable messages', () => {
  const h = setup();
  assert.match(h.helpers.pushFailureMessage(Object.assign(new Error('Denied'), { name: 'NotAllowedError' })), /Allow notifications/);
  assert.match(h.helpers.pushFailureMessage(Object.assign(new Error('Unavailable'), { name: 'NotSupportedError' })), /in-app reminders/);
});

test('successful setup clears progress and marks enabled only after saving', async () => {
  const h = setup();
  assert.equal((await h.hook.enable()).enabled, true);
  assert.equal(h.state[0], 'enabled');
  assert.equal(h.state[1], false);
  assert.equal(h.state[2], '');
  await flush();
  assert.equal(h.timers.size, 0);
});


test('manually granting permission after denial can enable push without another prompt', async () => {
  const h = setup({ permissionState: 'denied', permission: () => { throw new Error('Must not prompt'); } });
  assert.equal((await h.hook.enable()).enabled, false);
  h.notification.permission = 'granted';
  assert.equal((await h.hook.enable()).enabled, true);
  assert.equal(h.state[0], 'enabled');
});

test('permission timeout explains manual site controls and retry', () => {
  const h = setup();
  assert.match(h.helpers.pushFailureMessage(new Error('Waiting for notification permission timed out')), /No prompt appeared.*Allow notifications/);
});

test('push guidance is identical regardless of browser identity', () => {
  const h = setup();
  const message = h.helpers.pushFailureMessage(new Error('push service error'));
  assert.match(message, /push messaging setting/);
  assert.doesNotMatch(message, /Brave|Chrome|Edge|Firefox|Safari/);
  for (const identity of [{ brave: {} }, { userAgent: 'Firefox/140' }, { userAgent: 'Version/18 Safari/605' }, { userAgent: '' }]) {
    const other = setup({ navigator: identity });
    assert.equal(other.helpers.pushFailureMessage(new Error('push service error')), message);
  }
});

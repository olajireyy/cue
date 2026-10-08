import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../../public/sw.js', import.meta.url), 'utf8');

async function push(payload) {
  const listeners = {};
  let shown;
  const self = {
    addEventListener: (name, callback) => { listeners[name] = callback; },
    skipWaiting: () => Promise.resolve(),
    clients: { claim: () => Promise.resolve() },
    registration: { showNotification: async (title, options) => { shown = { title, options }; } },
  };
  vm.runInNewContext(source, { self, Date });
  let pending;
  listeners.push({
    data: { json: () => payload },
    waitUntil: (promise) => { pending = promise; },
  });
  await pending;
  return shown;
}

test('cadence reminders and untyped alerts never show Snooze', async () => {
  for (const kind of ['reminder', undefined]) {
    const result = await push({ alarm_id: 23, notification_type: kind, title: 'Event in 2 hours' });
    const actions = Array.from(result.options.actions, item => item.action);
    assert.equal(actions.includes('snooze'), false);
    if (kind === 'reminder') assert.deepEqual(actions, ['cancel-alarm', 'open']);
  }
});

test('only the actual alarm offers Snooze and Dismiss', async () => {
  const result = await push({ alarm_id: 24, notification_type: 'alarm', title: 'Alarm now' });
  assert.deepEqual(Array.from(result.options.actions, item => item.action), ['snooze', 'dismiss']);
});

test('an early event never offers Snooze even if an older payload labels it alarm', async () => {
  const result = await push({ alarm_id: 25, notification_type: 'alarm', title: 'Event in 10 minutes · Discussion', minutes_before: 10 });
  assert.deepEqual(Array.from(result.options.actions, item => item.action), ['cancel-alarm', 'open']);
  assert.equal(result.options.requireInteraction, false);
});

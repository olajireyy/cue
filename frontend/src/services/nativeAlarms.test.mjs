import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const flush = () => new Promise(setImmediate);
async function setup(platform = 'android') {
  const calls = [];
  let granted = false;
  const listener = async () => ({ remove: async () => {} });
  const action = { uuid: 'a', alarm_id: 1, expected_at: 1000, target_at: 301000, action: 'snooze' };
  const device = {
    configure: async () => {},
    setOwner: async (v) => calls.push(['owner', v]),
    sync: async (v) => calls.push(['sync', v]),
    clear: async () => calls.push(['clear']),
    pendingActions: async () => ({ actions: [action] }),
    acknowledge: async (v) => calls.push(['ack', v]),
    owns: async () => ({ owned: true }),
  };
  const api = {
    getPushConfig: async () => ({ csrf_token: "test" }),
    applyNativeAlarmAction: async (v) => { calls.push(['action', v]); return { applied: true }; },
    getAlarms: async () => ({ alarms: [
      { id: 1, title: 'Future', remind_at: new Date(Date.now()+60000).toISOString(), triggered: false, meeting_status: 'confirmed' },
      { id: 2, title: 'Cancelled', remind_at: new Date(Date.now()+60000).toISOString(), triggered: false, meeting_status: 'dismissed' },
      { id: 3, title: 'Acknowledged', remind_at: new Date(Date.now()+60000).toISOString(), triggered: true, meeting_status: 'confirmed' },
    ] }),
    getRules: async () => ({ sound_enabled: true, alarm_sound: 'morning', snooze_minutes: 10 }),
  };
  const local = {
    checkPermissions: async () => ({ display: granted ? 'granted' : 'denied' }),
    checkExactNotificationSetting: async () => ({ exact_alarm: 'granted' }),
    createChannel: async () => {}, registerActionTypes: async () => {}, addListener: listener,
    getPending: async () => ({ notifications: [{ id: 1, extra: { cueAlarmId: 1 } }] }),
    cancel: async () => calls.push(['cancelLegacy']), schedule: async () => calls.push(['iosSchedule']),
  };
  const modules = {
    '@capacitor/core': { Capacitor: { isNativePlatform: () => true, getPlatform: () => platform }, registerPlugin: (name) => name === 'CueDeviceAlarms' ? device : { getStatus: async () => ({ fullScreen: true }) } },
    '@capacitor/app': { App: { addListener: listener, getLaunchUrl: async () => null } },
    '@capacitor/local-notifications': { LocalNotifications: local },
    '@capacitor/push-notifications': { PushNotifications: { addListener: listener, checkPermissions: async () => ({ receive: 'denied' }) } },
    './api': { api },
    './eventTime': { eventCountdown: () => 'Event in 1 minute' },
  };
  const exports = {};
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL('./nativeAlarms.ts', import.meta.url), 'utf8').replaceAll('import.meta.env.VITE_CUE_API_ORIGIN', '"https://cue.example"'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS },
  }).outputText, { exports, require: (name) => modules[name], console, Event,
    window: { setInterval: () => 1, clearInterval() {}, addEventListener() {}, removeEventListener() {}, dispatchEvent() {} } });
  await exports.startNativeAlarmSync(7);
  await flush();
  granted = true;
  calls.length = 0;
  return { exports, calls, api, device };
}

test('Android replays actions before replacing schedules and removes old notification duplicates', async () => {
  const h = await setup();
  await h.exports.syncNativeAlarms();
  assert.deepEqual(h.calls.map(([name]) => name), ['action', 'ack', 'cancelLegacy', 'sync']);
  const schedule = h.calls.find(([name]) => name === 'sync')[1];
  assert.equal(schedule.owner, 7);
  assert.equal(schedule.alarms.length, 1);
  assert.equal(schedule.alarms[0].id, 1);
  assert.equal(schedule.alarms[0].snooze, 10);
});

test('offline action remains pending and cached alarms are not replaced on failure', async () => {
  const h = await setup();
  h.api.applyNativeAlarmAction = async () => { throw new Error('offline'); };
  await assert.rejects(h.exports.syncNativeAlarms(), /offline/);
  assert.equal(h.calls.length, 0);
});

test('overlapping synchronization shares one request sequence', async () => {
  const h = await setup();
  await Promise.all([h.exports.syncNativeAlarms(), h.exports.syncNativeAlarms()]);
  assert.equal(h.calls.filter(([name]) => name === 'sync').length, 1);
});

test('logout clears local alarms even without an FCM token', async () => {
  const h = await setup();
  await h.exports.unregisterNativeDevice();
  assert.equal(h.calls[0][0], 'clear');
  h.calls.length = 0;
  await h.exports.syncNativeAlarms();
  assert.equal(h.calls.length, 0);
});

test('iOS retains the existing local-notification path', async () => {
  const h = await setup('ios');
  await h.exports.syncNativeAlarms();
  assert.ok(h.calls.some(([name]) => name === 'iosSchedule'));
  assert.ok(!h.calls.some(([name]) => name === 'sync' || name === 'action'));
});

test('per-alarm options override defaults in the saved Android schedule', async () => {
  const h = await setup();
  h.api.getAlarms = async () => ({alarms:[{id:9,title:'Custom',meeting_status:'confirmed',remind_at:new Date(Date.now()+60000).toISOString(),alarm_options:{snooze_minutes:1,alarm_sound:'radar',repeat_chime:false,immersive_alarm:false,sound_enabled:true}}]});
  await h.exports.syncNativeAlarms();
  const row=h.calls.find(([name]) => name==='sync')[1].alarms[0];
  assert.equal(row.snooze,1); assert.equal(row.sound,'radar'); assert.equal(row.repeat,false); assert.equal(row.immersive,false);
});


test('cadence reminders retain their kind and use the notification sound', async () => {
  const h = await setup();
  h.api.getAlarms = async () => ({alarms:[{id:9,kind:'reminder',title:'Reminder',remind_at:new Date(Date.now()+60000).toISOString(),meeting_status:'confirmed',alarm_options:{notification_sound:'soft',alarm_sound:'siren'}}]});
  await h.exports.syncNativeAlarms();
  const row=h.calls.find(([name]) => name === 'sync')[1].alarms[0];
  assert.equal(row.kind,'reminder'); assert.equal(row.sound,'soft');
});


test('Android carries custom sound, silent length and retry/vibration overrides into offline schedule', async () => {
  const h=await setup();
  h.api.getAlarms=async()=>({alarms:[{id:9,kind:'alarm',title:'Custom',remind_at:new Date(Date.now()+60000).toISOString(),meeting_status:'confirmed',alarm_options:{alarm_sound:'custom_12345678-1234-1234-1234-123456789abc',notification_duration_seconds:0,alarm_duration_seconds:15,missed_alarm_retries:0,vibration_enabled:false}}]});
  await h.exports.syncNativeAlarms();
  const row=h.calls.find(([name])=>name==='sync')[1].alarms[0];
  assert.ok(row.sound.startsWith('custom_'));assert.equal(row.duration,15);assert.equal(row.notification_duration,0);assert.equal(row.max_retries,0);assert.equal(row.vibrate,false);
});

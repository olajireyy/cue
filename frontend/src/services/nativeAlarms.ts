import { eventCountdown } from './eventTime';
import { Capacitor, registerPlugin } from '@capacitor/core';
import { App as NativeApp } from '@capacitor/app';
import { LocalNotifications, type LocalNotificationSchema } from '@capacitor/local-notifications';
import { PushNotifications } from '@capacitor/push-notifications';
import { api } from './api';

export const isNativeApp = Capacitor.isNativePlatform();
export const isAndroidNativeApp = isNativeApp && Capacitor.getPlatform() === 'android';
const CueAlarmSettings = registerPlugin<{
  getStatus: () => Promise<{ fullScreen: boolean }>;
  openFullScreenSettings: () => Promise<void>;
}>('CueAlarmSettings');
let nativePushToken: string | null = null;
type DeviceAction = { meeting_id?: number; uuid: string; alarm_id: number; expected_at: number; target_at: number; action: string };
const CueDeviceAlarms = registerPlugin<{
  configure: (options: { owner: number; origin: string; csrf: string }) => Promise<void>;
  setOwner: (options: { owner: number }) => Promise<void>;
  sync: (options: { owner: number; alarms: unknown[]; preferences?: Record<string,unknown> }) => Promise<void>;
  clear: () => Promise<void>;
  pendingActions: () => Promise<{ actions: DeviceAction[] }>;
  acknowledge: (options: { uuid: string }) => Promise<void>;
  owns: (options: { id: number }) => Promise<{ owned: boolean }>;
}>('CueDeviceAlarms');
let alarmOwner: number | null = null;
let syncInFlight: Promise<void> | null = null;

export async function pendingDeviceActions(): Promise<DeviceAction[]> {
  if (!isAndroidNativeApp) return [];
  return CueDeviceAlarms.pendingActions().then((value) => value.actions).catch(() => []);
}

export async function deviceOwnsAlarm(id: number) {
  if (!isAndroidNativeApp) return false;
  return CueDeviceAlarms.owns({ id }).then((result) => result.owned).catch(() => false);
}

export async function unregisterNativeDevice() {
  alarmOwner = null;
  if (isAndroidNativeApp) await CueDeviceAlarms.clear();
  if (isNativeApp) {
    const pending = await LocalNotifications.getPending();
    if (pending.notifications.length) await LocalNotifications.cancel({ notifications: pending.notifications });
  }
  if (!nativePushToken) return;
  const oldToken = nativePushToken;
  nativePushToken = null;
  try { await api.unregisterNativeDevice(oldToken); }
  finally { await PushNotifications.unregister(); }
}

async function registerNativePush() {
  const permission = await PushNotifications.checkPermissions();
  if (permission.receive !== 'granted') return;
  await PushNotifications.register();
}

// Android locks a channel's alert importance after first creation. A new
// version ensures existing installs receive the current high-priority setup.
const channelId = (sound: string) => `cue-${sound}-v2`;
const soundName = (sound: string) => sound.startsWith('custom_') ? 'cue_cue.wav' : `cue_${sound}.wav`;

export async function nativeAlarmStatus() {
  if (!isNativeApp) return { enabled: false, exact: false, fullScreen: false };
  const permission = await LocalNotifications.checkPermissions();
  const exact = Capacitor.getPlatform() === 'android'
    ? (await LocalNotifications.checkExactNotificationSetting()).exact_alarm === 'granted'
    : true;
  const fullScreen = isAndroidNativeApp
    ? await CueAlarmSettings.getStatus().then((status) => status.fullScreen).catch(() => false)
    : true;
  return { enabled: permission.display === 'granted', exact, fullScreen };
}

export async function enableNativeAlarms() {
  if (!isNativeApp) return false;
  const permission = await LocalNotifications.requestPermissions();
  if (permission.display !== 'granted') return false;
  void registerNativePush().catch((error) => console.warn('Native push registration unavailable:', error));
  await syncNativeAlarms();
  return true;
}

export async function requestExactNativeAlarms() {
  if (Capacitor.getPlatform() !== 'android') return true;
  const result = await LocalNotifications.changeExactNotificationSetting();
  if (result.exact_alarm === 'granted') await syncNativeAlarms();
  return result.exact_alarm === 'granted';
}

export async function requestFullScreenNativeAlarms() {
  if (!isAndroidNativeApp) return true;
  await CueAlarmSettings.openFullScreenSettings();
  return false;
}

async function prepareChannels() {
  if (Capacitor.getPlatform() !== 'android') return;
  for (const [sound, label] of [['morning', 'Morning chimes'], ['crystal', 'Crystal bells'], ['cue', 'Cue classic'], ['soft', 'Soft bells'], ['urgent', 'Urgent signal'], ['radar','Radar'], ['siren','Siren'], ['pulse','Rapid pulse'], ['silent', 'Silent alarms']] as const) {
    await LocalNotifications.createChannel({ id: channelId(sound), name: label, description: 'Cue meeting alarms', importance: 5, visibility: 1, sound: soundName(sound), vibration: true });
  }
}

export function syncNativeAlarms(): Promise<void> {
  if (syncInFlight) return syncInFlight;
  syncInFlight = performAlarmSync().finally(() => { syncInFlight = null; });
  return syncInFlight;
}

async function performAlarmSync() {
  if (!isNativeApp) return;
  const owner = alarmOwner;
  if (isAndroidNativeApp && !owner) return;
  const status = await nativeAlarmStatus();
  if (!status.enabled) return;
  if (isAndroidNativeApp) {
    const config = await api.getPushConfig();
    await CueDeviceAlarms.configure({ owner: owner!, origin: (import.meta.env.VITE_CUE_API_ORIGIN || window.location.origin).replace(/\/$/, ''), csrf: config.csrf_token });
    const pending = await CueDeviceAlarms.pendingActions();
    for (const action of pending.actions) {
      if (alarmOwner !== owner) return;
      await api.applyNativeAlarmAction(action);
      if (alarmOwner !== owner) return;
      await CueDeviceAlarms.acknowledge({ uuid: action.uuid });
    }
  }
  const [result, prefs] = await Promise.all([api.getAlarms(), api.getRules()]);
  if (isAndroidNativeApp && alarmOwner !== owner) return;
  await prepareChannels();
  const now = Date.now();
  const sound = prefs.sound_enabled ? (prefs.alarm_sound || 'morning') : 'silent';
  const alarms = result.alarms
    .filter((alarm) => !alarm.triggered && alarm.meeting_status !== 'dismissed' && alarm.meeting_status !== 'pending' && Number.isSafeInteger(alarm.id) && alarm.id > 0 && alarm.id < 2147483647)
    .map((alarm) => ({ alarm, at: new Date(alarm.remind_at_utc || alarm.remind_at) }))
    .filter(({ at }) => Number.isFinite(at.getTime()) && at.getTime() > now - (isAndroidNativeApp ? 15 * 60_000 : 0))
    .sort((a, b) => a.at.getTime() - b.at.getTime())
    .slice(0, 60);
  if (isAndroidNativeApp) {
    const legacy = (await LocalNotifications.getPending()).notifications.filter((item) => item.extra?.cueAlarmId);
    if (legacy.length) await LocalNotifications.cancel({ notifications: legacy });
    if (alarmOwner !== owner) return;
    await CueDeviceAlarms.sync({ owner, preferences: {...prefs}, alarms: alarms.map(({ alarm, at }) => ({
      id: alarm.id, kind: alarm.kind || 'alarm', event_at: alarm.event_at, at: at.getTime(), title: alarm.title, source_caption: alarm.source_caption || '', meeting: alarm.meeting_id, retries: alarm.automatic_snooze_count || 0, status: alarm.alarm_status,
      body: [alarm.starts_at_display, alarm.location].filter(Boolean).join(' · '), location: alarm.location,
      details: alarm.source_excerpt || '',
      sound: (alarm.alarm_options?.sound_enabled ?? prefs.sound_enabled) ? (alarm.kind === 'reminder' ? alarm.alarm_options?.notification_sound || prefs.notification_sound || 'cue' : alarm.alarm_options?.alarm_sound || prefs.alarm_sound || 'morning') : 'silent',
      duration: alarm.alarm_options?.alarm_duration_seconds ?? prefs.alarm_duration_seconds ?? 60,
      notification_duration: alarm.alarm_options?.notification_duration_seconds ?? prefs.notification_duration_seconds ?? 3,
      max_retries: alarm.alarm_options?.missed_alarm_retries ?? prefs.missed_alarm_retries ?? 2,
      vibrate: alarm.alarm_options?.vibration_enabled ?? prefs.vibration_enabled ?? true,
      snooze: alarm.alarm_options?.snooze_minutes ?? prefs.snooze_minutes ?? 5,
      repeat: alarm.kind !== 'reminder' && (alarm.alarm_options?.repeat_chime ?? prefs.repeat_chime ?? true),
      immersive: alarm.kind !== 'reminder' && (alarm.alarm_options?.immersive_alarm ?? prefs.immersive_alarm ?? true),
    })) });
    window.dispatchEvent(new Event('cue:device-alarms-synced'));
    if (nativePushToken) await api.syncNativeDevice(nativePushToken, Object.fromEntries(alarms.map(({ alarm }) => [String(alarm.id), alarm.remind_at])));
    return;
  }
  const soundFor = (alarm: typeof alarms[number]['alarm']) => (alarm.kind !== 'reminder' || (alarm.alarm_options?.notification_duration_seconds ?? prefs.notification_duration_seconds ?? 3)>0) && (alarm.alarm_options?.sound_enabled ?? prefs.sound_enabled) ? (alarm.kind === 'reminder' ? alarm.alarm_options?.notification_sound || prefs.notification_sound || 'cue' : alarm.alarm_options?.alarm_sound || prefs.alarm_sound || 'morning') : 'silent';
  const wanted = new Map(alarms.map(({ alarm, at }) => [alarm.id, { alarm, at }]));
  const pending = (await LocalNotifications.getPending()).notifications.filter((item) => item.extra?.cueAlarmId);
  const stale = pending.filter((item) => {
    const target = wanted.get(item.id);
    return !target || new Date(item.schedule?.at || 0).getTime() !== target.at.getTime() || item.extra?.sound !== soundFor(target.alarm);
  });
  if (stale.length) await LocalNotifications.cancel({ notifications: stale.map(({ id }) => ({ id })) });
  const retained = new Set(pending.filter((item) => !stale.some((old) => old.id === item.id)).map((item) => item.id));
  const notifications: LocalNotificationSchema[] = alarms.filter(({ alarm }) => !retained.has(alarm.id)).map(({ alarm, at }) => ({
    id: alarm.id,
    title: `${alarm.kind && alarm.kind !== 'alarm' ? eventCountdown(alarm.event_at,at.getTime()) : 'Alarm now'} · ${alarm.title}`,
    body: `${[alarm.starts_at_display, alarm.location].filter(Boolean).join(' · ')}. ${alarm.kind === 'reminder' ? 'Tap for details.' : alarm.kind === 'heads_up' ? 'Got it acknowledges this alert; your alarm stays set.' : 'Tap to snooze or dismiss.'}`,
    schedule: { at, allowWhileIdle: status.exact },
    isExactNotification: status.exact,
    sound: soundFor(alarm) === 'silent' ? undefined : soundName(soundFor(alarm)),
    channelId: channelId(soundFor(alarm)),
    actionTypeId: alarm.kind === 'reminder' ? 'cue-reminder' : alarm.kind === 'heads_up' ? 'cue-heads-up' : 'cue-alarm',
    interruptionLevel: 'timeSensitive',
    foreground: false,
    ongoing: alarm.kind !== 'reminder',
    autoCancel: alarm.kind === 'reminder',
    extra: { cueAlarmId: alarm.id, cueMeetingId: alarm.meeting_id, sound: soundFor(alarm) },
  }));
  if (notifications.length) await LocalNotifications.schedule({ notifications });
  if (nativePushToken) {
    await api.syncNativeDevice(nativePushToken, Object.fromEntries(alarms.map(({ alarm }) => [String(alarm.id), alarm.remind_at])));
  }
}

export async function startNativeAlarmSync(owner?: number) {
  if (!isNativeApp) return () => {};
  if (isAndroidNativeApp) {
    if (!owner) return () => {};
    alarmOwner = owner;
    await CueDeviceAlarms.setOwner({ owner });
  }
  const safeSync = () => { void syncNativeAlarms().catch((error) => console.warn('Cue could not sync device alarms:', error)); };
  const openNativeUrl = async (rawUrl: string) => {
    try {
      const url = new URL(rawUrl);
      if (url.protocol !== 'cue:' || url.host !== 'open') return;
      const actionId = url.searchParams.get('action');
      const meetingId = Number(url.searchParams.get('meeting'));
      const alarmId = Number(url.searchParams.get('alarm'));
      if (actionId === 'approve' && Number.isSafeInteger(meetingId) && meetingId > 0) {
        await api.confirmMeeting(meetingId);
        window.history.pushState({}, '', `/schedule?meeting=${meetingId}`);
      } else if (actionId === 'snooze' && Number.isSafeInteger(alarmId) && alarmId > 0) {
        await api.snoozeAlarm(alarmId, Number(url.searchParams.get('minutes')) || 5);
        window.history.pushState({}, '', '/schedule');
      } else if (actionId === 'dismiss' && Number.isSafeInteger(alarmId) && alarmId > 0) {
        await api.dismissAlarm(alarmId);
        window.history.pushState({}, '', '/schedule');
      } else {
        url.searchParams.delete('action');
        window.history.pushState({}, '', `${url.pathname}${url.search}` || '/schedule');
      }
      window.dispatchEvent(new PopStateEvent('popstate'));
      safeSync();
    } catch (error) {
      console.warn('Cue could not complete the notification action:', error);
    }
  };
  const registration = await PushNotifications.addListener('registration', ({ value }) => {
    const platform = Capacitor.getPlatform();
    if (platform !== 'ios' && platform !== 'android') return;
    nativePushToken = value;
    void api.registerNativeDevice(platform, value).then(safeSync).catch((error) => console.warn('Cue could not register this device:', error));
  });
  const registrationError = await PushNotifications.addListener('registrationError', (error) => console.warn('Native push registration failed:', error));
  const pushed = await PushNotifications.addListener('pushNotificationActionPerformed', async ({ actionId, notification }) => {
    const data = notification.data || {};
    const meetingId = Number(data.cue_meeting_id);
    if (['snooze','dismiss','cancel-alarm'].includes(actionId) && Number(data.cue_alarm_id) > 0) {
      try {
        const id=Number(data.cue_alarm_id);
        if(actionId==='cancel-alarm') await api.cancelEventAlarm(id);
        else if(actionId==='dismiss') await api.dismissAlarm(id);
        else await api.snoozeAlarm(id);
        safeSync();
      } catch(error) { console.warn('Alarm action was not saved:',error); }
      return;
    }
    if (['approve','dismiss-update'].includes(actionId) && Number(data.cue_notification_id) > 0) {
      try { await api.applyDiscoveryAction(Number(data.cue_notification_id), actionId === 'approve' ? 'approve' : 'dismiss'); safeSync(); }
      catch (error) { console.warn('Notification action was not saved:', error); }
      return;
    }
    if (actionId === 'approve' && Number.isSafeInteger(meetingId) && meetingId > 0) {
      try {
        await api.confirmMeeting(meetingId);
        data.url = `/schedule?meeting=${meetingId}`;
      } catch (error) {
        console.warn('Cue could not approve the meeting from the notification:', error);
        data.url = `/inbox?meeting=${meetingId}`;
      }
    }
    window.history.pushState({}, '', typeof data.url === 'string' ? data.url : '/schedule');
    window.dispatchEvent(new PopStateEvent('popstate'));
    safeSync();
  });
  const urlOpened = await NativeApp.addListener('appUrlOpen', ({ url }) => { void openNativeUrl(url); });
  const launchUrl = await NativeApp.getLaunchUrl();
  if (launchUrl?.url) void openNativeUrl(launchUrl.url);
  await LocalNotifications.registerActionTypes({ types: [
    { id: 'cue-heads-up', actions: [{id:'dismiss',title:'Got it'}, {id:'cancel-alarm',title:'Cancel alarm',destructive:true}, {id:'details',title:'Details',foreground:true}] },
    { id: 'cue-alarm-set', actions: [{id:'dismiss-update',title:'Dismiss alarm'}, {id:'details',title:'Details',foreground:true}] },
    { id: 'cue-reminder', actions: [{id:'cancel-alarm',title:'Cancel alarm',destructive:true}, { id: 'details', title: 'Details', foreground: true }] },
    { id: 'cue-alarm', actions: [
      { id: 'snooze', title: 'Snooze' }, { id: 'dismiss', title: 'Dismiss', destructive: true }, { id: 'details', title: 'Details', foreground: true },
    ] },
    { id: 'cue-meeting', actions: [
      { id: 'approve', title: 'Approve & set alarm' }, { id: 'review', title: 'Review', foreground: true }, {id:'dismiss-update', title:'Dismiss',destructive:true},
    ] },
    { id: 'cue-open', actions: [{ id: 'open', title: 'Open Cue' }] },
  ] });
  const action = await LocalNotifications.addListener('localNotificationActionPerformed', async ({ actionId, notification }) => {
    const alarmId = Number(notification.extra?.cueAlarmId);
    if (!Number.isSafeInteger(alarmId) || alarmId <= 0) return;
    try {
      if (actionId === 'cancel-alarm') {
        await api.cancelEventAlarm(alarmId);
      } else if (actionId === 'snooze') {
        await api.snoozeAlarm(alarmId);
      } else if (actionId === 'dismiss') {
        await api.dismissAlarm(alarmId);
      } else {
        window.history.pushState({}, '', `/schedule?meeting=${notification.extra?.cueMeetingId || ''}`);
        window.dispatchEvent(new PopStateEvent('popstate'));
      }
      await LocalNotifications.removeDeliveredNotifications({ notifications: [notification] });
      safeSync();
    } catch (error) {
      console.warn('Cue could not complete the device alarm action:', error);
    }
  });
  const received = await PushNotifications.addListener('pushNotificationReceived', safeSync);
  window.addEventListener('online', safeSync);
  const state = await NativeApp.addListener('appStateChange', ({ isActive }) => { if (isActive) safeSync(); });
  safeSync();
  void registerNativePush().catch((error) => console.warn('Native push registration unavailable:', error));
  const interval = window.setInterval(safeSync, 60000);
  const counts = safeSync;
  window.addEventListener('cue:counts-changed', counts);
  window.addEventListener('cue:alarm-preferences-changed', counts);
  return () => { window.removeEventListener('online', safeSync); void received.remove(); void registration.remove(); void registrationError.remove(); void pushed.remove(); void urlOpened.remove(); void action.remove(); void state.remove(); window.clearInterval(interval); window.removeEventListener('cue:counts-changed', counts); window.removeEventListener('cue:alarm-preferences-changed', counts); };
}

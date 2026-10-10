import { friendlyError } from '../services/friendlyError';
import { soundAudio } from '../services/sounds';
import { eventCountdown } from '../services/eventTime';
import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../services/api';
import { deviceOwnsAlarm } from '../services/nativeAlarms';
import { Alarm, DueAlarm, UserPreferences } from '../types';
import { useToast } from './useToast';

export type AlarmOptions = Pick<UserPreferences, 'sound_enabled' | 'alarm_sound' | 'snooze_minutes' | 'repeat_chime' | 'immersive_alarm' | 'alarm_duration_seconds' | 'notification_duration_seconds' | 'missed_alarm_retries' | 'vibration_enabled'>;

const defaultAlarmOptions: AlarmOptions = {
  sound_enabled: true,
  alarm_sound: 'morning',
  snooze_minutes: 5,
  repeat_chime: true,
  immersive_alarm: true,
};

let activeAlarmAudio: HTMLAudioElement | null = null;
let fallbackAlarmTimer: number | null = null;

function stopContinuousAlarmSound() {
  if (fallbackAlarmTimer !== null) window.clearInterval(fallbackAlarmTimer);
  fallbackAlarmTimer = null;
  if (activeAlarmAudio) {
    activeAlarmAudio.pause();
    activeAlarmAudio.currentTime = 0;
  }
  activeAlarmAudio = null;
}

export function playChimeSound(sound: AlarmOptions['alarm_sound'] = 'morning', seconds=3) {
  if(seconds<=0) return;
  const audio=soundAudio(sound || 'morning');
  audio.loop=true;
  void audio.play().then(()=>window.setTimeout(()=>audio.pause(),seconds*1000)).catch(() => fallbackChimeSound(sound,seconds));
  return ()=>audio.pause();
}

function fallbackChimeSound(sound: AlarmOptions['alarm_sound'] = 'morning', seconds=3) {
  try {
    const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const playTone = (freq: number, startTime: number, duration: number, volume: number) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = sound === 'urgent' ? 'triangle' : 'sine';
      osc.frequency.setValueAtTime(freq, startTime);
      gain.gain.setValueAtTime(volume, startTime);
      gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(startTime);
      osc.stop(startTime + duration);
    };
    const now = ctx.currentTime;
    const notes = sound === 'soft'
      ? [[523.25, 0, 0.5, 0.12], [659.25, 0.28, 0.65, 0.10]]
      : sound === 'morning'
        ? [[659.25, 0, 0.5, 0.2], [783.99, 0.18, 0.55, 0.19], [987.77, 0.38, 0.65, 0.18], [1318.51, 0.62, 0.75, 0.15]]
        : sound === 'crystal'
          ? [[1046.5, 0, 0.75, 0.16], [1318.51, 0.22, 0.85, 0.14], [1567.98, 0.46, 1, 0.12]]
      : sound === 'urgent'
        ? [[784, 0, 0.3, 0.27], [784, 0.4, 0.3, 0.27], [1046.5, 0.8, 0.45, 0.26]]
        : [[587.33, 0, 0.35, 0.25], [880, 0.22, 0.35, 0.25], [1174.66, 0.44, 0.55, 0.25]];
    for (let offset=0; offset<seconds; offset+=1.5) {
      notes.forEach(([freq, noteOffset, duration, volume]) => {
        const remaining=seconds-offset-noteOffset;
        if (remaining>0) playTone(freq, now+offset+noteOffset, Math.min(duration,remaining), volume);
      });
    }
    window.setTimeout(() => { void ctx.close(); }, seconds*1000+100);
  } catch (e) {
    console.error('Audio chime failed:', e);
  }
}

function startContinuousAlarmSound(sound: AlarmOptions['alarm_sound'] = 'morning') {
  stopContinuousAlarmSound();
  const audio = soundAudio(sound || 'morning');
  audio.loop = true;
  audio.preload = 'auto';
  audio.volume = sound === 'soft' ? 0.72 : sound === 'crystal' ? 0.9 : 1;
  activeAlarmAudio = audio;
  void audio.play().catch(() => {
    if (activeAlarmAudio !== audio) return;
    playChimeSound(sound);
    const delay = sound === 'urgent' ? 1800 : sound === 'soft' ? 3600 : 2500;
    fallbackAlarmTimer = window.setInterval(() => playChimeSound(sound), delay);
  });
  return stopContinuousAlarmSound;
}

export function useAlarms(pollInterval = 10000) {
  const desktopCompanion = /CueDesktop\//.test(navigator.userAgent);
  const [alarms, setAlarms] = useState<Alarm[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeDueAlarm, setActiveDueAlarm] = useState<DueAlarm | null>(null);
  const [alarmOptions, setAlarmOptions] = useState<AlarmOptions>(defaultAlarmOptions);
  const { showToast } = useToast();
  const isMounted = useRef(true);
  const lastAlertedId = useRef<string | null>(null);

  const showSystemNotification = useCallback(async (alarm: DueAlarm, requestPermission = false) => {
    if (!('Notification' in window)) return 'unsupported' as const;
    let permission = Notification.permission;
    if (permission === 'default' && requestPermission) {
      permission = await Notification.requestPermission();
    }
    if (permission === 'granted') {
      const kind = alarm.kind || 'alarm';
      const title = `${kind !== 'alarm' ? eventCountdown(alarm.event_at) : 'Alarm now'} · ${alarm.title}`;
      const excerpt = alarm.source_excerpt ? ` · “${alarm.source_excerpt.length > 85 ? alarm.source_excerpt.slice(0, 84).trimEnd() + '…' : alarm.source_excerpt}”` : '';
      const options = {
        silent: alarm.alarm_options?.sound_enabled === false || (kind === 'reminder' && alarm.alarm_options?.notification_duration_seconds === 0),
        body: `${alarm.starts_at_display}${alarm.location ? ` · ${alarm.location}` : ''}${excerpt}. ${kind === 'reminder' ? 'Open for details or cancel the remaining alarm.' : kind === 'heads_up' ? 'Got it acknowledges this alert; your alarm stays set.' : 'Open to snooze or dismiss.'}`,
        icon: '/icon-192.png',
      };
      try {
        const registration = 'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistration('/') : undefined;
        if (registration?.active) {
          const actions = kind === 'reminder'
            ? [{ action: 'cancel-alarm', title: 'Cancel alarm' }, { action: 'open', title: 'Details' }]
            : kind === 'heads_up'
              ? [{ action: 'dismiss', title: 'Got it' }, { action: 'cancel-alarm', title: 'Cancel alarm' }, { action: 'open', title: 'Details' }]
              : [{ action: 'snooze', title: 'Snooze' }, { action: 'dismiss', title: 'Dismiss' }];
          const notificationOptions = {
            ...options,
            tag: `cue-alarm-${alarm.alarm_id}`,
            data: { url: `/schedule?meeting=${alarm.meeting_id}`, alarmId: alarm.alarm_id,
              meetingId: alarm.meeting_id, notificationType: kind },
            actions,
          };
          await registration.showNotification(title, notificationOptions);
          return permission;
        }
      } catch { /* Browsers without actionable local notifications can still show a basic notice. */ }
      const notice = new Notification(title, options);
      notice.onclick = () => { window.location.assign(`/schedule?meeting=${alarm.meeting_id}`); };
    }
    return permission;
  }, []);

  const fetchAlarms = useCallback(async () => {
    try {
      const data = await api.getAlarms();
      if (isMounted.current) {
        setAlarms(data.alarms || []);
        setLoading(false);
      }
    } catch (err) {
      if (isMounted.current) setLoading(false);
    }
  }, []);

  const checkDue = useCallback(async () => {
    // The Windows companion owns due alarms and their offline action queue.
    // Polling here would create a second, hidden WebView alarm and sound.
    if (desktopCompanion) return;
    try {
      if (navigator.onLine === false) return;
      const data = await api.getDueAlarms();
      if (!isMounted.current) return;
      for (const reminder of data.due_alarms.filter(a => a.kind === 'reminder')) {
        if (await deviceOwnsAlarm(reminder.alarm_id)) continue;
        const key = `cue:reminder-seen:${reminder.alarm_id}:${reminder.remind_at}`;
        if (!sessionStorage.getItem(key)) {
          sessionStorage.setItem(key, '1');
          showToast(`${eventCountdown(reminder.event_at)} · ${reminder.title}`, 'info');
          if (reminder.alarm_options?.sound_enabled !== false) playChimeSound(reminder.alarm_options?.notification_sound || 'cue',reminder.alarm_options?.notification_duration_seconds ?? 3);
          if (localStorage.getItem('cue_push_enabled') !== 'true') void showSystemNotification(reminder);
        }
        await api.dismissAlarm(reminder.alarm_id);
      }
      data.due_alarms = data.due_alarms.filter(a => a.kind !== 'reminder');
      setActiveDueAlarm((current) => current?.is_preview || data.due_alarms.some((alarm) => alarm.alarm_id === current?.alarm_id && alarm.remind_at === current?.remind_at) ? current : null);
      if (!data.due_alarms.length) lastAlertedId.current = null;
      if (isMounted.current) setAlarmOptions({
        sound_enabled: data.sound_enabled ?? true,
        alarm_sound: data.alarm_sound || 'morning',
        snooze_minutes: data.snooze_minutes || 5,
        repeat_chime: data.repeat_chime ?? true,
        immersive_alarm: data.immersive_alarm ?? true,
        ...data.due_alarms[0]?.alarm_options,
      });
      if (isMounted.current && data.due_alarms && data.due_alarms.length > 0) {
        const topDue = data.due_alarms[0];
        if (await deviceOwnsAlarm(topDue.alarm_id)) {
          if (isMounted.current) setActiveDueAlarm((current) => current?.is_preview ? current : null);
          return;
        }
        if (lastAlertedId.current !== `${topDue.alarm_id}:${topDue.remind_at}`) {
          lastAlertedId.current = `${topDue.alarm_id}:${topDue.remind_at}`;
          setActiveDueAlarm(topDue);

          if (localStorage.getItem('cue_push_enabled') !== 'true') {
            void showSystemNotification(topDue);
          }
        }
      }
    } catch (err) {
      // Ignore polling errors
    }
  }, [desktopCompanion, showSystemNotification, showToast]);

  const previewAlarm = useCallback(async (soundEnabled = true, showDesktopNotification = true, previewOptions?: AlarmOptions, kind: 'alarm' | 'heads_up' = 'alarm') => {
    const eventTime = new Date(Date.now() + (kind === 'heads_up' ? 15 : 0) * 60_000);
    const preview: DueAlarm = {
      alarm_id: 0,
      meeting_id: 0,
      kind,
      title: 'Project review with the team',
      source_caption: 'From Ada in Project Team',
      source_excerpt: 'Hi team, our project review is today at 8:30 PM in the main hall. Please bring the updated presentation and the latest report.',
      starts_at_display: eventTime.toLocaleString(undefined, { weekday: 'long', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' }),
      event_countdown: 'Event in 15 minutes',
      location: 'Main hall',
      remind_at: new Date().toISOString(),
      is_preview: true,
    };
    setActiveDueAlarm(preview);
    if (previewOptions) setAlarmOptions(previewOptions);
    if (!previewOptions) setAlarmOptions((current) => ({ ...current, sound_enabled: soundEnabled }));
    const permission = showDesktopNotification
      ? await showSystemNotification(preview, true)
      : ('Notification' in window ? Notification.permission : 'unsupported' as const);
    if (!showDesktopNotification) {
      showToast('Alarm preview opened.', 'success');
    } else if (permission === 'granted') {
      showToast(showDesktopNotification
        ? 'Alarm preview opened with a system notification.'
        : 'Alarm preview opened.', 'success');
    } else if (permission === 'denied') {
      showToast('Alarm preview opened. System notifications are blocked in browser settings.', 'warning');
    } else if (permission === 'unsupported') {
      showToast('Alarm preview opened. This browser does not support system notifications.', 'warning');
    } else {
      showToast('Alarm preview opened. Allow notifications to receive system alerts.', 'info');
    }
    return permission;
  }, [showSystemNotification, showToast, alarmOptions.alarm_sound]);

  useEffect(() => {
    isMounted.current = true;
    fetchAlarms();
    if (!desktopCompanion) checkDue();

    const interval = desktopCompanion ? undefined : setInterval(checkDue, pollInterval);
    const checkOnReturn = () => { if (!document.hidden) void checkDue(); };
    window.addEventListener('focus', checkOnReturn);
    window.addEventListener('cue:alarm-preferences-changed', checkOnReturn);
    const nativeSynced = () => setActiveDueAlarm((current) => current?.is_preview ? current : null);
    window.addEventListener('cue:device-alarms-synced', nativeSynced);
    document.addEventListener('visibilitychange', checkOnReturn);
    return () => {
      isMounted.current = false;
      if (interval !== undefined) clearInterval(interval);
      window.removeEventListener('focus', checkOnReturn);
      window.removeEventListener('cue:alarm-preferences-changed', checkOnReturn);
      window.removeEventListener('cue:device-alarms-synced', nativeSynced);
      document.removeEventListener('visibilitychange', checkOnReturn);
    };
  }, [desktopCompanion, fetchAlarms, checkDue, pollInterval]);

  // While an alarm is actively ringing, poll frequently (every 2s) so that
  // dismissing the alarm on another device (Android / Windows) silences and
  // closes this modal promptly.
  useEffect(() => {
    if (desktopCompanion || !activeDueAlarm || activeDueAlarm.is_preview) return;
    const fastPoll = window.setInterval(checkDue, 2000);
    return () => window.clearInterval(fastPoll);
  }, [desktopCompanion, activeDueAlarm?.alarm_id, activeDueAlarm?.remind_at, checkDue]);

  useEffect(() => {
    if (!activeDueAlarm || !alarmOptions.sound_enabled) return stopContinuousAlarmSound;
    const seconds=alarmOptions.alarm_duration_seconds ?? 60;
    const stop=alarmOptions.repeat_chime ? startContinuousAlarmSound(alarmOptions.alarm_sound) : playChimeSound(alarmOptions.alarm_sound,seconds);
    const timer=window.setTimeout(()=>stop?.(),seconds*1000);
    return ()=>{window.clearTimeout(timer);stop?.();};
  }, [activeDueAlarm, alarmOptions.sound_enabled, alarmOptions.alarm_sound, alarmOptions.repeat_chime, alarmOptions.alarm_duration_seconds]);

  useEffect(() => {
    if (!activeDueAlarm) return;
    if (activeDueAlarm.is_preview) return;
    const alarm = activeDueAlarm;
    const timer = window.setTimeout(() => {
      stopContinuousAlarmSound();
      const retry = alarm.kind !== 'heads_up' && (alarm.automatic_snooze_count || 0) < (alarmOptions.missed_alarm_retries ?? 2);
      const expected = new Date(alarm.remind_at_utc || alarm.remind_at).getTime();
      void api.applyNativeAlarmAction({ alarm_id: alarm.alarm_id, expected_at: expected,
        target_at: retry ? Date.now() + alarmOptions.snooze_minutes * 60000 : expected,
        action: retry ? 'auto_snooze' : 'missed' }).then(() => {
          setActiveDueAlarm(null); lastAlertedId.current = null; void fetchAlarms();
          window.dispatchEvent(new Event('cue:counts-changed'));
        }).catch(() => { /* No connection: keep the visible controls; do not continue audio. */ });
    }, (alarmOptions.alarm_duration_seconds ?? 60)*1000);
    return () => window.clearTimeout(timer);
  }, [activeDueAlarm, alarmOptions.snooze_minutes, alarmOptions.alarm_duration_seconds, alarmOptions.missed_alarm_retries, fetchAlarms]);

  const toggleAlarm = async (alarmId: number) => {
    try {
      const res = await api.toggleAlarm(alarmId);
      setAlarms((prev) =>
        prev.map((a) => (a.id === alarmId ? { ...a, triggered: res.triggered } : a))
      );
      showToast(res.message, 'info');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to toggle alarm'), 'error');
    }
  };

  const dismissDueAlarm = async () => {
    if (!activeDueAlarm) return;
    if (activeDueAlarm.is_preview) {
      setActiveDueAlarm(null);
      showToast('Alarm preview closed', 'info');
      return;
    }
    const id = activeDueAlarm.alarm_id;
    try {
      await api.dismissAlarm(id);
      setActiveDueAlarm(null);
      showToast(activeDueAlarm.kind === 'heads_up' ? 'Advance alert acknowledged. Your alarm is still set.' : 'Alarm dismissed', 'info');
      await fetchAlarms();
      window.dispatchEvent(new Event('cue:counts-changed'));
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to dismiss alarm'), 'error');
    }
  };

  const cancelUpcomingAlarm = async () => {
    if (!activeDueAlarm || activeDueAlarm.is_preview) return;
    try {
      await api.cancelEventAlarm(activeDueAlarm.alarm_id);
      setActiveDueAlarm(null);
      showToast('Alarm and remaining reminders cancelled.', 'info');
      await fetchAlarms();
      window.dispatchEvent(new Event('cue:counts-changed'));
    } catch (error: any) { showToast(friendlyError(error, 'Could not cancel alarm. Please retry.'), 'error'); }
  };

  const snoozeDueAlarm = async (minutes = alarmOptions.snooze_minutes || 5) => {
    if (!activeDueAlarm) return;
    if (activeDueAlarm.is_preview) {
      setActiveDueAlarm(null);
      return;
    }
    const id = activeDueAlarm.alarm_id;
    try {
      await api.snoozeAlarm(id, minutes);
      lastAlertedId.current = null;
      setActiveDueAlarm(null);
      showToast(`Alarm snoozed for ${minutes} minutes`, 'success');
      await fetchAlarms();
      window.dispatchEvent(new Event('cue:counts-changed'));
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to snooze alarm'), 'error');
    }
  };

  return {
    alarms,
    loading,
    activeDueAlarm,
    alarmOptions,
    refetch: fetchAlarms,
    toggleAlarm,
    dismissDueAlarm,
    cancelUpcomingAlarm,
    snoozeDueAlarm,
    previewChime: playChimeSound,
    previewAlarm,
  };
}

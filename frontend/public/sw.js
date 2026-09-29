self.addEventListener('install', (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

self.addEventListener('push', (event) => {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch {
    payload = { body: event.data ? event.data.text() : 'A Cue reminder is due.' };
  }
  const isAlarm = Boolean(payload.alarm_id) || payload.notification_type === 'alarm';
  const actions = isAlarm ? [
    { action: 'snooze', title: `Snooze ${payload.snooze_minutes || 5}m` },
    { action: 'dismiss', title: 'Dismiss' },
  ] : payload.meeting_id && payload.notification_type === 'detected' ? [
    { action: 'approve', title: 'Approve & set alarm' },
    { action: 'review', title: 'Review' },
  ] : [{ action: 'open', title: 'Open Cue' }];
  event.waitUntil(self.registration.showNotification(payload.title || 'Cue reminder', {
    body: payload.body || 'A reminder is due.',
    icon: '/icon-192.png',
    badge: '/icon-192.png',
    tag: payload.tag || 'cue-reminder',
    renotify: true,
    requireInteraction: isAlarm,
    silent: false,
    timestamp: Date.now(),
    vibrate: isAlarm ? [300, 120, 300, 120, 700] : [180, 80, 180],
    data: {
      url: payload.url || '/schedule',
      alarmId: payload.alarm_id,
      meetingId: payload.meeting_id,
      snoozeMinutes: payload.snooze_minutes || 5,
      notificationType: payload.notification_type,
      eventTitle: payload.event_title,
    },
    actions,
  }));
});

self.addEventListener('notificationclick', (event) => {
  const data = event.notification.data || {};
  event.notification.close();
  if (event.action === 'dismiss' && data.alarmId) {
    event.waitUntil(fetch(`/api/alarms/dismiss/${data.alarmId}/`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
    }));
    return;
  }
  if (event.action === 'snooze' && data.alarmId) {
    event.waitUntil(fetch(`/api/alarms/snooze/${data.alarmId}/`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
      body: JSON.stringify({ minutes: data.snoozeMinutes || 5 }),
    }));
    return;
  }
  if (event.action === 'approve' && data.meetingId) {
    event.waitUntil((async () => {
      const response = await fetch(`/api/inbox/confirm/${data.meetingId}/`, {
        method: 'POST', credentials: 'include',
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
        body: '{}',
      });
      if (response.ok) {
        await self.registration.showNotification(`Alarm set${data.eventTitle ? ` · ${data.eventTitle}` : ''}`, {
          body: 'The meeting was approved and its reminder is ready.',
          icon: '/icon-192.png', badge: '/icon-192.png',
          tag: `cue-meeting-approved-${data.meetingId}`,
          data: { url: `/schedule?meeting=${data.meetingId}` },
          actions: [{ action: 'open', title: 'View schedule' }],
        });
      } else {
        await self.registration.showNotification('Open Cue to finish', {
          body: 'Cue could not approve this meeting from the notification.',
          icon: '/icon-192.png', data: { url: data.url || '/inbox' },
        });
      }
    })());
    return;
  }
  event.waitUntil((async () => {
    const target = new URL(data.url || '/schedule', self.location.origin).href;
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (windows.length) {
      await windows[0].navigate(target);
      return windows[0].focus();
    }
    return self.clients.openWindow(target);
  })());
});

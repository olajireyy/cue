self.addEventListener('install', (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

self.addEventListener('push', (event) => {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch {
    payload = { body: event.data ? event.data.text() : 'A Cue reminder is due.' };
  }
  const isAlarm = payload.notification_type === 'alarm' || (!payload.notification_type && Boolean(payload.alarm_id));
  const actions = isAlarm ? [
    { action: 'snooze', title: `Snooze ${payload.snooze_minutes || 5}m` },
    { action: 'dismiss', title: 'Dismiss' },
  ] : payload.meeting_id && payload.notification_type === 'detected' ? [
    { action: 'approve', title: 'Approve & set alarm' },
    { action: 'review', title: 'Review' },
    { action: 'dismiss-update', title: 'Dismiss' },
  ] : payload.notification_type === 'needs_review' ? [{action:'review',title:'Review'}, {action:'dismiss-update',title:'Dismiss'}] : [{ action: 'open', title: 'Details' }];
  event.waitUntil(self.registration.showNotification(payload.title || 'Cue reminder', {
    body: payload.body || 'A reminder is due.',
    icon: '/icon-192.png',
    badge: '/icon-192.png',
    tag: payload.tag || 'cue-reminder',
    renotify: isAlarm || Number(payload.repeat_sequence || 0) > 0,
    requireInteraction: isAlarm,
    silent: false,
    timestamp: Date.now(),
    vibrate: isAlarm ? [300, 120, 300, 120, 700] : [180, 80, 180],
    data: {
      url: payload.url || '/schedule',
      alarmId: payload.alarm_id,
      notificationId: payload.notification_id,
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
  if (['approve','dismiss-update'].includes(event.action) && data.notificationId) {
    event.waitUntil((async () => {
      try {
        const configResponse=await fetch('/api/push/config/',{credentials:'include'});
        if(!configResponse.ok) throw new Error('Session unavailable');
        const config=await configResponse.json();
        const response=await fetch('/api/native/discovery-action/',{method:'POST',credentials:'include',
          headers:{'Content-Type':'application/json','X-CSRFToken':config.csrf_token},
          body:JSON.stringify({notification_id:data.notificationId,action:event.action==='approve'?'approve':'dismiss'})});
        if(!response.ok) throw new Error('Action failed');
      } catch {
        await self.registration.showNotification('Action not saved', {body:'Check your connection and open Cue to retry.',icon:'/icon-192.png',data:{url:data.url || '/inbox'}});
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

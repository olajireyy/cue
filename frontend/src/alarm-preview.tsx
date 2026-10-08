import React from 'react';
import { createRoot } from 'react-dom/client';
import { AlarmModal } from './components/AlarmModal';
import './index.css';

const advance = new URLSearchParams(window.location.search).get('kind') === 'heads_up';
const eventTime = new Date(Date.now() + (advance ? 15 : 0) * 60_000);
const startsAt = eventTime.toLocaleString(undefined, { weekday: 'long', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' });

createRoot(document.getElementById('root')!).render(<AlarmModal alarm={{
  alarm_id: 1, meeting_id: 1, title: 'Project review with the team', source_caption: 'From Ada in Project Team',
  source_excerpt: 'Hi team, our project review is today at 8:30 PM in the main hall. Please bring the updated presentation and the latest report.',
  kind: advance ? 'heads_up' : 'alarm', event_countdown: 'Event in 15 minutes',
  starts_at_display: startsAt, location: 'Main hall',
  remind_at: new Date().toISOString(),
}} options={{ sound_enabled: true, snooze_minutes: 5, immersive_alarm: true }} onDismiss={() => {}} onCancelAlarm={() => {}} onSnooze={() => {}} />);

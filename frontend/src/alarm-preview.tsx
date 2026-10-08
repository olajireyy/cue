import React from 'react';
import { createRoot } from 'react-dom/client';
import { AlarmModal } from './components/AlarmModal';
import './index.css';

createRoot(document.getElementById('root')!).render(<AlarmModal alarm={{
  alarm_id: 1, meeting_id: 1, title: 'Project review with the team', source_caption: 'From Ada in Project Team',
  source_excerpt: 'Hi team, our project review is today at 8:30 PM in the main hall. Please bring the updated presentation and the latest report.',
  starts_at_display: 'Thursday, 8 October · 8:30 PM', location: 'Main hall',
  remind_at: new Date().toISOString(),
}} options={{ sound_enabled: true, snooze_minutes: 5, immersive_alarm: true }} onDismiss={() => {}} onCancelAlarm={() => {}} onSnooze={() => {}} />);

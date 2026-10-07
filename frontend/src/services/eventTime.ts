export function eventCountdown(eventAt?: number, now = Date.now()): string {
  if (!eventAt) return 'Upcoming event';
  const minutes = Math.ceil((eventAt-now)/60000);
  if (minutes <= 0) return 'Event now';
  const value = minutes >= 1440 ? Math.floor(minutes/1440) : minutes >= 60 ? Math.floor(minutes/60) : minutes;
  const unit = minutes >= 1440 ? 'day' : minutes >= 60 ? 'hour' : 'minute';
  return `Event in ${value} ${unit}${value===1?'':'s'}`;
}

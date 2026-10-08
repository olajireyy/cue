import { Link, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useEffect } from 'react';
import { Bell, CircleHelp, Clock3, Laptop2, ShieldCheck, Volume2 } from 'lucide-react';
import { PageHeader } from '../components/PageHeader';

const Section = ({ id, title, children }: { id?: string; title: string; children: ReactNode }) => (
  <section id={id} className="scroll-mt-6 rounded-2xl bg-white p-5 shadow-sm sm:p-6">
    <h2 className="text-base font-bold text-slate-900">{title}</h2>
    <div className="mt-3 space-y-3 text-sm leading-6 text-slate-600">{children}</div>
  </section>
);

export function HelpPage() {
  const { hash } = useLocation();
  useEffect(() => {
    if (!hash) return;
    const frame = requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView());
    return () => cancelAnimationFrame(frame);
  }, [hash]);
  return <div className="cue-page mx-auto w-full max-w-4xl space-y-5">
    <PageHeader eyebrow="Support" title="Help" description="How Cue settings and alerts work." icon={CircleHelp} tone="sky">
      <Link to="/settings" className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-teal-800">Back to Settings</Link>
    </PageHeader>
    <nav aria-label="Help topics" className="flex flex-wrap gap-2 text-xs font-semibold">
      {[['#reminders', 'Reminders'], ['#sounds', 'Sounds'], ['#devices', 'Devices'], ['#permissions', 'Permissions'], ['#account', 'Account']].map(([href, label]) =>
        <a key={href} href={href} className="rounded-full bg-teal-50 px-3 py-2 text-teal-800">{label}</a>)}
    </nav>
    <Section id="reminders" title="Reminders and alarms">
      <p><Clock3 className="mr-2 inline h-4 w-4 text-teal-700" />The reminder pattern sends earlier heads-ups. Advance alert is one additional alert up to 30 minutes before the event. The event-time alarm is separate and can be turned off for an event.</p>
      <p>Auto-confirm schedules clear future events without inbox review. Possible duplicates, time clashes and events whose time has passed still need review, even while Auto-confirm is on. If it is off, you approve or dismiss all detections first. An event can override your default sounds, snooze, ringing length and reminder choices.</p>
      <p>Repeat review and approval notices stops after you act. Automatic repeats more often as a known event time approaches. Missed alarm retries applies to an unanswered event-time alarm.</p>
    </Section>
    <Section id="sounds" title="Sounds and timing">
      <p><Volume2 className="mr-2 inline h-4 w-4 text-teal-700" />Notification sound is for detected messages and reminder notices in Cue and supported native apps. Alarm sound is for the ringing alarm. Choosing a sound previews it.</p>
      <p>Play sounds controls Cue playback. Notification sound length, alarm ringing length, Keep ringing, vibration and default snooze are separate settings. Uploads use the first 10 seconds of a file; Cue keeps up to five custom sounds.</p>
      <p>Browsers and iPhone background notifications use sounds and presentation controlled by the browser or operating system. Cue’s selected clips cannot override those system sounds.</p>
    </Section>
    <Section id="devices" title="What each device can do">
      <p><Laptop2 className="mr-2 inline h-4 w-4 text-teal-700" /><strong>Windows app:</strong> Keep Cue running in the tray. It checks new items about every five minutes. A due reminder shows a small Cue notice with time left, Details, Cancel alarm and Got it; only the actual alarm has Snooze. The notice does not open Cue's main window. Saved alarms can ring offline, and alarm edits inside the app request a local refresh. For faster new-item alerts, enable push in an ordinary browser; Web Push is unavailable inside the app.</p>
      <p><strong>Android app:</strong> Saved alarms can use native scheduling and a device alarm screen, subject to notification, precise-timing and full-screen permissions. New remote detections still need network delivery.</p>
      <p><strong>Browser:</strong> Web Push can notify you while Cue’s page is closed, subject to browser and system settings. It does not provide Cue’s native offline alarm screen. You may use browser push alongside the Windows app for faster new-item notices.</p>
      <p><strong>iPhone Home Screen app:</strong> Supported push follows iPhone notification rules. The current PWA cannot schedule Cue’s native offline alarm screen or select a separate background push sound.</p>
    </Section>
    <Section id="permissions" title="Notification setup">
      <p><Bell className="mr-2 inline h-4 w-4 text-teal-700" />In a browser, choose Enable push in Settings. If no prompt appears, allow notifications for Cue in that browser’s site settings and try again. Some browsers also have a separate push messaging switch. On iPhone, first add Cue to the Home Screen and open it from its icon.</p>
      <p>In the Android app, enable device alarms, then precise timing and full-screen access if offered. The Windows app uses tray notices and local alarms, so it has no browser push button. A sent notification is not proof that the device displayed it; use a real test alert on each device.</p>
    </Section>
    <Section id="account" title="Account and data">
      <p><ShieldCheck className="mr-2 inline h-4 w-4 text-teal-700" />Settings defaults apply to new alarms unless one event has its own overrides. Sign Out removes this device’s signed-in session. Clear account data permanently removes scanned message logs, detected meetings and alarms from your account; use it only when you intend to reset them.</p>
    </Section>
  </div>;
}

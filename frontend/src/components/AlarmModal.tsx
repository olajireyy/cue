import { DurationSlider } from './DurationSlider';
import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Clock, MapPin, ExternalLink, Check, RotateCcw, ChevronDown, BellRing } from 'lucide-react';
import { DueAlarm } from '../types';
import { AlarmOptions } from '../hooks/useAlarms';
import { CueLogo } from './CueLogo';

interface AlarmModalProps {
  alarm: DueAlarm | null;
  options: AlarmOptions;
  onDismiss: () => void;
  onCancelAlarm: () => void;
  onSnooze: (minutes?: number) => void;
}

export const AlarmModal: React.FC<AlarmModalProps> = ({ alarm, options, onDismiss, onCancelAlarm, onSnooze }) => {
  const [showDetails, setShowDetails] = useState(false);
  const [showSnoozeChoices, setShowSnoozeChoices] = useState(false);
  const [customSnooze, setCustomSnooze] = useState(1);
  const dismissRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!alarm) return;
    const previousOverflow = document.body.style.overflow;
    const previousTitle = document.title;
    document.body.style.overflow = 'hidden';
    document.title = `Alarm · ${alarm.title} · Cue`;
    dismissRef.current?.focus({ preventScroll: true });
    return () => { document.body.style.overflow = previousOverflow; document.title = previousTitle; };
  }, [alarm]);

  if (!alarm) return null;

  const isLink = alarm.location && (alarm.location.startsWith('http') || alarm.location.includes('zoom.us') || alarm.location.includes('teams.microsoft') || alarm.location.includes('meet.google'));
  const linkUrl = isLink ? alarm.location.startsWith('http') ? alarm.location : `https://${alarm.location}` : null;
  const immersive = options.immersive_alarm !== false;
  const headsUp = alarm.kind === 'heads_up';
  const defaultSnooze = options.snooze_minutes || 5;

  return (
    <div className={`fixed inset-0 z-[80] flex items-center justify-center ${immersive ? 'bg-[#071c19]' : 'bg-slate-950/70 p-4 backdrop-blur-md'}`}>
      <motion.section
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cue-alarm-title"
        aria-describedby="cue-alarm-time"
        initial={{ opacity: 0, scale: 0.97, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className={`relative flex min-w-0 w-full flex-col items-center overflow-y-auto text-center text-white ${immersive ? 'h-[100dvh] px-5 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-[max(1.5rem,env(safe-area-inset-top))]' : 'max-h-[calc(100dvh-2rem)] max-w-lg rounded-[2rem] bg-[#071c19] px-6 py-9 shadow-2xl sm:px-10'}`}
      >
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -left-24 -top-28 h-72 w-72 rounded-full bg-teal-300/[0.12] blur-3xl" />
          <div className="absolute -bottom-40 -right-20 h-80 w-80 rounded-full bg-amber-300/[0.10] blur-3xl" />
        </div>

        <div className="relative z-10 mx-auto my-auto w-full max-w-xl shrink-0">
          <div className="mb-7 flex items-center justify-center gap-2 text-sm font-extrabold tracking-tight text-white/90">
            <CueLogo showWord={false} markClassName="h-8 w-8" /> Cue
          </div>
          <motion.div
            aria-hidden="true"
            animate={alarm.is_preview ? undefined : { scale: [1, 1.08, 1] }}
            transition={{ duration: 1.15, repeat: Infinity, ease: 'easeInOut' }}
            className="mx-auto mb-5 flex h-24 w-24 items-center justify-center rounded-full border border-amber-200/30 bg-amber-300 text-amber-950 shadow-[0_0_0_12px_rgba(253,230,138,0.08),0_18px_60px_rgba(251,191,36,0.24)]"
          >
            <BellRing className="h-11 w-11" strokeWidth={2.4} />
          </motion.div>
          <p className="mb-3 text-[11px] font-black uppercase tracking-[0.24em] text-amber-200">{alarm.is_preview ? 'Alarm preview' : headsUp ? alarm.event_countdown || 'Upcoming event' : 'Alarm ringing'}</p>
          <h2 id="cue-alarm-title" className="mx-auto max-w-lg break-words text-3xl font-black leading-tight tracking-tight sm:text-5xl">{alarm.title}</h2>

          <div hidden={!showDetails} className="mx-auto mt-7 max-w-md rounded-2xl border border-white/10 bg-white/[0.07] px-4 py-4 text-left shadow-inner">
            <div id="cue-alarm-time" className="flex min-w-0 items-center gap-3 text-base font-bold text-white sm:text-lg"><Clock className="h-5 w-5 shrink-0 text-teal-300" /><span className="min-w-0 break-words">{alarm.starts_at_display}</span></div>
            {alarm.location && <div className="mt-3 flex min-w-0 items-start gap-3 border-t border-white/10 pt-3 text-sm text-slate-300"><MapPin className="mt-0.5 h-4 w-4 shrink-0 text-teal-300" /><span className="min-w-0 break-all text-left">{alarm.location}</span></div>}
          </div>

          <div className="mx-auto mt-7 grid max-w-md gap-3 sm:grid-cols-2">
            {!alarm.is_preview && !headsUp && <div className="flex min-w-0 gap-1 rounded-2xl bg-white/10 p-1">
              <button type="button" onClick={() => onSnooze(defaultSnooze)} aria-label="Snooze alarm" title="Snooze" className="flex min-h-12 flex-1 items-center justify-center gap-2 rounded-xl px-3 text-sm font-bold text-white transition hover:bg-white/10"><RotateCcw className="h-6 w-6" /></button>
              <button type="button" onClick={() => { if (!showSnoozeChoices) setCustomSnooze(defaultSnooze); setShowSnoozeChoices((open) => !open); }} aria-label="Choose snooze duration" aria-expanded={showSnoozeChoices} className="flex w-11 items-center justify-center rounded-xl text-slate-200 transition hover:bg-white/10"><ChevronDown className="h-4 w-4" /></button>
            </div>}
            <button ref={dismissRef} type="button" onClick={onDismiss} aria-label={alarm.is_preview ? "Close preview" : headsUp ? "Got it" : "Dismiss alarm"} title={headsUp ? "Got it" : "Dismiss"} className={`flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-teal-300 px-5 text-sm font-black text-slate-950 shadow-lg shadow-teal-950/30 transition hover:bg-teal-200 ${alarm.is_preview || headsUp ? 'sm:col-span-2' : ''}`}><Check className="h-5 w-5" />{headsUp && "Got it"}</button>
          </div>
          {showSnoozeChoices && !alarm.is_preview && !headsUp && <div className="mx-auto mt-3 max-w-md space-y-2" aria-label="Snooze choices"><DurationSlider label="Custom snooze" min={1} max={1440} value={customSnooze} onChange={setCustomSnooze}/><button type="button" onClick={()=>onSnooze(customSnooze)} className="rounded-lg bg-teal-300 px-4 py-3 text-sm font-bold text-slate-950">Snooze</button></div>}
          <button type="button" aria-expanded={showDetails} onClick={() => setShowDetails((value) => !value)} className="mt-5 rounded-xl px-4 py-3 text-sm font-bold text-teal-200">Details</button>
          {headsUp && !alarm.is_preview && <button type="button" onClick={onCancelAlarm} className="mt-3 block mx-auto rounded-xl px-4 py-3 text-sm text-slate-300 hover:bg-white/10">Cancel alarm</button>}
          {linkUrl && <a href={linkUrl} target="_blank" rel="noreferrer" className="mt-6 inline-flex items-center justify-center gap-2 text-sm font-semibold text-teal-200 underline-offset-4 hover:underline"><ExternalLink className="h-4 w-4" />Join call</a>}
          {!alarm.is_preview && <p className="mt-7 text-xs leading-5 text-slate-400">{headsUp ? `Rings once for up to ${options.alarm_duration_seconds ?? 60} seconds. Your actual alarm stays set for the event time.` : `Rings for up to ${options.alarm_duration_seconds ?? 60} seconds. Missed-alarm retries: ${options.missed_alarm_retries ?? 2}.`}</p>}
        </div>
      </motion.section>
    </div>
  );
};

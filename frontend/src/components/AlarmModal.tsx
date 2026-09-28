import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Clock, MapPin, ExternalLink, Check, RotateCcw, ChevronDown } from 'lucide-react';
import { DueAlarm } from '../types';
import { AlarmOptions } from '../hooks/useAlarms';
import { CueLogo } from './CueLogo';

interface AlarmModalProps {
  alarm: DueAlarm | null;
  options: AlarmOptions;
  onDismiss: () => void;
  onSnooze: (minutes?: number) => void;
}

export const AlarmModal: React.FC<AlarmModalProps> = ({ alarm, options, onDismiss, onSnooze }) => {
  const [showSnoozeChoices, setShowSnoozeChoices] = useState(false);
  const dismissRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!alarm) return;
    const previousOverflow = document.body.style.overflow;
    const previousTitle = document.title;
    document.body.style.overflow = 'hidden';
    document.title = `Alarm · ${alarm.title} · Cue`;
    dismissRef.current?.focus();
    return () => { document.body.style.overflow = previousOverflow; document.title = previousTitle; };
  }, [alarm]);

  if (!alarm) return null;

  const isLink = alarm.location && (alarm.location.startsWith('http') || alarm.location.includes('zoom.us') || alarm.location.includes('teams.microsoft') || alarm.location.includes('meet.google'));
  const linkUrl = isLink ? alarm.location.startsWith('http') ? alarm.location : `https://${alarm.location}` : null;
  const immersive = options.immersive_alarm !== false;
  const defaultSnooze = options.snooze_minutes || 5;

  return (
    <div className={`fixed inset-0 z-[80] flex items-center justify-center ${immersive ? 'bg-[#101b2d]' : 'bg-slate-950/70 p-4 backdrop-blur-md'}`}>
      <motion.section
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cue-alarm-title"
        aria-describedby="cue-alarm-time"
        initial={{ opacity: 0, scale: 0.97, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className={`relative flex min-w-0 w-full flex-col items-center overflow-y-auto text-center text-white ${immersive ? 'h-[100dvh] px-5 py-10' : 'max-h-[calc(100dvh-2rem)] max-w-lg rounded-[2rem] bg-[#101b2d] px-6 py-10 shadow-2xl sm:px-10'}`}
      >
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -left-24 -top-28 h-72 w-72 rounded-full bg-teal-300/[0.08] blur-2xl" />
          <div className="absolute -bottom-40 -right-20 h-80 w-80 rounded-full bg-amber-300/[0.07] blur-2xl" />
        </div>

        <div className="relative z-10 mx-auto my-auto w-full max-w-xl shrink-0">
          <div className="mb-8 flex justify-center"><CueLogo showWord={false} markClassName="h-16 w-16 sm:h-20 sm:w-20" /></div>
          <p className="mb-3 text-[11px] font-bold uppercase tracking-[0.23em] text-teal-200">{alarm.is_preview ? 'Alarm preview' : 'Cue reminder'}</p>
          <h2 id="cue-alarm-title" className="mx-auto max-w-lg text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl">{alarm.title}</h2>
          <div id="cue-alarm-time" className="mt-5 flex items-center justify-center gap-2 text-base font-semibold text-slate-200 sm:text-lg"><Clock className="h-5 w-5 text-teal-300" /><span>{alarm.starts_at_display}</span></div>
          {alarm.location && <div className="mx-auto mt-2 flex max-w-md items-start justify-center gap-2 text-sm text-slate-400"><MapPin className="h-4 w-4 shrink-0" /><span className="min-w-0">{alarm.location}</span></div>}

          <div className="mx-auto mt-10 grid max-w-md gap-3 sm:grid-cols-2">
            {!alarm.is_preview && <div className="flex min-w-0 gap-1 rounded-2xl bg-white/10 p-1">
              <button type="button" onClick={() => onSnooze(defaultSnooze)} className="flex min-h-12 flex-1 items-center justify-center gap-2 rounded-xl px-3 text-sm font-bold text-white transition hover:bg-white/10"><RotateCcw className="h-4 w-4" />Snooze {defaultSnooze}m</button>
              <button type="button" onClick={() => setShowSnoozeChoices((open) => !open)} aria-label="Choose snooze duration" aria-expanded={showSnoozeChoices} className="flex w-11 items-center justify-center rounded-xl text-slate-200 transition hover:bg-white/10"><ChevronDown className="h-4 w-4" /></button>
            </div>}
            <button ref={dismissRef} type="button" onClick={onDismiss} className={`flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-teal-300 px-5 text-sm font-extrabold text-slate-950 transition hover:bg-teal-200 ${alarm.is_preview ? 'sm:col-span-2' : ''}`}><Check className="h-5 w-5" />{alarm.is_preview ? 'Close preview' : 'Dismiss alarm'}</button>
          </div>
          {showSnoozeChoices && !alarm.is_preview && <div className="mx-auto mt-3 flex max-w-md flex-wrap justify-center gap-2" aria-label="Snooze choices">{([5, 10, 15, 30] as const).filter((minutes) => minutes !== defaultSnooze).map((minutes) => <button key={minutes} type="button" onClick={() => onSnooze(minutes)} className="rounded-full bg-white/10 px-4 py-2 text-xs font-bold text-slate-100 hover:bg-white/20">{minutes} minutes</button>)}</div>}
          {linkUrl && <a href={linkUrl} target="_blank" rel="noreferrer" className="mt-6 inline-flex items-center justify-center gap-2 text-sm font-semibold text-teal-200 underline-offset-4 hover:underline"><ExternalLink className="h-4 w-4" />Join call</a>}
          {!alarm.is_preview && <p className="mt-8 text-xs text-slate-400">This reminder stays here until you snooze or dismiss it.</p>}
        </div>
      </motion.section>
    </div>
  );
};

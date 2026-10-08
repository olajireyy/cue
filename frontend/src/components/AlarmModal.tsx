import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { BellRing, Check, ChevronDown, Clock3, ExternalLink, MapPin, X } from 'lucide-react';
import { DueAlarm } from '../types';
import { AlarmOptions } from '../hooks/useAlarms';
import { CueLogo } from './CueLogo';
import { DurationSlider } from './DurationSlider';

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
  const [now, setNow] = useState(() => new Date());
  const primaryRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 15_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!alarm) return;
    const previousOverflow = document.body.style.overflow;
    const previousTitle = document.title;
    document.body.style.overflow = 'hidden';
    document.title = `Alarm · ${alarm.title} · Cue`;
    setShowDetails(false);
    setShowSnoozeChoices(false);
    primaryRef.current?.focus({ preventScroll: true });
    return () => { document.body.style.overflow = previousOverflow; document.title = previousTitle; };
  }, [alarm?.alarm_id, alarm?.remind_at]);

  if (!alarm) return null;
  const headsUp = alarm.kind === 'heads_up';
  const immersive = options.immersive_alarm !== false;
  const defaultSnooze = options.snooze_minutes || 5;
  const isLink = Boolean(alarm.location && (alarm.location.startsWith('http') || alarm.location.includes('zoom.us') || alarm.location.includes('teams.microsoft') || alarm.location.includes('meet.google')));
  const linkUrl = isLink ? alarm.location.startsWith('http') ? alarm.location : `https://${alarm.location}` : null;
  const status = alarm.is_preview ? 'ALARM PREVIEW' : headsUp ? (alarm.event_countdown || 'EVENT SOON').toUpperCase() : 'ALARM NOW';

  return (
    <div className={`fixed inset-0 z-[80] flex items-center justify-center overflow-y-auto ${immersive ? 'bg-[#eaf2ef]' : 'bg-[#102b29]/80 p-3 backdrop-blur-sm sm:p-6'}`}>
      <motion.section
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cue-alarm-title"
        aria-describedby="cue-alarm-time"
        initial={{ opacity: 0, y: 12, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.22 }}
        className={`relative flex min-w-0 w-full flex-col overflow-y-auto bg-[#f9fbfa] text-[#173c3a] ${immersive ? 'min-h-[100dvh] px-5 pb-[max(2rem,env(safe-area-inset-bottom))] pt-[max(2rem,env(safe-area-inset-top))] sm:mx-5 sm:min-h-0 sm:max-w-2xl sm:rounded-[2rem] sm:px-12 sm:py-12 sm:shadow-[0_24px_80px_rgba(12,53,48,.14)]' : 'max-h-[calc(100dvh-1.5rem)] max-w-2xl rounded-[1.75rem] px-6 py-8 shadow-2xl sm:px-12 sm:py-12'}`}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-[#0b9587] via-[#55bda7] to-[#eac783]" />
        <div className="mx-auto flex w-full max-w-xl items-center justify-between gap-3">
          <CueLogo markClassName="h-9 w-9" wordClassName="text-[#173c3a]" />
          <time className="text-lg font-bold tabular-nums tracking-tight text-[#49635f]" dateTime={now.toISOString()}>{now.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })}</time>
        </div>

        <div className="mx-auto flex w-full max-w-xl flex-1 flex-col py-8 sm:my-auto sm:block sm:flex-none sm:py-14">
          <div>
          <div className="mb-7 flex h-16 w-16 items-center justify-center rounded-2xl bg-[#dff3eb] text-[#087f73] shadow-[0_12px_28px_rgba(11,149,135,.12)]" aria-hidden="true">
            <BellRing className="h-8 w-8" strokeWidth={1.8} />
          </div>
          <p className="mb-3 text-xs font-bold tracking-[.16em] text-[#087f73]">{status}</p>
          <h2 id="cue-alarm-title" className="max-w-xl break-words text-[clamp(2.1rem,7vw,3.7rem)] font-extrabold leading-[1.08] tracking-[-.055em]">{alarm.title}</h2>
          {alarm.source_caption && <p className="mt-3 text-sm font-medium text-[#60736f]">{alarm.source_caption}</p>}
          <div id="cue-alarm-time" className="mt-6 flex items-center gap-3 text-base font-semibold text-[#49635f]">
            <Clock3 className="h-5 w-5 shrink-0 text-[#0b9587]" aria-hidden="true" />
            <span>{alarm.starts_at_display}</span>
          </div>
          </div>

          <div className="mt-auto flex flex-wrap items-center gap-x-5 gap-y-2 pt-8 text-sm font-semibold sm:mt-8 sm:pt-0">
            <button type="button" aria-expanded={showDetails} onClick={() => setShowDetails((open) => !open)} className="rounded-lg py-2 text-[#087f73] hover:underline">{showDetails ? 'Hide details' : 'Details'} <ChevronDown className={`ml-1 inline h-4 w-4 transition-transform ${showDetails ? 'rotate-180' : ''}`} /></button>
            {headsUp && !alarm.is_preview && <button type="button" onClick={onCancelAlarm} className="rounded-lg py-2 text-[#60736f] hover:underline">Cancel alarm</button>}
          </div>
          {showDetails && <div className="mt-2 rounded-2xl border border-[#dceae5] bg-white p-5 text-sm text-[#49635f]">
            {alarm.source_excerpt && <p className="whitespace-pre-wrap break-words text-[#173c3a]">{alarm.source_excerpt}</p>}
            {alarm.location && <p className="mt-3 flex min-w-0 items-start gap-2"><MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#0b9587]" /><span className="min-w-0 break-all">{alarm.location}</span></p>}
            {linkUrl && <a href={linkUrl} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1 font-bold text-[#087f73] hover:underline"><ExternalLink className="h-4 w-4" />Join call</a>}
            {!alarm.source_excerpt && !alarm.location && <p>No other details were saved for this event.</p>}
          </div>}

          <div className="mt-4 flex items-center justify-center gap-12 sm:justify-start sm:gap-3">
            {!alarm.is_preview && !headsUp && (
              <div className="flex h-20 w-20 overflow-hidden rounded-full border border-[#cfe4dd] bg-white shadow-sm sm:h-16 sm:w-auto sm:flex-1 sm:rounded-2xl">
                <button type="button" onClick={() => onSnooze(defaultSnooze)} aria-label={`Snooze alarm for ${defaultSnooze} minutes`} title={`Snooze ${defaultSnooze} minutes`} className="flex min-w-0 flex-1 items-center justify-center text-xl font-extrabold italic tracking-[-.07em] text-[#087f73] transition hover:bg-[#e8f5ef]">Zzz</button>
                <button type="button" onClick={() => { if (!showSnoozeChoices) setCustomSnooze(defaultSnooze); setShowSnoozeChoices((open) => !open); }} aria-label="Choose snooze duration" aria-expanded={showSnoozeChoices} className="hidden w-14 items-center justify-center border-l border-[#e1eee8] text-[#087f73] transition hover:bg-[#e8f5ef] sm:flex"><ChevronDown className="h-5 w-5" /></button>
              </div>
            )}
            <button ref={primaryRef} type="button" onClick={onDismiss} aria-label={alarm.is_preview ? 'Close preview' : headsUp ? 'Got it' : 'Dismiss alarm'} title={headsUp ? 'Got it' : 'Dismiss'} className={`flex h-20 items-center justify-center gap-2 bg-[#0b9587] px-6 text-base font-bold text-white shadow-[0_12px_28px_rgba(11,149,135,.2)] transition hover:bg-[#087f73] sm:h-16 sm:rounded-2xl ${headsUp || alarm.is_preview ? 'rounded-2xl' : 'w-20 rounded-full sm:w-auto sm:flex-1'}`}>
              {headsUp ? <Check className="h-7 w-7" aria-hidden="true" /> : <X className="h-8 w-8" aria-hidden="true" />}{headsUp && <span>Got it</span>}
            </button>
          </div>
          {!alarm.is_preview && !headsUp && <button type="button" onClick={() => { if (!showSnoozeChoices) setCustomSnooze(defaultSnooze); setShowSnoozeChoices((open) => !open); }} aria-expanded={showSnoozeChoices} className="mt-3 block w-full text-center text-sm font-semibold text-[#087f73] sm:hidden">{showSnoozeChoices ? 'Hide snooze options' : `Snooze ${defaultSnooze} min · Change`}</button>}
          {showSnoozeChoices && !alarm.is_preview && !headsUp && <div className="mt-4 rounded-2xl border border-[#dceae5] bg-white p-4" aria-label="Snooze choices"><DurationSlider label="Snooze" min={1} max={1440} value={customSnooze} onChange={setCustomSnooze}/><button type="button" onClick={() => onSnooze(customSnooze)} className="mt-3 w-full rounded-xl bg-[#0b9587] px-4 py-3 font-bold text-white">Snooze {customSnooze} min</button></div>}

        </div>
      </motion.section>
    </div>
  );
};

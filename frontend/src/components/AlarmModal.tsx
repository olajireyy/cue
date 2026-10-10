import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { BellRing, Check, ChevronDown, Clock3, ExternalLink, MapPin, Minus, Plus, X } from 'lucide-react';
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
  const [customSnooze, setCustomSnooze] = useState(() => options.snooze_minutes || 5);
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
    setCustomSnooze(options.snooze_minutes || 5);
    primaryRef.current?.focus({ preventScroll: true });
    return () => { document.body.style.overflow = previousOverflow; document.title = previousTitle; };
  }, [alarm?.alarm_id, alarm?.remind_at, options.snooze_minutes]);

  if (!alarm) return null;
  const headsUp = alarm.kind === 'heads_up';
  const immersive = options.immersive_alarm !== false;
  const defaultSnooze = options.snooze_minutes || 5;
  const isLink = Boolean(alarm.location && (alarm.location.startsWith('http') || alarm.location.includes('zoom.us') || alarm.location.includes('teams.microsoft') || alarm.location.includes('meet.google')));
  const linkUrl = isLink ? alarm.location.startsWith('http') ? alarm.location : `https://${alarm.location}` : null;
  const status = headsUp ? (alarm.event_countdown || 'EVENT SOON').toUpperCase() : 'ALARM NOW';

  return (
    <div className={`fixed inset-0 z-[80] flex items-center justify-center overflow-y-auto ${immersive ? 'bg-[linear-gradient(145deg,#dff3ec_0%,#f5faf6_52%,#f7ebdb_100%)] p-3 pt-[max(.75rem,env(safe-area-inset-top))] pb-[max(.75rem,env(safe-area-inset-bottom))] sm:bg-[#eaf2ef] sm:p-0' : 'bg-[#102b29]/80 p-3 backdrop-blur-sm sm:p-6'}`}>
      <motion.section
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cue-alarm-title"
        aria-describedby="cue-alarm-time"
        initial={{ opacity: 0, y: 12, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.22 }}
        className={`relative flex min-w-0 w-full flex-col overflow-y-auto text-[#173c3a] ${immersive ? 'min-h-[calc(100dvh-1.5rem)] rounded-[2rem] border border-white/80 bg-[linear-gradient(165deg,#ffffff_0%,#f2faf5_62%,#fffaf1_100%)] px-6 pb-8 pt-7 shadow-[0_22px_65px_rgba(12,53,48,.16)] sm:mx-5 sm:min-h-0 sm:max-w-2xl sm:rounded-[2rem] sm:bg-[#f9fbfa] sm:px-12 sm:py-12' : 'max-h-[calc(100dvh-1.5rem)] max-w-2xl rounded-[1.75rem] bg-[#f9fbfa] px-6 py-8 shadow-2xl sm:px-12 sm:py-12'}`}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-[#0b9587] via-[#55bda7] to-[#eac783]" />
        <div className="mx-auto flex w-full max-w-xl items-center justify-between gap-3">
          <CueLogo markClassName="h-9 w-9" wordClassName="text-[#173c3a]" />
          <time className="text-lg font-bold tabular-nums tracking-tight text-[#49635f]" dateTime={now.toISOString()}>{now.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })}</time>
        </div>

        <div className="mx-auto flex w-full max-w-xl flex-1 flex-col py-10 sm:my-auto sm:block sm:flex-none sm:py-14">
          <div>
          <div className="mb-8 flex h-16 w-16 items-center justify-center rounded-[1.4rem] bg-[linear-gradient(145deg,#d8f3e9,#fff5d9)] text-[#087f73] shadow-[0_12px_28px_rgba(11,149,135,.12)]" aria-hidden="true">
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
            {headsUp && <button type="button" onClick={onCancelAlarm} className="rounded-lg py-2 text-[#60736f] hover:underline">Cancel alarm</button>}
          </div>
          {showDetails && <div className="mt-2 rounded-2xl border border-[#dceae5] bg-white p-5 text-sm text-[#49635f]">
            {alarm.source_excerpt && <p className="whitespace-pre-wrap break-words text-[#173c3a]">{alarm.source_excerpt}</p>}
            {alarm.location && <p className="mt-3 flex min-w-0 items-start gap-2"><MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#0b9587]" /><span className="min-w-0 break-all">{alarm.location}</span></p>}
            {linkUrl && <a href={linkUrl} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1 font-bold text-[#087f73] hover:underline"><ExternalLink className="h-4 w-4" />Join call</a>}
            {!alarm.source_excerpt && !alarm.location && <p>No other details were saved for this event.</p>}
          </div>}

          <div className="mt-4 flex items-center justify-center gap-3 sm:justify-start">
            {!headsUp && (
              <div className="flex h-20 items-center overflow-hidden rounded-2xl border border-[#cfe4dd] bg-white shadow-sm sm:h-16 sm:flex-1">
                <button
                  type="button"
                  onClick={() => setCustomSnooze((prev) => Math.max(1, prev <= 5 ? prev - 1 : prev - 5))}
                  aria-label="Decrease snooze duration"
                  title="Decrease snooze time"
                  className="flex h-full w-14 items-center justify-center border-r border-[#e1eee8] text-[#087f73] transition hover:bg-[#e8f5ef]"
                >
                  <Minus className="h-5 w-5" />
                </button>
                <button
                  type="button"
                  onClick={() => onSnooze(customSnooze)}
                  aria-label={`Snooze alarm for ${customSnooze} minutes`}
                  title={`Snooze ${customSnooze} minutes`}
                  className="flex min-w-0 flex-1 flex-col items-center justify-center px-3 py-1 text-center transition hover:bg-[#e8f5ef]"
                >
                  <span className="text-xl font-extrabold italic tracking-[-.05em] text-[#087f73]">Zzz</span>
                  <span className="text-xs font-bold text-[#49635f]">{customSnooze} min</span>
                </button>
                <button
                  type="button"
                  onClick={() => setCustomSnooze((prev) => Math.min(1440, prev < 5 ? prev + 1 : prev + 5))}
                  aria-label="Increase snooze duration"
                  title="Increase snooze time"
                  className="flex h-full w-14 items-center justify-center border-l border-[#e1eee8] text-[#087f73] transition hover:bg-[#e8f5ef]"
                >
                  <Plus className="h-5 w-5" />
                </button>
              </div>
            )}
            <button
              ref={primaryRef}
              type="button"
              onClick={onDismiss}
              aria-label={headsUp ? 'Got it' : 'Dismiss alarm'}
              title={headsUp ? 'Got it' : 'Dismiss'}
              className={`flex h-20 items-center justify-center gap-2 bg-[#0b9587] px-6 text-base font-bold text-white shadow-[0_12px_28px_rgba(11,149,135,.2)] transition hover:bg-[#087f73] sm:h-16 sm:rounded-2xl ${headsUp ? 'w-full rounded-2xl sm:flex-1' : 'w-24 rounded-2xl sm:w-auto sm:flex-1'}`}
            >
              {headsUp ? <Check className="h-7 w-7" aria-hidden="true" /> : <X className="h-8 w-8" aria-hidden="true" />}
              {headsUp && <span>Got it</span>}
            </button>
          </div>
          {!headsUp && (
            <div className="mt-3 flex flex-wrap items-center justify-center gap-1.5 sm:justify-start">
              <span className="text-xs font-semibold text-[#60736f]">Snooze:</span>
              {[1, 5, 10, 15, 30].map((mins) => (
                <button
                  key={mins}
                  type="button"
                  onClick={() => setCustomSnooze(mins)}
                  className={`rounded-full px-2.5 py-1 text-xs font-bold transition ${
                    customSnooze === mins
                      ? 'bg-[#0b9587] text-white shadow-sm'
                      : 'bg-[#e8f5ef] text-[#087f73] hover:bg-[#d8efe5]'
                  }`}
                >
                  {mins}m
                </button>
              ))}
              <button
                type="button"
                onClick={() => setShowSnoozeChoices((open) => !open)}
                aria-expanded={showSnoozeChoices}
                className="ml-auto text-xs font-semibold text-[#087f73] hover:underline"
              >
                {showSnoozeChoices ? 'Hide slider' : 'Custom slider'}
              </button>
            </div>
          )}
          {showSnoozeChoices && !headsUp && (
            <div className="mt-4 rounded-2xl border border-[#dceae5] bg-white p-4" aria-label="Snooze choices">
              <DurationSlider label="Snooze" min={1} max={1440} value={customSnooze} onChange={setCustomSnooze} />
              <button
                type="button"
                onClick={() => onSnooze(customSnooze)}
                className="mt-3 w-full rounded-xl bg-[#0b9587] px-4 py-3 font-bold text-white"
              >
                Snooze {customSnooze} min
              </button>
            </div>
          )}

        </div>
      </motion.section>
    </div>
  );
};

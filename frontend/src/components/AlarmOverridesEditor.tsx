import { DurationSlider } from './DurationSlider';
import { useSoundCatalog } from './SoundLibrary';
import React from 'react';
import type { AlarmOverrides, SoundName, UserPreferences } from '../types';
import { SOUNDS, previewSound } from '../services/sounds';
export function AlarmOverridesEditor({value, onChange, defaults}: {value: AlarmOverrides; onChange: (value: AlarmOverrides) => void; defaults?: UserPreferences | null}) {
  const soundCatalog=useSoundCatalog();
  const update = (key: keyof AlarmOverrides, next: unknown) => { const copy={...value}; if(next === '') delete copy[key]; else (copy as Record<string,unknown>)[key]=next; onChange(copy); };
  const control='mt-1 w-full rounded-xl border border-slate-200 bg-white p-2 text-sm';
  return <section className="space-y-3 rounded-2xl bg-slate-100 p-4"><h3 className="font-bold">This alarm</h3><p className="text-xs text-slate-500">Use Settings defaults, or override individual options here.</p>
    {(['alarm_sound','notification_sound'] as const).map(key => <label key={key} className="block text-sm">{key === 'alarm_sound' ? 'Alarm sound' : 'Notification sound'}<select aria-label={key === 'alarm_sound' ? 'Alarm sound' : 'Notification sound'} className={control} value={value[key] || ''} onChange={e => {update(key,e.target.value); if(e.target.value) previewSound(e.target.value as SoundName);}}><option value="">Use Settings default</option>{soundCatalog.map(sound => <option key={sound.id} value={sound.id}>{sound.label}</option>)}</select></label>)}
    {([['sound_enabled','Sound enabled'],['repeat_chime','Keep ringing'],['immersive_alarm','Full-screen alarm'],['vibration_enabled','Vibration']] as const).map(([key,label]) => <label className="block text-sm" key={key}>{label}<select aria-label={label} className={control} value={value[key] === undefined ? '' : String(value[key])} onChange={e => update(key,e.target.value === '' ? '' : e.target.value === 'true')}><option value="">Use Settings default</option><option value="true">On</option><option value="false">Off</option></select></label>)}
    {([['snooze_minutes','Snooze duration',1,1440,5,'minutes'],['notification_duration_seconds','Notification sound length',0,10,3,'seconds'],['alarm_duration_seconds','Alarm ringing length',5,120,60,'seconds']] as const).map(([key,label,min,max,fallback,unit])=><div key={key} className="space-y-2"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={value[key]===undefined} onChange={e=>update(key,e.target.checked?'':defaults?.[key] ?? fallback)}/>{label}: use Settings default</label>{value[key]!==undefined && <DurationSlider label={label} min={min} max={max} unit={unit} zeroLabel="Silent" value={value[key]!} onChange={next=>update(key,next)}/>}</div>)}
    <label className="block text-sm">Missed alarm retries<select className={control} value={value.missed_alarm_retries ?? ''} onChange={e=>update('missed_alarm_retries',e.target.value===''?'':Number(e.target.value))}><option value="">Use Settings default</option><option value="0">Off</option><option value="1">Once</option><option value="2">Twice</option></select></label>
    <button type="button" onClick={() => onChange({})} className="text-sm font-semibold text-teal-700">Reset all to Settings defaults</button>
  </section>;
}

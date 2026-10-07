import React from 'react';
import type { AlarmOverrides, SoundName } from '../types';
import { SOUNDS, previewSound } from '../services/sounds';
export function AlarmOverridesEditor({value, onChange}: {value: AlarmOverrides; onChange: (value: AlarmOverrides) => void}) {
  const update = (key: keyof AlarmOverrides, next: unknown) => { const copy={...value}; if(next === '') delete copy[key]; else (copy as Record<string,unknown>)[key]=next; onChange(copy); };
  const control='mt-1 w-full rounded-xl border border-slate-200 bg-white p-2 text-sm';
  return <section className="space-y-3 rounded-2xl bg-slate-100 p-4"><h3 className="font-bold">This alarm</h3><p className="text-xs text-slate-500">Use Settings defaults, or override individual options here.</p>
    {(['alarm_sound','notification_sound'] as const).map(key => <label key={key} className="block text-sm">{key === 'alarm_sound' ? 'Alarm sound' : 'Notification sound'}<select aria-label={key === 'alarm_sound' ? 'Alarm sound' : 'Notification sound'} className={control} value={value[key] || ''} onChange={e => {update(key,e.target.value); if(e.target.value) previewSound(e.target.value as SoundName);}}><option value="">Use Settings default</option>{SOUNDS.map(sound => <option key={sound.id} value={sound.id}>{sound.label}</option>)}</select></label>)}
    <label className="block text-sm">Snooze minutes<input className={control} type="number" min="1" max="1440" step="1" placeholder="Use Settings default" value={value.snooze_minutes ?? ''} onChange={e => update('snooze_minutes',e.target.value === '' ? '' : Number(e.target.value))}/></label>
    {([['sound_enabled','Sound enabled'],['repeat_chime','Keep ringing'],['immersive_alarm','Full-screen alarm']] as const).map(([key,label]) => <label className="block text-sm" key={key}>{label}<select aria-label={label} className={control} value={value[key] === undefined ? '' : String(value[key])} onChange={e => update(key,e.target.value === '' ? '' : e.target.value === 'true')}><option value="">Use Settings default</option><option value="true">On</option><option value="false">Off</option></select></label>)}
    <button type="button" onClick={() => onChange({})} className="text-sm font-semibold text-teal-700">Reset all to Settings defaults</button>
  </section>;
}

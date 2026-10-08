import React,{useEffect,useState} from 'react';
import {api} from '../services/api';
import {friendlyError} from '../services/friendlyError';
import {SOUNDS,prepareSound,previewSound} from '../services/sounds';
import type {SoundName} from '../types';
export function useSoundCatalog(){
 const [sounds,setSounds]=useState(SOUNDS);
 useEffect(()=>{let active=true;const refresh=()=>void api.getCustomSounds().then(data=>{if(active)setSounds([...SOUNDS,...data.sounds]);}).catch(()=>{});refresh();window.addEventListener('cue:sounds-changed',refresh);return()=>{active=false;window.removeEventListener('cue:sounds-changed',refresh);};},[]);
 return sounds;
}
export function SoundLibrary(){
 const sounds=useSoundCatalog(),[busy,setBusy]=useState(false),[message,setMessage]=useState('');
 useEffect(()=>{const failed=(event:Event)=>setMessage((event as CustomEvent<string>).detail);window.addEventListener('cue:sound-error',failed);return()=>window.removeEventListener('cue:sound-error',failed);},[]);
 const upload=async(file?:File)=>{if(!file)return;setBusy(true);setMessage('Preparing your sound…');try{const clip=await prepareSound(file);const saved=await api.uploadSound(file.name.replace(/\.[^.]+$/,''),clip);window.dispatchEvent(new Event('cue:sounds-changed'));setMessage('Uploaded. Select it under Alarm sound or Notification sound, then save Settings.');previewSound(saved.id);}catch(error){setMessage(friendlyError(error,'Could not upload this sound. Please try another audio file.'));}finally{setBusy(false);}};
 const remove=async(id:SoundName)=>{try{await api.deleteSound(id);window.dispatchEvent(new Event('cue:sounds-changed'));setMessage('Sound removed.');}catch(error){setMessage(friendlyError(error,'Could not remove this sound. Please try again.'));}};
 return <section className="rounded-2xl border border-slate-200 p-4 space-y-3"><h3 className="text-sm font-bold">Your sounds</h3><p className="text-xs text-slate-500">Upload audio up to 15 MB. Cue saves its first 10 seconds as a small clip; alarms can loop it. Keep up to five sounds. Custom audio works in Cue and the Android app; browser system notifications and iOS use their supported system sounds and control their own sound length.</p><label className="block text-sm font-semibold">Upload sound<input aria-label="Upload sound" type="file" accept="audio/*" disabled={busy} className="mt-2 block w-full text-xs file:mr-3 file:rounded-lg file:border-0 file:bg-teal-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-teal-800" onChange={e=>{void upload(e.target.files?.[0]);e.target.value='';}}/></label>{sounds.filter(s=>s.id.startsWith('custom_')).map(sound=><div key={sound.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="flex-1 break-words">{sound.label}</span><button type="button" onClick={()=>previewSound(sound.id)} className="px-3 py-2 text-teal-700">Preview</button><button type="button" onClick={()=>void remove(sound.id)} className="px-3 py-2 text-slate-600">Remove</button></div>)}{message&&<p role="status" className="text-xs text-slate-600">{message}</p>}</section>;
}

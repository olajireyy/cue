import type { SoundName } from '../types';
export const SOUNDS: { id: SoundName; label: string }[] = [
  {id:'morning',label:'Morning chimes'}, {id:'crystal',label:'Crystal bells'},
  {id:'cue',label:'Cue classic'}, {id:'soft',label:'Soft bells'}, {id:'urgent',label:'Urgent signal'},
  {id:'radar',label:'Radar'}, {id:'siren',label:'Siren'}, {id:'pulse',label:'Rapid pulse'},
];
export function soundUrl(sound: SoundName) {
  return sound.startsWith('custom_') ? `${(import.meta.env.VITE_CUE_API_ORIGIN || '').replace(/\/$/,'')}/api/sounds/audio/${sound}/10/` : `/sounds/cue_${sound}.wav`;
}
export function soundAudio(sound: SoundName) { const audio=new Audio();audio.crossOrigin='use-credentials';audio.src=soundUrl(sound);return audio; }
let preview: HTMLAudioElement | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
export function stopSoundPreview() { clearTimeout(timer);if(preview) { preview.pause(); preview.currentTime=0; preview=null; } }
export function previewSound(sound: SoundName, seconds=3) {
  stopSoundPreview();if(seconds<=0)return;
  preview=soundAudio(sound);preview.volume=0.8;preview.loop=seconds>3;
  void preview.play().then(()=>{timer=setTimeout(stopSoundPreview,seconds*1000);}).catch(()=>window.dispatchEvent(new CustomEvent('cue:sound-error',{detail:'Sound could not play. Check your connection and retry.'})));
}
export async function prepareSound(file:File):Promise<string> {
  if(file.size>15*1024*1024)throw new Error('Choose an audio file smaller than 15 MB.');
  const context=new AudioContext();
  try {
    const decoded=await context.decodeAudioData(await file.arrayBuffer());
    if(decoded.duration<0.1)throw new Error('This clip is too short.');
    const frames=Math.min(160000,Math.floor(decoded.duration*16000));
    const offline=new OfflineAudioContext(1,frames,16000),source=offline.createBufferSource();
    source.buffer=decoded;source.connect(offline.destination);source.start();
    const rendered=await offline.startRendering(),samples=rendered.getChannelData(0);
    const bytes=new Uint8Array(44+frames*2),view=new DataView(bytes.buffer);
    const text=(at:number,value:string)=>[...value].forEach((c,i)=>view.setUint8(at+i,c.charCodeAt(0)));
    text(0,'RIFF');view.setUint32(4,36+frames*2,true);text(8,'WAVE');text(12,'fmt ');view.setUint32(16,16,true);
    view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,16000,true);view.setUint32(28,32000,true);view.setUint16(32,2,true);view.setUint16(34,16,true);text(36,'data');view.setUint32(40,frames*2,true);
    samples.forEach((sample,i)=>view.setInt16(44+i*2,Math.round(Math.max(-1,Math.min(1,sample))*32767),true));
    let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return btoa(binary);
  } catch(error) {throw new Error(error instanceof Error ? `Could not read this audio: ${error.message}` : 'Choose an MP3, WAV or another supported audio file.');}
  finally {await context.close();}
}

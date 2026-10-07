import type { SoundName } from '../types';
export const SOUNDS: { id: SoundName; label: string }[] = [
  {id:'morning',label:'Morning chimes'}, {id:'crystal',label:'Crystal bells'},
  {id:'cue',label:'Cue classic'}, {id:'soft',label:'Soft bells'}, {id:'urgent',label:'Urgent signal'},
  {id:'radar',label:'Radar'}, {id:'siren',label:'Siren'}, {id:'pulse',label:'Rapid pulse'},
];
let preview: HTMLAudioElement | null = null;
export function stopSoundPreview() { if(preview) { preview.pause(); preview.currentTime=0; preview=null; } }
export function previewSound(sound: SoundName) {
  stopSoundPreview(); preview=new Audio(`/sounds/cue_${sound}.wav`); preview.volume=0.8;
  void preview.play().catch(() => {});
}

import React, { useId } from 'react';

export function DurationSlider({label,value,onChange,min=0,max,unit='minutes',disabled=false,zeroLabel='Off'}: {
  label:string; value:number; onChange:(value:number)=>void; min?:number; max:number;
  unit?:'seconds'|'minutes'; disabled?:boolean; zeroLabel?:string;
}) {
  const id=useId();
  // Give short durations more travel without removing any exact minute values.
  const curved=max>120;
  const position=curved ? Math.round(Math.log1p(value-min)/Math.log1p(max-min)*1000) : value;
  const change=(next:number)=>onChange(Math.max(min,Math.min(max,Math.round(next))));
  const text=value===0 ? zeroLabel : unit==='minutes' && value>=1440 && value%1440===0 ? `${value/1440} ${value===1440?'day':'days'}` : unit==='minutes' && value>=60 && value%60===0 ? `${value/60} ${value===60?'hour':'hours'}` : `${value.toLocaleString()} ${value===1 ? unit.slice(0,-1) : unit}`;
  const button='h-11 w-11 shrink-0 rounded-xl border border-current/20 text-lg disabled:opacity-30';
  return <div className={`min-w-0 space-y-1 text-sm ${disabled?'opacity-50':''}`}>
    <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1"><label htmlFor={id}>{label}</label><output htmlFor={id} className="font-medium tabular-nums">{text}</output></div>
    <div className="flex min-h-11 items-center gap-3">
      <button type="button" className={button} disabled={disabled||value<=min} aria-label={`Decrease ${label}`} onClick={()=>change(value-1)}>−</button>
      <input id={id} type="range" className="h-7 min-w-0 w-full cursor-pointer touch-pan-y accent-teal-600 disabled:cursor-default" min={curved?0:min} max={curved?1000:max} step={1} value={position} disabled={disabled} aria-valuetext={text}
        onChange={e=>change(curved ? min+Math.expm1(Number(e.target.value)/1000*Math.log1p(max-min)) : Number(e.target.value))}
        onKeyDown={e=>{const delta=({'ArrowLeft':-1,'ArrowDown':-1,'ArrowRight':1,'ArrowUp':1,'PageDown':-10,'PageUp':10} as Record<string,number>)[e.key]; if(delta!==undefined){e.preventDefault();change(value+delta);}else if(e.key==='Home'||e.key==='End'){e.preventDefault();change(e.key==='Home'?min:max);}}}/>
      <button type="button" className={button} disabled={disabled||value>=max} aria-label={`Increase ${label}`} onClick={()=>change(value+1)}>+</button>
    </div>
  </div>;
}

export function IntervalSlider({label,value,onChange,choices}: {label:string;value:string;onChange:(value:string)=>void;choices:readonly (readonly [string,string])[]}) {
  const id=useId();
  const index=Math.max(0,choices.findIndex(([key])=>key===value));
  return <div className="min-w-0 text-sm font-normal"><label htmlFor={id} className="sr-only">{label}</label><output htmlFor={id} className="block mt-2 font-medium">{choices[index][1]}</output><input id={id} type="range" min={0} max={choices.length-1} step={1} value={index} aria-valuetext={choices[index][1]} onChange={e=>onChange(choices[Number(e.target.value)][0])} className="h-7 w-full touch-pan-y accent-teal-600"/></div>;
}

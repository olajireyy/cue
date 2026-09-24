import React from 'react';

interface CueLogoProps {
  className?: string;
  markClassName?: string;
  wordClassName?: string;
  showWord?: boolean;
}

export const CueLogo: React.FC<CueLogoProps> = ({ className = '', markClassName = 'h-9 w-9', wordClassName = 'text-slate-900', showWord = true }) => (
  <span className={`inline-flex items-center gap-2.5 ${className}`}>
    <img src="/cue-mark.svg" alt="" className={`shrink-0 ${markClassName}`} />
    {showWord && <span className={`text-xl font-extrabold tracking-[-0.07em] leading-none ${wordClassName}`}>cue</span>}
  </span>
);

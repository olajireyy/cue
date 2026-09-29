import React from 'react';
import { LucideIcon } from 'lucide-react';

type HeaderTone = 'navy' | 'sage' | 'amber' | 'plum' | 'sky' | 'rose';

interface PageHeaderProps {
  eyebrow: string;
  title: string;
  description: string;
  icon: LucideIcon;
  tone?: HeaderTone;
  children?: React.ReactNode;
}

const tones: Record<HeaderTone, string> = {
  navy: 'text-slate-600',
  sage: 'text-teal-700',
  amber: 'text-amber-800',
  plum: 'text-violet-700',
  sky: 'text-sky-800',
  rose: 'text-rose-700',
};

export const PageHeader: React.FC<PageHeaderProps> = ({ eyebrow, title, description, icon: Icon, tone = 'navy', children }) => {
  return (
    <section className="flex flex-col gap-3 border-b border-slate-200/80 px-1 pb-4 pt-1 sm:gap-5 sm:pb-6 sm:pt-2 lg:flex-row lg:items-end lg:justify-between">
      <div className="flex w-full flex-col gap-3 sm:gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl">
          <div className={`hidden items-center gap-2 text-[10px] font-bold uppercase tracking-[0.2em] sm:flex ${tones[tone]}`}><Icon className="h-4 w-4" />{eyebrow}</div>
          <h1 className="text-2xl font-semibold tracking-[-0.04em] text-slate-950 sm:mt-3 sm:text-4xl">{title}</h1>
          <p className="mt-2 hidden text-sm leading-6 text-slate-500 sm:block">{description}</p>
        </div>
        {children && <div className="flex w-full flex-wrap gap-2 text-slate-900 lg:w-auto lg:justify-end">{children}</div>}
      </div>
    </section>
  );
};

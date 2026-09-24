import React from 'react';

export const MetricCardSkeleton: React.FC = () => (
  <div className="bg-white rounded-[1.5rem] p-5 border border-slate-200/70 shadow-sm flex items-center gap-4 animate-pulse">
    <div className="w-12 h-12 rounded-2xl bg-teal-100 flex-shrink-0"></div>
    <div className="flex-1 space-y-2">
      <div className="h-6 bg-slate-200 rounded w-16"></div>
      <div className="h-3.5 bg-slate-100 rounded w-24"></div>
      <div className="h-2.5 bg-slate-100 rounded w-14"></div>
    </div>
  </div>
);

export const TimelineItemSkeleton: React.FC = () => (
  <div className="flex items-start gap-4 py-3.5 border-b border-slate-100 last:border-0 animate-pulse">
    <div className="w-20 space-y-1.5">
      <div className="h-3 bg-slate-200 rounded w-16"></div>
    </div>
    <div className="flex-1 space-y-2">
      <div className="h-4 bg-slate-200 rounded w-3/4"></div>
      <div className="h-3 bg-slate-100 rounded w-1/2"></div>
    </div>
  </div>
);

export const MeetingCardSkeleton: React.FC = () => (
  <div className="bg-white rounded-[1.5rem] p-5 border border-slate-200/70 shadow-sm space-y-4 animate-pulse">
    <div className="flex items-start justify-between gap-4">
      <div className="flex items-start gap-3 flex-1">
        <div className="w-11 h-11 rounded-2xl bg-amber-100 flex-shrink-0"></div>
        <div className="space-y-2 flex-1">
          <div className="flex items-center gap-2">
            <div className="h-5 bg-slate-200 rounded-md w-20"></div>
            <div className="h-5 bg-slate-100 rounded-md w-28"></div>
          </div>
          <div className="h-4 bg-slate-200 rounded w-2/3"></div>
          <div className="h-3 bg-slate-100 rounded w-full"></div>
        </div>
      </div>
      <div className="flex gap-2">
        <div className="h-9 w-24 bg-slate-200 rounded-xl"></div>
        <div className="h-9 w-20 bg-slate-100 rounded-xl"></div>
      </div>
    </div>
  </div>
);

export const TableRowSkeleton: React.FC = () => (
  <div className="rounded-[1.25rem] border border-slate-200/70 bg-white p-4 shadow-sm flex items-center justify-between gap-4 animate-pulse">
    <div className="flex items-center gap-3 flex-1">
      <div className="w-9 h-9 rounded-lg bg-slate-100"></div>
      <div className="space-y-1.5 flex-1">
        <div className="h-4 bg-slate-200 rounded w-48"></div>
        <div className="h-3 bg-slate-100 rounded w-32"></div>
      </div>
    </div>
    <div className="h-4 bg-slate-100 rounded w-20"></div>
  </div>
);

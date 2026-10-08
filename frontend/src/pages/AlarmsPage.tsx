import React from 'react';
import { Bell, Volume2, Clock, MapPin, CheckCircle, AlertCircle } from 'lucide-react';
import { useAlarms } from '../hooks/useAlarms';
import { MetricCardSkeleton } from '../components/Skeletons';
import { PageHeader } from '../components/PageHeader';

export const AlarmsPage: React.FC = () => {
  const { alarms, loading, toggleAlarm, previewChime } = useAlarms();

  return (
    <div className="cue-page space-y-5">
      <PageHeader eyebrow="Attention queue" title="Alarms" description="Active event alarms." icon={Bell} tone="amber">
        <button
          onClick={() => previewChime()}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-300 hover:bg-amber-200 text-amber-950 font-black text-xs transition-all flex-shrink-0"
        >
          <Volume2 className="w-4 h-4" />
          <span>Preview sound</span>
        </button>
      </PageHeader>

      {/* Alarms Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {loading ? (
          Array(3)
            .fill(0)
            .map((_, i) => <MetricCardSkeleton key={i} />)
        ) : alarms.length > 0 ? (
          alarms.map((alarm) => {
            const isActive = !alarm.triggered;

            return (
              <div
                key={alarm.id}
                className={`bg-white rounded-[1.5rem] p-5 border shadow-sm transition-all space-y-4 ${
                  isActive
                    ? 'border-teal-200/80 hover:border-teal-300 ring-1 ring-teal-100/50'
                    : 'border-slate-200/70 opacity-60'
                }`}
              >
                {/* Card Top: Icon & Switch */}
                <div className="flex items-center justify-between">
                  <div
                    className={`w-10 h-10 rounded-xl flex items-center justify-center font-bold text-xs ${
                      isActive
                        ? 'bg-teal-600 text-white shadow-md shadow-teal-500/20'
                        : 'bg-slate-100 text-slate-400'
                    }`}
                  >
                    <Bell className="w-5 h-5" />
                  </div>

                  {/* Toggle Switch */}
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isActive}
                      onChange={() => toggleAlarm(alarm.id)}
                      className="sr-only peer"
                    />
                    <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-teal-600"></div>
                  </label>
                </div>

                {/* Details */}
                <div className="space-y-1">
                  <h3 className="font-extrabold text-base text-slate-900 truncate">
                    {alarm.title}
                  </h3>
                  {alarm.source_caption && <p className="truncate text-xs text-slate-500">{alarm.source_caption}</p>}
                  <div className="flex items-center gap-1.5 text-xs text-teal-700 font-semibold">
                    <Clock className="w-3.5 h-3.5" />
                    <span>{alarm.starts_at_display}</span>
                  </div>
                  {alarm.location && (
                    <div className="flex items-center gap-1 text-xs text-slate-400 truncate">
                      <MapPin className="w-3 h-3 flex-shrink-0" />
                      <span className="truncate">{alarm.location}</span>
                    </div>
                  )}
                </div>

                {/* Footer Badges */}
                <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] font-semibold text-slate-500">
                  <span className="bg-slate-100 px-2 py-0.5 rounded-md text-slate-700">
                    Lead: {alarm.reminder_minutes}m before
                  </span>
                  <span className="text-slate-400 font-medium">
                    {isActive ? 'Active & Armed' : 'Dismissed'}
                  </span>
                </div>
              </div>
            );
          })
        ) : (
          <div className="col-span-full bg-[#fff7e8] rounded-[1.75rem] border border-amber-200/70 p-12 text-center space-y-3">
            <div className="w-14 h-14 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto shadow-inner border border-amber-100">
              <Bell className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">
              No active alarms
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              Confirm an inbox event to add one.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

import { friendlyError } from '../services/friendlyError';
import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Sparkles, Save } from 'lucide-react';
import { api } from '../services/api';
import { UserPreferences } from '../types';
import { useToast } from '../hooks/useToast';
import { PageHeader } from '../components/PageHeader';
import { useAuth } from '../hooks/useAuth';

export const RulesPage: React.FC = () => {
  const { user, refreshAuth } = useAuth();
  const navigate = useNavigate();
  const needsSetup = user?.onboarding_completed === false;
  const [error, setError] = useState('');
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [prefs, setPrefs] = useState<Pick<UserPreferences, 'trigger_keywords' | 'ignore_keywords'>>({
    trigger_keywords: '',
    ignore_keywords: '',
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  useEffect(() => {
    setLoading(true);
    setError('');
    api
      .getRules()
      .then((data) => {
        setPrefs({
          trigger_keywords: data.trigger_keywords,
          ignore_keywords: data.ignore_keywords,
        });
        setLoading(false);
      })
      .catch((err) => { setError(friendlyError(err, 'Could not load your rules.')); setLoading(false); });
  }, [loadAttempt]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading || error || saving) return;
    setSaving(true);
    try {
      const res = await api.updateRules(prefs);
      showToast(res.message || 'Detection rules saved successfully!', 'success');
      if (needsSetup) {
        await refreshAuth();
        navigate('/setup');
      }
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to save rules'), 'error');
    } finally {
      setSaving(false);
    }
  };

  const triggerChips = prefs.trigger_keywords
    ? prefs.trigger_keywords.split(',').map((k) => k.trim()).filter(Boolean)
    : [];

  return (
    <div className="cue-page mx-auto w-full max-w-6xl space-y-5">
      <PageHeader
        eyebrow="Cue intelligence"
        title="Detection rules"
        description="Choose which words Cue detects and which it ignores."
        icon={Sparkles}
        tone="plum"
      />

      {loading && <p role="status" className="text-sm text-slate-500">Loading your rules…</p>}
      {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-rose-50 p-4 text-sm text-rose-800"><span>{error}</span><button type="button" onClick={() => { api.retryNow(); setLoadAttempt((value) => value + 1); }} className="font-bold underline">Retry</button></div>}
      <form onSubmit={handleSave}>
        <fieldset disabled={loading || !!error || saving} className="min-w-0 space-y-6 disabled:opacity-50">
        {/* Trigger Keywords */}
        <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm sm:p-6">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Detect words
            </h2>
            <p className="mt-0.5 hidden text-xs text-slate-500 sm:block">Cue checks matching messages for events.</p>
          </div>

          <textarea
            aria-label="Trigger keywords"
            rows={3}
            value={prefs.trigger_keywords}
            onChange={(e) => setPrefs({ ...prefs, trigger_keywords: e.target.value })}
            placeholder="schedule, meeting, standup, zoom, teams, class, interview..."
            className="w-full bg-white text-slate-800 text-xs p-3.5 rounded-xl border border-amber-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
          />

          {triggerChips.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {triggerChips.slice(0, 15).map((chip) => (
                <span
                  key={chip}
                  className="rounded-md bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                >
                  {chip}
                </span>
              ))}
              {triggerChips.length > 15 && (
                <span className="text-xs text-slate-400 self-center font-medium">
                  +{triggerChips.length - 15} more
                </span>
              )}
            </div>
          )}
        </section>

        {/* Ignore Filter Keywords */}
        <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm sm:p-6">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Ignore words
            </h2>
            <p className="mt-0.5 hidden text-xs text-slate-500 sm:block">Skip promotions, auto-replies, and similar messages.</p>
          </div>

          <textarea
            aria-label="Ignore filter keywords"
            rows={2}
            value={prefs.ignore_keywords}
            onChange={(e) => setPrefs({ ...prefs, ignore_keywords: e.target.value })}
            placeholder="forwarded, out of office, auto-reply, unsubscribe, promo..."
            className="w-full bg-white text-slate-800 text-xs p-3.5 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
          />
        </section>

        {/* Submit */}
        <div className="pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-black text-sm shadow-md shadow-teal-500/20 transition-all disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : needsSetup ? 'Save and continue' : 'Save rules'}</span>
          </button>
        </div>
        </fieldset>
      </form>
    </div>
  );
};

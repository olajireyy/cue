import React, { useState } from 'react';
import { Sparkles, Loader2, ArrowUpRight } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../hooks/useToast';

interface QuickScanBoxProps {
  onExtracted?: () => void;
  placeholder?: string;
  className?: string;
}

export const QuickScanBox: React.FC<QuickScanBoxProps> = ({
  onExtracted,
  placeholder = 'Paste a message to check…',
  className = '',
}) => {
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const { showToast } = useToast();

  const handleScan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;

    setLoading(true);
    try {
      const res = await api.scanText(text);
      if (res.extracted_count > 0) {
        showToast(
          res.message || `Detected ${res.extracted_count} meeting(s)! Added to Inbox.`,
          'success'
        );
        setText('');
        onExtracted?.();
      } else {
        showToast(
          res.message || 'Scanned message, but no meetings were detected.',
          'info'
        );
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to scan message', 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`rounded-[1.5rem] border border-amber-200/70 bg-[#fff7e8] p-4 shadow-sm ${className}`}>
      <div className="mb-3 flex items-center gap-3">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-amber-200 text-amber-950">
          <Sparkles className="h-4 w-4" />
        </div>
        <div>
          <p className="text-xs font-black text-slate-900">Message scanner</p>
          <p className="text-[11px] text-slate-500">Use a complete message for the most reliable result.</p>
        </div>
      </div>

      <form onSubmit={handleScan} className="space-y-2.5">
        <textarea
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder}
          className="w-full resize-y bg-white text-slate-800 placeholder-slate-400 text-sm px-3.5 py-3 rounded-2xl border border-amber-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 transition-all outline-none"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading || !text.trim()}
          className="ml-auto px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 disabled:opacity-40 text-white text-sm font-black shadow-sm shadow-teal-500/20 flex items-center gap-2 transition-all"
        >
          {loading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <ArrowUpRight className="w-4 h-4" />
          )}
          <span>{loading ? 'Checking…' : 'Run extraction'}</span>
        </button>
      </form>
    </div>
  );
};

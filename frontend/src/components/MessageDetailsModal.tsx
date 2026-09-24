import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  User,
  Users,
  Clock,
  Sparkles,
  Calendar,
  CircleHelp,
  Trash2,
} from 'lucide-react';
import { Message } from '../types';
import { ChannelIcon } from './ChannelIcon';
import { api } from '../services/api';

interface MessageDetailsModalProps {
  message: Message | null;
  isOpen: boolean;
  onClose: () => void;
  onDelete?: (messageId: number) => void;
  onApproved?: (message: string) => void;
  onDismissReview?: (messageId: number) => Promise<void>;
  reviewBusy?: boolean;
}

export const MessageDetailsModal: React.FC<MessageDetailsModalProps> = ({
  message,
  isOpen,
  onClose,
  onDelete,
  onApproved,
  onDismissReview,
  reviewBusy = false,
}) => {
  const [reviewOpen, setReviewOpen] = React.useState(false);
  const [loadingProposal, setLoadingProposal] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [reviewError, setReviewError] = React.useState('');
  const [title, setTitle] = React.useState('');
  const [startsAt, setStartsAt] = React.useState('');
  const [location, setLocation] = React.useState('');

  React.useEffect(() => {
    setReviewOpen(false);
    setReviewError('');
  }, [message?.id]);

  const openReview = async () => {
    if (!message) return;
    setLoadingProposal(true);
    setReviewError('');
    try {
      const proposal = await api.getReviewProposal(message.id);
      setTitle(proposal.title);
      setStartsAt(proposal.starts_at);
      setLocation(proposal.location);
      setReviewOpen(true);
    } catch (error) {
      setReviewError(error instanceof Error ? error.message : 'Could not load meeting details.');
    } finally {
      setLoadingProposal(false);
    }
  };

  const approveMeeting = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!message || saving) return;
    setSaving(true);
    setReviewError('');
    try {
      const result = await api.approveReviewMessage(message.id, {
        title: title.trim(), starts_at: startsAt, location: location.trim(),
      });
      onApproved?.(result.message);
      onClose();
    } catch (error) {
      setReviewError(error instanceof Error ? error.message : 'Could not save this meeting.');
    } finally {
      setSaving(false);
    }
  };

  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || !message) return null;

  return (
    <AnimatePresence>
      <div
        onClick={onClose}
        className="fixed inset-0 top-0 left-0 right-0 bottom-0 w-screen h-screen min-h-screen bg-slate-950/60 backdrop-blur-md z-[100] flex items-center justify-center p-4 overflow-y-auto"
      >
        <motion.div
          role="dialog"
          aria-modal="true"
          onClick={(e) => e.stopPropagation()}
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          className="cue-modal bg-[#f8faf9] rounded-[2rem] max-w-lg w-full p-0 shadow-2xl shadow-slate-950/30 border border-white/70 flex flex-col max-h-[85vh] overflow-y-auto"
        >
          {/* Header */}
          <div className="sticky top-0 z-10 flex items-start justify-between gap-3 bg-[#101b2d] px-6 py-5 text-white">
            <div className="space-y-1.5 min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-teal-300 text-slate-950 inline-flex items-center gap-1">
                  <ChannelIcon channel={message.channel} className="w-3 h-3" />
                  {message.channel || 'Direct Ingest'}
                </span>

                {message.extracted_meetings && message.extracted_meetings.length > 0 && (
                  <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 inline-flex items-center gap-1">
                    <Sparkles className="w-3 h-3" />
                    Meeting Detected
                  </span>
                )}
                {onApproved && (!message.extracted_meetings || message.extracted_meetings.length === 0) && (
                  <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200">Needs review · no event created</span>
                )}
              </div>

              <h2 className="text-xl font-extrabold text-white leading-tight">
                {onApproved ? 'Review Details' : 'Scan Log Details'}
              </h2>
            </div>

            <button
              onClick={onClose}
              className="p-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Details Body */}
          <div className="px-6 py-5 space-y-4 text-sm">
            {/* Meta Row */}
            <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span className="font-bold uppercase tracking-wider">Sender / Channel</span>
                <span className="font-bold text-slate-900">{message.received_at_display || message.received_at_time_only}</span>
              </div>
              <div className="flex items-center gap-2 flex-wrap text-sm font-bold text-slate-900">
                <span className="inline-flex items-center gap-1">
                  <User className="w-4 h-4 text-slate-500" />
                  {message.sender || 'Unknown'}
                </span>
                {message.group_name && (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-full border border-indigo-200">
                    <Users className="w-3 h-3 text-indigo-500" />
                    {message.group_name}
                  </span>
                )}
              </div>
            </div>

            {onApproved && (!message.extracted_meetings || message.extracted_meetings.length === 0) && (
              <section className="rounded-2xl border border-amber-200 bg-amber-50 p-4 space-y-3" aria-label="Why this message needs review">
                <div className="flex items-center gap-2 text-sm font-extrabold text-amber-950"><CircleHelp className="h-4 w-4" /> What Cue thinks this could be</div>
                <p className="text-sm font-semibold text-slate-900">{message.review_details?.reason || 'This could be a meeting, but Cue needs you to check.'}</p>
                {message.review_details?.basis === 'current_rules' && <p className="text-xs text-amber-900">This older message has no saved scan explanation. These clues use your current rules.</p>}
                {!!message.review_details?.clues?.length && <div>
                  <p className="text-xs font-bold uppercase tracking-wide text-amber-900">Clues found</p>
                  <ul className="mt-1.5 space-y-1 text-xs text-slate-700">
                    {message.review_details.clues.map((clue, index) => <li key={index}>• {clue}</li>)}
                  </ul>
                </div>}
                <div className="border-t border-amber-200 pt-2 text-xs text-amber-950"><strong>Why it needs your review:</strong> {message.review_details?.blocker || 'Cue could not identify a reliable event and left the decision to you.'}</div>
              </section>
            )}

            {/* Extracted Meeting if any */}
            {message.extracted_meetings && message.extracted_meetings.length > 0 && (
              <div className="p-3.5 rounded-2xl bg-emerald-50/70 border border-emerald-200 space-y-1.5">
                <div className="text-xs font-bold text-emerald-900 uppercase tracking-wider flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>Extracted Meeting Trigger</span>
                </div>
                {message.extracted_meetings.map((mtg, i) => (
                  <div key={i} className="text-xs font-bold text-emerald-950">
                    • {mtg.title} ({mtg.starts_at_display || 'Scheduled'})
                  </div>
                ))}
              </div>
            )}

            {/* Raw Message Body */}
            <div>
              {message.channel === 'WhatsApp' && message.capture_status === 'preview' && (
                <p className="mb-2 text-xs font-semibold text-amber-800">Preview only — Cue is trying to recover the full message.</p>
              )}
              {message.channel === 'WhatsApp' && message.capture_status === 'unverified' && (
                <p className="mb-2 text-xs text-slate-500">Older capture; Cue has not verified it against the full chat message.</p>
              )}
              <div className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1.5">
                Original message
              </div>
              <div className="p-4 rounded-2xl bg-slate-900 text-slate-200 font-mono text-xs leading-relaxed whitespace-pre-wrap break-words border border-slate-800 select-text">
                {message.body}
              </div>
            </div>

            {reviewOpen && (!message.extracted_meetings || message.extracted_meetings.length === 0) && (
              <form id="review-meeting-form" onSubmit={approveMeeting} className="space-y-3 rounded-2xl border border-sky-200 bg-sky-50 p-4">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Review event details</h3>
                  <p className="mt-1 text-xs text-slate-600">Saving adds a pending event to Inbox. You can confirm and schedule its reminder there.</p>
                </div>
                <label className="block text-xs font-bold text-slate-700">Title
                  <input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={500} className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900" />
                </label>
                <label className="block text-xs font-bold text-slate-700">Date and time
                  <input type="datetime-local" value={startsAt} onChange={(event) => setStartsAt(event.target.value)} required className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900" />
                </label>
                <label className="block text-xs font-bold text-slate-700">Location or link (optional)
                  <input value={location} onChange={(event) => setLocation(event.target.value)} maxLength={300} className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900" />
                </label>
                <button type="submit" disabled={saving} className="rounded-xl bg-teal-700 px-4 py-2 text-xs font-bold text-white hover:bg-teal-800 disabled:opacity-60">
                  {saving ? 'Saving…' : 'Save to Inbox'}
                </button>
              </form>
            )}
            {reviewError && <p role="alert" className="text-xs font-semibold text-rose-700">{reviewError}</p>}
          </div>

          {/* Footer */}
          <div className="mx-6 pb-6 pt-4 border-t border-slate-200 flex items-center justify-between gap-2">
            {onDismissReview && (!message.extracted_meetings || message.extracted_meetings.length === 0) && (
              <button type="button" disabled={saving || reviewBusy} onClick={() => onDismissReview(message.id)} className="rounded-xl border border-rose-200 px-3 py-2 text-xs font-bold text-rose-800 hover:bg-rose-50 disabled:opacity-60">{reviewBusy ? 'Dismissing…' : 'Dismiss'}</button>
            )}
            {onApproved && (!message.extracted_meetings || message.extracted_meetings.length === 0) && !reviewOpen && (
              <button type="button" onClick={openReview} disabled={loadingProposal} className="inline-flex items-center gap-1 rounded-xl bg-teal-700 px-3 py-2 text-xs font-bold text-white hover:bg-teal-800 disabled:opacity-60">
                <Calendar className="h-3.5 w-3.5" /> {loadingProposal ? 'Loading…' : 'Review as event'}
              </button>
            )}
            {onDelete && (
              <button
                type="button"
                onClick={() => {
                  if (window.confirm('Delete this message log from history?')) {
                    onDelete(message.id);
                    onClose();
                  }
                }}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-bold border border-rose-200 transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete Log</span>
              </button>
            )}

            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold transition-all ml-auto"
            >
              Close
            </button>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
};

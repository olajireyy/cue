import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Inbox as InboxIcon,
  Check,
  X,
  Calendar,
  MapPin,
  Clock,
  User,
  Users,
  Sparkles,
  Edit3,
  Plus,
  Save,
  Eye,
  AlertCircle,
  GitMerge,
  ShieldAlert,
} from 'lucide-react';
import { useInbox } from '../hooks/useInbox';
import { MeetingCardSkeleton } from '../components/Skeletons';
import { MeetingDetailsModal } from '../components/MeetingDetailsModal';
import { MessageDetailsModal } from '../components/MessageDetailsModal';
import { Meeting, Message } from '../types';
import { PageHeader } from '../components/PageHeader';
import { ChannelIcon } from '../components/ChannelIcon';
import { api } from '../services/api';
import { useToast } from '../hooks/useToast';

export const InboxPage: React.FC<{ pendingCount?: number; reviewCount?: number }> = ({ pendingCount = 0, reviewCount = 0 }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') === 'review' ? 'review' : 'meetings';
  const {
    meetings,
    loading,
    loadingMore,
    total,
    hasMore,
    error,
    loadMore,
    retry: retryMeetings,
    actionLoadingIds,
    confirmMeeting,
    updateLocation,
    dismissMeeting,
    mergeMeeting,
    refetch: refetchMeetings,
  } = useInbox();
  const { showToast } = useToast();
  const [reviewMessages, setReviewMessages] = useState<Message[]>([]);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewLoadingMore, setReviewLoadingMore] = useState(false);
  const [reviewTotal, setReviewTotal] = useState(0);
  const [reviewReachedEnd, setReviewReachedEnd] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [selectedReviewMessage, setSelectedReviewMessage] = useState<Message | null>(null);
  const [dismissingReviewId, setDismissingReviewId] = useState<number | null>(null);
  const [editingLocationId, setEditingLocationId] = useState<number | null>(null);
  const [locationInput, setLocationInput] = useState('');
  const [selectedDetailsMeeting, setSelectedDetailsMeeting] = useState<Meeting | null>(null);
  const [conflictBusy, setConflictBusy] = useState(false);

  const handleConflictAction = async (meetingId: number, action: 'confirm' | 'dismiss') => {
    setConflictBusy(true);
    try {
      const result = action === 'confirm' ? await api.confirmMeeting(meetingId) : await api.dismissMeeting(meetingId);
      setSelectedDetailsMeeting((current) => {
        if (!current) return null;
        const status = action === 'confirm' ? 'confirmed' : 'dismissed';
        return current.id === meetingId
          ? { ...current, status }
          : current.related_meeting?.id === meetingId
            ? { ...current, related_meeting: { ...current.related_meeting, status } }
            : current;
      });
      await refetchMeetings();
      window.dispatchEvent(new Event('cue:counts-changed'));
      showToast(result.message || (action === 'confirm' ? 'Meeting scheduled.' : 'Meeting dismissed.'), action === 'confirm' ? 'success' : 'info');
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Could not update meeting.', 'error');
    } finally {
      setConflictBusy(false);
    }
  };

  const fetchReview = () => {
    api.getHistory(true).then((result) => {
      const incoming = result.messages || [];
      setReviewMessages((current) => {
        if (!incoming.length) return result.count === 0 ? [] : current;
        const seen = new Set(incoming.map((message) => message.id));
        return [...incoming, ...current.filter((message) => !seen.has(message.id) && message.id < incoming[incoming.length - 1].id)];
      });
      setReviewTotal(result.count);
      setReviewError(null);
      setReviewLoading(false);
    }).catch((err) => {
      setReviewError(err instanceof Error ? err.message : 'Could not load review messages.');
      setReviewLoading(false);
    });
  };

  const loadMoreReview = async () => {
    if (reviewLoadingMore || reviewReachedEnd || reviewMessages.length >= reviewTotal) return;
    setReviewLoadingMore(true);
    try {
      const result = await api.getHistory(true, reviewMessages[reviewMessages.length - 1]?.id);
      setReviewMessages((current) => {
        const seen = new Set(current.map((message) => message.id));
        return [...current, ...result.messages.filter((message) => !seen.has(message.id))];
      });
      setReviewTotal(result.count);
      setReviewReachedEnd(!result.has_more);
      setReviewError(null);
    } catch (err) {
      setReviewError(err instanceof Error ? err.message : 'Could not load more review messages.');
    } finally {
      setReviewLoadingMore(false);
    }
  };

  useEffect(() => {
    if (activeTab !== 'review') return;
    setReviewLoading(true);
    fetchReview();
    const interval = setInterval(fetchReview, 4000);
    return () => clearInterval(interval);
  }, [activeTab]);

  const handleStartEditLocation = (id: number, currentLoc: string = '') => {
    setEditingLocationId(id);
    setLocationInput(currentLoc);
  };

  const handleSaveLocation = async (id: number) => {
    await updateLocation(id, locationInput.trim());
    setEditingLocationId(null);
    setLocationInput('');
  };

  const handleDismissReview = async (id: number) => {
    setDismissingReviewId(id);
    try {
      await api.dismissReviewMessage(id);
      setReviewMessages((current) => current.filter((message) => message.id !== id));
      setReviewTotal((count) => Math.max(0, count - 1));
      if (selectedReviewMessage?.id === id) setSelectedReviewMessage(null);
      window.dispatchEvent(new Event('cue:counts-changed'));
      showToast('Message dismissed from review. It remains in Scan Logs.', 'info');
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Could not dismiss message.', 'error');
    } finally {
      setDismissingReviewId(null);
    }
  };

  return (
    <div className="cue-page space-y-5">
      <PageHeader
        eyebrow="Review queue"
        title="Inbox"
        description="Confirm detected events and review messages Cue could not place with confidence."
        icon={InboxIcon}
        tone="amber"
      >
        <Link to="/scan" className="inline-flex items-center rounded-xl bg-teal-700 px-4 py-3 text-sm font-bold text-white hover:bg-teal-800">Scan message</Link>
        <div className="border-l-2 border-amber-500 pl-4">
          <p className="text-2xl font-semibold tabular-nums">{pendingCount + reviewCount}</p>
          <p className="text-xs text-slate-500">waiting for review</p>
        </div>
      </PageHeader>

      <div className="flex flex-wrap gap-6 border-b border-slate-200 px-1">
        <button type="button" onClick={() => setSearchParams({})} className={`border-b-2 px-1 pb-3 pt-1 text-sm font-semibold transition-colors ${activeTab === 'meetings' ? 'border-teal-700 text-slate-950' : 'border-transparent text-slate-500 hover:text-slate-900'}`}>
          Meetings <span className="ml-1 text-xs tabular-nums text-slate-500">{pendingCount}</span>
        </button>
        <button type="button" onClick={() => setSearchParams({ tab: 'review' })} className={`border-b-2 px-1 pb-3 pt-1 text-sm font-semibold transition-colors ${activeTab === 'review' ? 'border-teal-700 text-slate-950' : 'border-transparent text-slate-500 hover:text-slate-900'}`}>
          Needs Review <span className="ml-1 text-xs tabular-nums text-slate-500">{reviewCount}</span>
        </button>
      </div>

      {activeTab === 'review' && (
        <div className="space-y-3">
          {reviewError && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-950"><span>{reviewError}</span><button type="button" onClick={() => { api.retryNow(); fetchReview(); }} className="font-semibold underline">Retry</button></div>}
          <div className="overflow-hidden rounded-2xl bg-white px-5 shadow-sm divide-y divide-slate-100">
          {reviewLoading ? <MeetingCardSkeleton /> : reviewMessages.length ? reviewMessages.map((message) => (
            <div key={message.id} className="py-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-700">
                  <ChannelIcon channel={message.channel || message.source} className="h-4 w-4" />
                  <span>{message.sender || 'Unknown sender'}</span>
                  {message.group_name && <span className="text-slate-500">· {message.group_name}</span>}
                </div>
                <span className="text-xs text-slate-400">{message.received_at_display}</span>
              </div>
              <p className="mt-3 text-sm text-slate-700"><span className="font-extrabold text-slate-900">Cue’s read:</span> {message.review_details?.reason || 'This could be a meeting, but Cue needs you to check.'}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => setSelectedReviewMessage(message)} className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-teal-800">
                  <Eye className="h-3.5 w-3.5" /> Review details
                </button>
                <button type="button" disabled={dismissingReviewId === message.id} onClick={() => handleDismissReview(message.id)} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 disabled:opacity-50">
                  <X className="h-3.5 w-3.5" /> {dismissingReviewId === message.id ? 'Dismissing...' : 'Dismiss'}
                </button>
              </div>
            </div>
          )) : !reviewError && <div className="py-10 text-center text-sm text-slate-500">No messages waiting for review.</div>}
          </div>
          {!reviewReachedEnd && reviewMessages.length < reviewTotal && <button type="button" disabled={reviewLoadingMore} onClick={loadMoreReview} className="w-full rounded-lg bg-white py-3 text-sm font-semibold text-teal-800 shadow-sm hover:bg-slate-50 disabled:opacity-50">{reviewLoadingMore ? 'Loading…' : `Load more messages (${reviewMessages.length} of ${reviewTotal})`}</button>}
        </div>
      )}

      {/* Meeting Cards List */}
      {activeTab === 'meetings' && <div className="space-y-3">
        {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-950"><span>{error}</span><button type="button" onClick={retryMeetings} className="font-semibold underline">Retry</button></div>}
        {loading ? (
          Array(3)
            .fill(0)
            .map((_, i) => <MeetingCardSkeleton key={i} />)
        ) : meetings.length > 0 ? (
          <AnimatePresence>
            {meetings.map((meeting) => {
              const isBusy = actionLoadingIds.includes(meeting.id);
              const isEditingLoc = editingLocationId === meeting.id;
              return (
                <motion.div
                  key={meeting.id}
                  layout
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{
                    opacity: 0,
                    x: -50,
                    scale: 0.95,
                    transition: { duration: 0.25 },
                  }}
                  className="rounded-2xl bg-white p-5 shadow-sm transition-shadow hover:shadow-md sm:p-6"
                >
                  {/* Top Row: Info & Actions */}
                  <div className="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4">
                    <div className="flex w-full items-start gap-3.5 flex-1 min-w-0">
                      {/* Channel Icon Badge */}
                      <div className="mt-0.5 flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                        <ChannelIcon channel={meeting.channel} className="h-5 w-5" />
                      </div>

                      {/* Main Title & Pills */}
                      <div className="space-y-1.5 flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          {/* Keyword Badge */}
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500">
                            <Sparkles className="w-3 h-3" />
                            {meeting.keyword || 'Meeting'}
                          </span>

                          {/* Sender Pill */}
                          {meeting.sender && (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                              <User className="w-3 h-3 text-slate-500" />
                              {meeting.sender}
                            </span>
                          )}

                          {/* Group Pill */}
                          {meeting.group && (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                              <Users className="w-3 h-3 text-slate-400" />
                              {meeting.group}
                            </span>
                          )}

                          {/* Pending vs Ended Pill */}
                          {meeting.is_expired ? (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-400">
                              <Clock className="w-2.5 h-2.5 text-slate-400" />
                              Event Ended
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800">
                              <Clock className="w-2.5 h-2.5 text-amber-600" />
                              Pending Confirmation
                            </span>
                          )}

                          {meeting.is_edited && (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                              <Edit3 className="w-2.5 h-2.5" />
                              Edited
                            </span>
                          )}

                          {meeting.match_status === 'possible_duplicate' && (
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800">
                              <GitMerge className="w-3 h-3" /> Possible duplicate
                            </span>
                          )}
                          {meeting.match_status === 'conflict' && (
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
                              <ShieldAlert className="w-3 h-3" /> Same-start clash
                            </span>
                          )}
                        </div>

                        {/* Title */}
                        <h3 className="text-base font-extrabold leading-snug text-slate-900">
                          {meeting.title}
                        </h3>

                        {/* Meeting Schedule Time & Location */}
                        <div className="flex items-center gap-3 text-xs font-semibold text-slate-900 flex-wrap">
                          <span className="inline-flex items-center gap-1.5 text-teal-700 font-bold">
                            <Calendar className="w-3.5 h-3.5 text-teal-600" />
                            {meeting.starts_at_display}
                          </span>

                          {/* Location Display or Add Location Button */}
                          {!isEditingLoc ? (
                            meeting.location ? (
                              <div className="inline-flex min-w-0 max-w-full items-start gap-1 text-xs text-slate-600">
                                <MapPin className="w-3 h-3 text-slate-500 flex-shrink-0" />
                                <span className="min-w-0 font-semibold">{meeting.location}</span>
                                <button
                                  type="button"
                                  onClick={() => handleStartEditLocation(meeting.id, meeting.location)}
                                  title="Edit location"
                                  className="ml-1 p-0.5 text-slate-400 hover:text-teal-600 transition-colors"
                                >
                                  <Edit3 className="w-2.5 h-2.5" />
                                </button>
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => handleStartEditLocation(meeting.id, '')}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900"
                              >
                                <Plus className="w-3 h-3" />
                                <span>Add Venue / Room</span>
                              </button>
                            )
                          ) : null}
                        </div>

                        {/* Inline Location Editor Input */}
                        {isEditingLoc && (
                          <div className="flex items-center gap-2 pt-1 flex-wrap">
                            <div className="relative w-full min-w-0 flex-auto max-w-md">
                              <MapPin className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                              <input
                                type="text"
                                value={locationInput}
                                onChange={(e) => setLocationInput(e.target.value)}
                                placeholder="Physical location (e.g. Room 302, Starbucks) or meeting link"
                                autoFocus
                                className="w-full text-xs font-semibold pl-8 pr-3 py-1.5 rounded-lg border border-teal-400 focus:outline-none focus:ring-2 focus:ring-teal-500/20 bg-white"
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') handleSaveLocation(meeting.id);
                                  if (e.key === 'Escape') setEditingLocationId(null);
                                }}
                              />
                            </div>
                            <button
                              type="button"
                              onClick={() => handleSaveLocation(meeting.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold transition-all"
                            >
                              <Save className="w-3 h-3" />
                              <span>Save</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingLocationId(null)}
                              className="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 text-xs font-bold transition-all"
                            >
                              Cancel
                            </button>
                          </div>
                        )}

                        {meeting.related_meeting && meeting.match_status === 'possible_duplicate' && (
                          <div className="border-l-2 border-amber-500 bg-amber-50/50 py-2 pl-3 text-xs text-amber-950">
                            <p className="font-extrabold">Could be the same event as “{meeting.related_meeting.title}”</p>
                            <p className="mt-1 text-amber-800">{meeting.related_meeting.starts_at_display}. Merge the sources if it is the same event, or keep it separate.</p>
                          </div>
                        )}
                        {meeting.related_meeting && meeting.match_status === 'conflict' && (
                          <div className="border-l-2 border-rose-500 bg-rose-50/50 py-2 pl-3 text-xs text-rose-950">
                            <p className="font-extrabold">Starts at the same time as “{meeting.related_meeting.title}”</p>
                            <p className="mt-1 text-rose-700">Open Details to compare both messages and choose which event to schedule or dismiss.</p>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Action Buttons */}
                    <div className="flex w-full flex-shrink-0 flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-3 sm:w-auto sm:border-0 sm:pt-0">
                      <button
                        type="button"
                        onClick={() => setSelectedDetailsMeeting(meeting)}
                        className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-xs transition-colors"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Details</span>
                      </button>

                      {meeting.match_status === 'possible_duplicate' && meeting.related_meeting && (
                        <button
                          type="button"
                          onClick={() => mergeMeeting(meeting.id)}
                          disabled={isBusy}
                          className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-900 text-xs font-semibold transition-colors disabled:opacity-50"
                        >
                          <GitMerge className="w-3.5 h-3.5" />
                          <span>Merge sources</span>
                        </button>
                      )}

                      <button
                        onClick={() => dismissMeeting(meeting.id)}
                        disabled={isBusy}
                        className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg text-slate-600 hover:bg-rose-50 hover:text-rose-700 text-xs font-semibold transition-colors disabled:opacity-50"
                      >
                        <X className="w-3.5 h-3.5" />
                        <span>Dismiss</span>
                      </button>

                      {meeting.is_expired ? (
                        <div
                          title="This event has already ended and cannot be scheduled."
                          className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-slate-100 text-slate-400 text-xs font-semibold cursor-not-allowed select-none"
                        >
                          <AlertCircle className="w-3.5 h-3.5 text-slate-400" />
                          <span>Event Passed</span>
                        </div>
                      ) : (
                        <button
                          onClick={() => confirmMeeting(meeting.id)}
                          disabled={isBusy}
                          className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-xs font-semibold transition-colors disabled:opacity-50"
                        >
                          <Check className="w-3.5 h-3.5" />
                          <span>{meeting.match_status === 'possible_duplicate' ? 'Keep separate' : meeting.match_status === 'conflict' ? 'Schedule this' : 'Confirm & Schedule'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        ) : !error && (
          <div className="rounded-2xl bg-white p-12 text-center shadow-sm space-y-3">
            <div className="w-14 h-14 rounded-2xl bg-slate-100 text-teal-700 flex items-center justify-center mx-auto">
              <Check className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">
              Your Inbox is All Caught Up!
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              No pending meetings waiting for confirmation. New detections from WhatsApp or Email will appear here automatically.
            </p>
          </div>
        )}
        {hasMore && <button type="button" disabled={loadingMore} onClick={loadMore} className="w-full rounded-lg bg-white py-3 text-sm font-semibold text-teal-800 shadow-sm hover:bg-slate-50 disabled:opacity-50">{loadingMore ? 'Loading…' : `Load more meetings (${meetings.length} of ${total})`}</button>}
      </div>}

      {/* Details Modal */}
      <MeetingDetailsModal
        meeting={selectedDetailsMeeting}
        isOpen={!!selectedDetailsMeeting}
        onClose={() => setSelectedDetailsMeeting(null)}
        onConflictAction={handleConflictAction}
        conflictBusy={conflictBusy}
      />
      <MessageDetailsModal
        message={selectedReviewMessage}
        isOpen={!!selectedReviewMessage}
        onClose={() => setSelectedReviewMessage(null)}
        onDismissReview={handleDismissReview}
        reviewBusy={dismissingReviewId === selectedReviewMessage?.id}
        onApproved={(message) => {
          setSelectedReviewMessage(null);
          fetchReview();
          refetchMeetings();
          window.dispatchEvent(new Event('cue:counts-changed'));
          setSearchParams({});
          showToast(message, 'success');
        }}
      />
    </div>
  );
};

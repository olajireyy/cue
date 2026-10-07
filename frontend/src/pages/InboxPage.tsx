import { peekResponse } from '../services/offline';
import { pollWhileVisible } from '../services/polling';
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
  const [reviewMessages, setReviewMessages] = useState<Message[]>(() => peekResponse<{messages:Message[]}>('/api/history/?filter=review')?.messages || []);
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

  const targetMeeting = Number(searchParams.get('meeting'));
  const targetMessage = Number(searchParams.get('message'));
  useEffect(() => {
    let cancelled = false;
    if (Number.isSafeInteger(targetMeeting) && targetMeeting > 0) {
      void api.getInbox(undefined, targetMeeting).then(result => {
        if (!cancelled) { setSelectedDetailsMeeting(result.meetings[0] || null); if(!result.meetings.length) showToast('This detection has already been handled.', 'info'); }
      }).catch(() => { if(!cancelled) showToast('Could not load the event details.', 'error'); });
    }
    if (Number.isSafeInteger(targetMessage) && targetMessage > 0) {
      void api.getHistory(true, undefined, targetMessage).then(result => {
        if (!cancelled) { setSelectedReviewMessage(result.messages[0] || null); if(!result.messages.length) showToast('This message has already been reviewed.', 'info'); }
      }).catch(() => { if(!cancelled) showToast('Could not load the message details.', 'error'); });
    }
    return () => { cancelled = true; };
  }, [targetMeeting, targetMessage, showToast]);

  const handleConflictAction = async (meetingId: number, action: 'confirm' | 'dismiss') => {
    setConflictBusy(true);
    const target = selectedDetailsMeeting?.id === meetingId
      ? selectedDetailsMeeting : selectedDetailsMeeting?.related_meeting?.id === meetingId
        ? selectedDetailsMeeting.related_meeting : null;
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
      window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { pendingDelta: target?.status === 'pending' ? -1 : 0, phase: 'settled' } }));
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
    setReviewLoading(!reviewMessages.length && !peekResponse('/api/history/?filter=review'));
    fetchReview();
    const stopPolling = pollWhileVisible(fetchReview, 30000);
    return stopPolling;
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
    const dismissedMessage = reviewMessages.find((message) => message.id === id);
    setReviewMessages((current) => current.filter((message) => message.id !== id));
    setReviewTotal((count) => Math.max(0, count - 1));
    window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { reviewDelta: -1, phase: 'optimistic' } }));
    try {
      await api.dismissReviewMessage(id);
      if (selectedReviewMessage?.id === id) setSelectedReviewMessage(null);
      window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { phase: 'settled' } }));
      showToast('Message dismissed from review. It remains in Scan Logs.', 'info');
    } catch (error) {
      if (dismissedMessage) setReviewMessages((current) => [dismissedMessage, ...current.filter((message) => message.id !== id)]);
      setReviewTotal((count) => count + 1);
      window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { reviewDelta: 1, phase: 'settled' } }));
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
        description="Confirm events and check uncertain messages."
        icon={InboxIcon}
        tone="amber"
      >
        <Link to="/scan" className="inline-flex items-center rounded-xl bg-teal-700 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-800 sm:px-4 sm:py-3 sm:text-sm">Scan message</Link>
        <div className="flex items-baseline gap-1.5 border-l-2 border-amber-500 pl-3 sm:block sm:pl-4">
          <p className="text-xl font-semibold tabular-nums sm:text-2xl">{pendingCount + reviewCount}</p>
          <p className="text-xs text-slate-500">waiting</p>
        </div>
      </PageHeader>

      <div className="flex gap-4 border-b border-slate-200 px-1 sm:gap-6">
        <button type="button" onClick={() => setSearchParams({})} className={`border-b-2 px-1 pb-3 pt-1 text-sm font-semibold transition-colors ${activeTab === 'meetings' ? 'border-teal-700 text-slate-950' : 'border-transparent text-slate-500 hover:text-slate-900'}`}>
          Meetings <span className="ml-1 text-xs tabular-nums text-slate-500">{pendingCount}</span>
        </button>
        <button type="button" onClick={() => setSearchParams({ tab: 'review' })} className={`border-b-2 px-1 pb-3 pt-1 text-sm font-semibold transition-colors ${activeTab === 'review' ? 'border-teal-700 text-slate-950' : 'border-transparent text-slate-500 hover:text-slate-900'}`}>
          Review <span className="ml-1 text-xs tabular-nums text-slate-500">{reviewCount}</span>
        </button>
      </div>

      {activeTab === 'review' && (
        <div className="space-y-3">
          {reviewError && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-950"><span>{reviewError}</span><button type="button" onClick={() => { api.retryNow(); fetchReview(); }} className="font-semibold underline">Retry</button></div>}
          <div className="divide-y divide-slate-100 overflow-hidden rounded-2xl bg-white px-4 shadow-sm sm:px-5">
          {reviewLoading ? <MeetingCardSkeleton /> : reviewMessages.length ? reviewMessages.map((message) => (
            <div key={message.id} className="py-4 sm:py-5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-2 text-xs font-semibold text-slate-700">
                  <ChannelIcon channel={message.channel || message.source} className="h-4 w-4" />
                  <span className="truncate">{message.sender || 'Unknown sender'}</span>
                  {message.group_name && <span className="hidden text-slate-500 sm:inline">· {message.group_name}</span>}
                </div>
                <span className="shrink-0 text-[11px] text-slate-400 sm:text-xs">{message.received_at_display}</span>
              </div>
              <p className="mt-2 line-clamp-2 text-sm leading-5 text-slate-700">{message.review_details?.reason || 'Possible event. Check the details.'}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => setSelectedReviewMessage(message)} className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800">
                  <Eye className="h-3.5 w-3.5" /> Review
                </button>
                <button type="button" disabled={dismissingReviewId === message.id} onClick={() => handleDismissReview(message.id)} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-50">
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
                  className="rounded-2xl bg-white p-4 shadow-sm transition-shadow hover:shadow-md sm:p-6"
                >
                  {/* Top Row: Info & Actions */}
                  <div className="flex flex-col items-stretch justify-between gap-3 lg:flex-row lg:items-center lg:gap-4">
                    <div className="flex w-full min-w-0 flex-1 items-start gap-3 sm:gap-3.5">
                      {/* Channel Icon Badge */}
                      <div className="mt-0.5 flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600 sm:h-10 sm:w-10">
                        <ChannelIcon channel={meeting.channel} className="h-4 w-4 sm:h-5 sm:w-5" />
                      </div>

                      {/* Main Title & Pills */}
                      <div className="space-y-1.5 flex-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          {/* Keyword Badge */}
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500">
                            <Sparkles className="w-3 h-3" />
                            {meeting.keyword || 'Meeting'}
                          </span>

                          {/* Sender Pill */}
                          {meeting.sender && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <User className="w-3 h-3 text-slate-500" />
                              {meeting.sender}
                            </span>
                          )}

                          {/* Group Pill */}
                          {meeting.group && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
                              <Users className="w-3 h-3 text-slate-400" />
                              {meeting.group}
                            </span>
                          )}

                          {/* Pending vs Ended Pill */}
                          {meeting.is_expired ? (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-400">
                              <Clock className="w-2.5 h-2.5 text-slate-400" />
                              Ended
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800">
                              <Clock className="w-2.5 h-2.5 text-amber-600" />
                              Pending
                            </span>
                          )}

                          {meeting.is_edited && (
                            <span className="hidden items-center gap-1 text-xs font-normal text-slate-500 sm:inline-flex">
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
                        <h3 className="text-[15px] font-semibold leading-snug text-slate-900 sm:text-base sm:font-bold">
                          {meeting.title}
                        </h3>

                        {/* Meeting Schedule Time & Location */}
                        <div className="flex flex-col items-start gap-1.5 text-xs text-slate-700 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
                          <span className="inline-flex items-center gap-1.5 font-semibold text-teal-700">
                            <Calendar className="w-3.5 h-3.5 text-teal-600" />
                            {meeting.starts_at_display}
                          </span>

                          {/* Location Display or Add Location Button */}
                          {!isEditingLoc ? (
                            meeting.location ? (
                              <div className="inline-flex min-w-0 max-w-full items-start gap-1 text-xs text-slate-600">
                                <MapPin className="w-3 h-3 text-slate-500 flex-shrink-0" />
                                <span className="min-w-0 break-words font-normal">{meeting.location}</span>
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
                                <span>Add location</span>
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
                            <p className="font-semibold">Possible duplicate: “{meeting.related_meeting.title}”</p>
                            <p className="mt-1 hidden text-amber-800 sm:block">{meeting.related_meeting.starts_at_display}. Merge it or keep it separate.</p>
                          </div>
                        )}
                        {meeting.related_meeting && meeting.match_status === 'conflict' && (
                          <div className="border-l-2 border-rose-500 bg-rose-50/50 py-2 pl-3 text-xs text-rose-950">
                            <p className="font-semibold">Clashes with “{meeting.related_meeting.title}”</p>
                            <p className="mt-1 hidden text-rose-700 sm:block">Open details to compare them.</p>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Action Buttons */}
                    <div className="flex w-full flex-shrink-0 flex-wrap items-center gap-2 border-t border-slate-100 pt-3 lg:w-auto lg:justify-end lg:border-0 lg:pt-0">
                      <button
                        type="button"
                        onClick={() => setSelectedDetailsMeeting(meeting)}
                        className="inline-flex basis-[calc(50%_-_0.25rem)] items-center justify-center gap-1.5 rounded-xl bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-200 sm:basis-auto"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Details</span>
                      </button>

                      {meeting.match_status === 'possible_duplicate' && meeting.related_meeting && (
                        <button
                          type="button"
                          onClick={() => mergeMeeting(meeting.id)}
                          disabled={isBusy}
                          className="inline-flex basis-[calc(50%_-_0.25rem)] items-center justify-center gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900 transition-colors hover:bg-amber-100 disabled:opacity-50 sm:basis-auto"
                        >
                          <GitMerge className="w-3.5 h-3.5" />
                          <span>Merge</span>
                        </button>
                      )}

                      <button
                        onClick={() => dismissMeeting(meeting.id)}
                        disabled={isBusy}
                        className="inline-flex basis-[calc(50%_-_0.25rem)] items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold text-slate-600 transition-colors hover:bg-rose-50 hover:text-rose-700 disabled:opacity-50 sm:basis-auto"
                      >
                        <X className="w-3.5 h-3.5" />
                        <span>Dismiss</span>
                      </button>

                      {meeting.is_expired ? (
                        <div
                          title="This event has already ended and cannot be scheduled."
                          className="inline-flex basis-[calc(50%_-_0.25rem)] cursor-not-allowed select-none items-center justify-center gap-1.5 rounded-lg bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-400 sm:basis-auto"
                        >
                          <AlertCircle className="w-3.5 h-3.5 text-slate-400" />
                          <span>Passed</span>
                        </div>
                      ) : (
                        <button
                          onClick={() => confirmMeeting(meeting.id)}
                          disabled={isBusy}
                          className="inline-flex basis-[calc(50%_-_0.25rem)] items-center justify-center gap-1.5 rounded-lg bg-teal-700 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:opacity-50 sm:basis-auto"
                        >
                          <Check className="w-3.5 h-3.5" />
                          <span>{meeting.match_status === 'possible_duplicate' ? 'Keep separate' : meeting.match_status === 'conflict' ? 'Schedule' : 'Confirm'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        ) : !error && (
          <div className="space-y-3 rounded-2xl bg-white p-8 text-center shadow-sm sm:p-12">
            <div className="w-14 h-14 rounded-2xl bg-slate-100 text-teal-700 flex items-center justify-center mx-auto">
              <Check className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              Inbox clear
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              New detections will appear here.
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
          // Reviewing creates a pending meeting; the combined badge stays the same.
          window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { reviewDelta: -1, pendingDelta: 1, phase: 'settled' } }));
          setSearchParams({});
          showToast(message, 'success');
        }}
      />
    </div>
  );
};

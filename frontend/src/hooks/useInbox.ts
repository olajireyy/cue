import { friendlyError } from '../services/friendlyError';
import { peekResponse } from '../services/offline';
import { pollWhileVisible } from '../services/polling';
import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../services/api';
import { Meeting } from '../types';
import { useToast } from './useToast';

const changePendingCount = (pendingDelta: number, phase: 'optimistic' | 'settled') => {
  window.dispatchEvent(new CustomEvent('cue:counts-changed', { detail: { pendingDelta, phase } }));
};

export function useInbox(pollInterval = 30000) {
  const [meetings, setMeetings] = useState<Meeting[]>(() => peekResponse<{meetings: Meeting[]}>('/api/inbox/')?.meetings || []);
  const [loading, setLoading] = useState(() => !peekResponse('/api/inbox/'));
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(() => peekResponse<{count:number}>('/api/inbox/')?.count || 0);
  const [reachedEnd, setReachedEnd] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionLoadingIds, setActionLoadingIds] = useState<number[]>([]);
  const { showToast } = useToast();
  const isMounted = useRef(true);
  const knownIdsRef = useRef<Set<number>>(new Set());
  const fetchingRef = useRef(false);

  const fetchInbox = useCallback(async (isInitial = false) => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    try {
      const data = await api.getInbox();
      if (isMounted.current) {
        const incoming = data.meetings || [];
        
        // Check if any brand new meeting arrived during session
        if (!isInitial && knownIdsRef.current.size > 0) {
          const newItems = incoming.filter((m) => !knownIdsRef.current.has(m.id));
          if (newItems.length > 0) {
            // Optional: gentle toast when new detection arrives in real time
            const item = newItems[0];
            showToast(`New detection: ${item.title}`, 'info');
          }
        }

        // Update known IDs
        knownIdsRef.current = new Set([...knownIdsRef.current, ...incoming.map((m) => m.id)]);
        setMeetings((current) => {
          const seen = new Set(incoming.map((m) => m.id));
          if (!incoming.length) return data.count === 0 ? [] : current;
          return [...incoming, ...current.filter((m) => !seen.has(m.id) && m.id < incoming[incoming.length - 1].id)];
        });
        setTotal(data.count);
        setError(null);
        setLoading(false);
      }
    } catch (err: any) {
      if (isMounted.current) {
        setError(friendlyError(err, 'Could not load the inbox.'));
        setLoading(false);
      }
    } finally {
      fetchingRef.current = false;
    }
  }, [showToast]);

  const loadMore = async () => {
    if (fetchingRef.current || loadingMore || reachedEnd || meetings.length >= total) return;
    fetchingRef.current = true;
    setLoadingMore(true);
    try {
      const data = await api.getInbox(meetings[meetings.length - 1]?.id);
      setMeetings((current) => {
        const seen = new Set(current.map((m) => m.id));
        return [...current, ...data.meetings.filter((m) => !seen.has(m.id))];
      });
      setTotal(data.count);
      setReachedEnd(!data.has_more);
      setError(null);
    } catch (err) {
      setError(friendlyError(err, 'Could not load more inbox items.'));
    } finally {
      setLoadingMore(false);
      fetchingRef.current = false;
    }
  };

  useEffect(() => {
    isMounted.current = true;
    fetchInbox(true);

    const stopPolling = pollWhileVisible(() => {
      fetchInbox(false);
    }, pollInterval);

    return () => {
      isMounted.current = false;
      stopPolling();
    };
  }, [fetchInbox, pollInterval]);

  const confirmMeeting = async (id: number, customLocation?: string) => {
    const meeting = meetings.find((m) => m.id === id);
    setActionLoadingIds((prev) => [...prev, id]);

    // Optimistic removal
    setMeetings((prev) => prev.filter((m) => m.id !== id));
    setTotal((count) => Math.max(0, count - 1));
    knownIdsRef.current.delete(id);
    changePendingCount(-1, 'optimistic');

    try {
      const res = await api.confirmMeeting(id, customLocation);
      changePendingCount(0, 'settled');
      showToast(res.message || `Meeting "${meeting?.title || ''}" confirmed! Alarm set.`, 'success');
    } catch (err: any) {
      // Revert if failed
      if (meeting) {
        setMeetings((prev) => [meeting, ...prev]);
        setTotal((count) => count + 1);
        knownIdsRef.current.add(id);
      }
      changePendingCount(1, 'settled');
      showToast(friendlyError(err, 'Failed to confirm meeting'), 'error');
    } finally {
      setActionLoadingIds((prev) => prev.filter((item) => item !== id));
    }
  };

  const updateLocation = async (id: number, newLocation: string) => {
    try {
      const res = await api.updateMeetingLocation(id, newLocation);
      setMeetings((prev) =>
        prev.map((m) => (m.id === id ? { ...m, location: res.location } : m))
      );
      showToast(res.message || 'Location updated!', 'success');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to update location'), 'error');
    }
  };

  const dismissMeeting = async (id: number) => {
    const meeting = meetings.find((m) => m.id === id);
    setActionLoadingIds((prev) => [...prev, id]);

    // Optimistic removal
    setMeetings((prev) => prev.filter((m) => m.id !== id));
    setTotal((count) => Math.max(0, count - 1));
    knownIdsRef.current.delete(id);
    changePendingCount(-1, 'optimistic');

    try {
      const res = await api.dismissMeeting(id);
      changePendingCount(0, 'settled');
      showToast(res.message || `Dismissed: ${meeting?.title || ''}`, 'info');
    } catch (err: any) {
      // Revert if failed
      if (meeting) {
        setMeetings((prev) => [meeting, ...prev]);
        setTotal((count) => count + 1);
        knownIdsRef.current.add(id);
      }
      changePendingCount(1, 'settled');
      showToast(friendlyError(err, 'Failed to dismiss meeting'), 'error');
    } finally {
      setActionLoadingIds((prev) => prev.filter((item) => item !== id));
    }
  };

  const mergeMeeting = async (id: number) => {
    const meeting = meetings.find((m) => m.id === id);
    setActionLoadingIds((prev) => [...prev, id]);
    setMeetings((prev) => prev.filter((m) => m.id !== id));
    setTotal((count) => Math.max(0, count - 1));
    knownIdsRef.current.delete(id);
    changePendingCount(-1, 'optimistic');
    try {
      const res = await api.mergeMeeting(id);
      changePendingCount(0, 'settled');
      showToast(res.message || 'Duplicate sources merged.', 'success');
    } catch (err: any) {
      if (meeting) {
        setMeetings((prev) => [meeting, ...prev]);
        setTotal((count) => count + 1);
        knownIdsRef.current.add(id);
      }
      changePendingCount(1, 'settled');
      showToast(friendlyError(err, 'Failed to merge duplicate'), 'error');
    } finally {
      setActionLoadingIds((prev) => prev.filter((item) => item !== id));
    }
  };

  return {
    meetings,
    loading,
    loadingMore,
    total,
    hasMore: !reachedEnd && meetings.length < total,
    error,
    loadMore,
    retry: () => { api.retryNow(); return fetchInbox(false); },
    actionLoadingIds,
    refetch: () => fetchInbox(false),
    confirmMeeting,
    updateLocation,
    dismissMeeting,
    mergeMeeting,
  };
}

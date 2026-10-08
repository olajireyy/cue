import { friendlyError } from '../services/friendlyError';
import { peekResponse } from '../services/offline';
import { pollWhileVisible } from '../services/polling';
import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../services/api';
import { DashboardStats } from '../types';

export function useDashboardStats(pollInterval = 60000) {
  const [stats, setStats] = useState<DashboardStats | null>(() => peekResponse<DashboardStats>('/api/dashboard/stats/') || null);
  const [loading, setLoading] = useState(() => !peekResponse('/api/dashboard/stats/'));
  const [error, setError] = useState('');
  const isMounted = useRef(true);
  const request = useRef<AbortController | null>(null);
  const hasData = useRef(!!peekResponse('/api/dashboard/stats/'));

  const fetchStats = useCallback(async () => {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 30000);
    try {
      const data = await api.getDashboardStats(controller.signal);
      if (isMounted.current && request.current === controller) {
        setStats(data);
        hasData.current = true;
        setError('');
      }
    } catch (err) {
      if (isMounted.current && request.current === controller) {
        setError(controller.signal.aborted
          ? 'Your dashboard is taking longer than expected. Please try again.'
          : friendlyError(err, 'Unable to load your dashboard. Please try again.'));
      }
    } finally {
      window.clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        if (isMounted.current) setLoading(false);
      }
    }
  }, []);

  const retry = useCallback(() => {
    if (!request.current) {
      api.retryNow();
      if (!hasData.current) setLoading(true);
      void fetchStats();
    }
  }, [fetchStats]);

  useEffect(() => {
    isMounted.current = true;
    fetchStats();
    window.addEventListener('cue:device-alarms-synced', fetchStats);
    window.addEventListener('cue:counts-changed', fetchStats);
    const stopPolling = pollWhileVisible(fetchStats, pollInterval);
    return () => {
      isMounted.current = false;
      request.current?.abort();
      request.current = null;
      stopPolling();
      window.removeEventListener('cue:device-alarms-synced', fetchStats);
      window.removeEventListener('cue:counts-changed', fetchStats);
    };
  }, [fetchStats, pollInterval]);

  return {
    stats,
    loading,
    error,
    refetch: retry,
  };
}

import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../services/api';
import { DashboardStats } from '../types';

export function useDashboardStats(pollInterval = 10000) {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const isMounted = useRef(true);

  const fetchStats = useCallback(async () => {
    try {
      const data = await api.getDashboardStats();
      if (isMounted.current) {
        setStats(data);
        setLoading(false);
      }
    } catch (err) {
      if (isMounted.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    isMounted.current = true;
    fetchStats();
    const interval = setInterval(fetchStats, pollInterval);
    return () => {
      isMounted.current = false;
      clearInterval(interval);
    };
  }, [fetchStats, pollInterval]);

  return {
    stats,
    loading,
    refetch: fetchStats,
  };
}

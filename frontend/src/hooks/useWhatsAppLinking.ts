import { friendlyError } from '../services/friendlyError';
import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../services/api';
import { WhatsAppStatus } from '../types';
import { useToast } from './useToast';
import { pollWhileVisible } from '../services/polling';

type Action = 'qr' | 'pair' | 'restart' | 'disconnect';
const emptyStatus = (detail = ''): WhatsAppStatus => ({
  connected: false, alive: false, has_qr: false, qr_image: null,
  pairing_code: null, daemon_running: false, daemon_status: 'disconnected', status_detail: detail,
});

export function useWhatsAppStatus(pollingInterval = 2000) {
  const [status, setStatus] = useState<WhatsAppStatus>(emptyStatus());
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState<Action | null>(null);
  const [requestMode, setRequestMode] = useState<Action | null>(null);
  const [error, setError] = useState('');
  const mounted = useRef(false);
  const polling = useRef(false);
  const lastPollAt = useRef(0);
  const linking = useRef(false);
  const actionRunning = useRef(false);
  const actionError = useRef('');
  const revision = useRef(0);
  const operation = useRef<{ action: Action; id?: string; started: number } | null>(null);
  const { showToast } = useToast();

  const fetchStatus = useCallback(async () => {
    if (polling.current || actionRunning.current) return;
    polling.current = true;
    lastPollAt.current = Date.now();
    const version = revision.current;
    try {
      const data = await api.getWhatsAppStatus();
      if (!mounted.current || version !== revision.current) return;
      linking.current = !data.connected && Boolean(data.qr_image || data.pairing_code ||
        ['starting', 'connecting', 'syncing_chats', 'restoring_session', 'reconnecting',
          'pairing_requested', 'qr_ready', 'pair_code_ready'].includes(data.daemon_status || ''));
      const active = operation.current;
      if (active?.id && data.request_id !== active.id) {
        setStatus(data);
        setPendingAction(null);
        operation.current = null;
        setError('The linking request changed in another window. Please try again.');
        return;
      }
      setStatus(data);
      if (data.connected) actionError.current = '';
      const failed = ['error', 'pairing_failed', 'unavailable'].includes(data.daemon_status || '');
      setError(failed ? friendlyError(data.status_detail, 'WhatsApp linking failed. Please retry.') : actionError.current);
      if (active) {
        const ready = data.connected ||
          (active.action === 'pair' && !!data.pairing_code) ||
          (['qr', 'restart'].includes(active.action) && !!data.qr_image) ||
          (active.action === 'disconnect' && data.daemon_status === 'disconnected');
        if (ready || failed) {
          setPendingAction(null);
          operation.current = null;
        } else if (Date.now() - active.started > 185000) {
          setStatus(emptyStatus());
          setError(active.action === 'restart'
            ? 'The saved WhatsApp session could not be restored. Disconnect and link WhatsApp again.'
            : 'WhatsApp did not finish linking. Please retry.');
          setPendingAction(null);
          operation.current = null;
        }
      }
    } catch (err) {
      if (mounted.current && version === revision.current) {
        setStatus({ ...emptyStatus(), daemon_status: 'error' });
        setError(friendlyError(err, 'Cue could not connect. Check your connection and retry.'));
        setPendingAction(null);
        operation.current = null;
      }
    } finally {
      polling.current = false;
      if (mounted.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void fetchStatus();
    const stopPolling = pollWhileVisible(() => {
      if (operation.current || linking.current || Date.now() - lastPollAt.current >= 60000) {
        void fetchStatus();
      }
    }, pollingInterval);
    return () => { mounted.current = false; revision.current += 1; stopPolling(); };
  }, [fetchStatus, pollingInterval]);

  const runAction = async (action: Action, phone?: string, countryIso?: string, countryName?: string, dialCode?: string, nationalNumber?: string) => {
    if (actionRunning.current) return false;
    if (action === 'pair' && !/^\+?[1-9]\d{7,14}$/.test((phone || '').replace(/[\s()\-]/g, ''))) {
      setError('Enter a valid phone number with its country code.');
      return false;
    }
    actionRunning.current = true;
    revision.current += 1;
    setActionLoading(true);
    setPendingAction(action);
    setRequestMode(action);
    setError('');
    actionError.current = '';
    setStatus(emptyStatus());
    operation.current = { action, started: Date.now() };
    let successful = false;
    try {
      const result = action === 'pair' ? await api.requestWhatsAppPairCode(phone!, { countryIso, countryName, dialCode, nationalNumber }) :
        action === 'qr' ? await api.connectWhatsApp() :
        action === 'restart' ? await api.restartWhatsApp() : await api.disconnectWhatsApp();
      if (result.success === false) throw new Error(result.message || 'WhatsApp request failed.');
      if (mounted.current) {
        operation.current = { action, id: result.request_id, started: Date.now() };
        if (action === 'disconnect') {
          setStatus(emptyStatus(result.message || 'WhatsApp disconnected.'));
          setPendingAction(null);
          operation.current = null;
          showToast(result.message || 'WhatsApp disconnected.', result.message?.includes('locally') ? 'warning' : 'info');
        }
      }
      successful = true;
    } catch (err) {
      if (mounted.current) {
        actionError.current = friendlyError(err, 'WhatsApp request failed. Please retry.');
        setError(actionError.current);
        setPendingAction(null);
        operation.current = null;
      }
    } finally {
      actionRunning.current = false;
      if (mounted.current) setActionLoading(false);
    }
    if (successful) void fetchStatus();
    return successful;
  };

  return { status, loading, actionLoading, pendingAction, requestMode, error,
    refetch: fetchStatus, connect: () => runAction('qr'), restart: () => runAction('restart'),
    disconnect: () => runAction('disconnect'),
    requestPairCode: (phone: string, countryIso?: string, countryName?: string, dialCode?: string, nationalNumber?: string) =>
      runAction('pair', phone, countryIso, countryName, dialCode, nationalNumber),
  };
}

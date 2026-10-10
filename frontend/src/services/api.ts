import { cachedResponse, saveResponse, reportConnection, clearOffline } from './offline';
import { responseError } from './friendlyError';
import type { DownloadLinks } from './nativeUpdatePolicy';
import {
  DashboardStats,
  Meeting,
  Message,
  Alarm,
  DueAlarm,
  WhatsAppStatus,
  EmailAccount,
  UserPreferences,
  UserProfile,
  GlobalSearchResult,
  ContactAlias,
} from '../types';

let backendRetryAt = 0;
let pushCsrfToken = '';
const apiOrigin = (import.meta.env.VITE_CUE_API_ORIGIN || '').replace(/\/$/, '');
const backendUnavailableMessage = () => navigator.onLine === false
  ? 'No internet connection. Saved information is available; messages and scans will update when you reconnect.'
  : 'Could not connect to Cue. Check your internet connection and try again.';

let connectionProbe: Promise<boolean> | null = null;
export function checkConnection(): Promise<boolean> {
  if (connectionProbe) return connectionProbe;
  connectionProbe = (async () => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 6000);
    try {
      const response = await fetch(`${apiOrigin}/api/health/`, {signal: controller.signal, cache: 'no-store'});
      const ok = response.ok;
      if (ok) backendRetryAt = 0;
      reportConnection(ok);
      return ok;
    } catch { reportConnection(false); return false; }
    finally { clearTimeout(timer); connectionProbe = null; }
  })();
  return connectionProbe;
}

async function request<T>(url: string, options: RequestInit = {}, attempt = 0): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const confirmedOffline = navigator.onLine === false && !(await checkConnection());
  if (confirmedOffline || (method === 'GET' && Date.now() < backendRetryAt)) {
    const cached = method === 'GET' ? cachedResponse(url) : undefined;
    if (cached !== undefined) return cached as T;
    throw new Error(backendUnavailableMessage());
  }
  const defaultHeaders: Record<string, string> = {
    'Accept': 'application/json',
    'X-Requested-With': 'XMLHttpRequest',
  };

  if (options.body && typeof options.body === 'string') {
    defaultHeaders['Content-Type'] = 'application/json';
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  let response: Response;
  try {
    response = await fetch(`${apiOrigin}${url}`, {
      ...options,
      signal: options.signal || controller.signal,
      credentials: 'include',
      headers: { ...defaultHeaders, ...options.headers },
    });
  } catch {
    if (options.signal?.aborted) throw new DOMException('Request cancelled', 'AbortError');
    const reachable = await checkConnection();
    if (reachable && method === 'GET' && attempt === 0) return request<T>(url, options, 1);
    if (!reachable && method === 'GET') backendRetryAt = Date.now() + 10_000;
    const cached = method === 'GET' ? cachedResponse(url) : undefined;
    if (cached !== undefined) return cached as T;
    throw new Error(backendUnavailableMessage());
  } finally {
    if (timeout !== undefined) window.clearTimeout(timeout);
  }

  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    if (!response.ok) {
      throw new Error(responseError(response.status, null));
    }
    throw new Error('Cue could not load this information. Please try again.');
  }

  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401) clearOffline();
    if (response.status === 503 && method === 'GET') backendRetryAt = Date.now() + 30_000;
    throw new Error(responseError(response.status, data.message || data.error));
  }
  backendRetryAt = 0;
  reportConnection(true);
  if (method === 'GET') saveResponse(url, data);
  else if (navigator.userAgent.includes('CueDesktop/') &&
    /^\/(?:api\/(?:inbox\/(?:confirm|dismiss|merge)\/|meeting\/(?:edit|delete|location)\/|alarms\/(?:toggle|cancel-event|dismiss|snooze)\/|history\/\d+\/approve-meeting\/|rules\/|settings\/reset-all\/)|scan\/message\/)/.test(url)) {
    // Refresh the companion only when an edit could change local alarms.
    const desktop = window as Window & { chrome?: { webview?: { postMessage: (message: unknown) => void } } };
    desktop.chrome?.webview?.postMessage({ type: 'cue:sync' });
  }
  return data as T;
}

export const api = {
  async getDownloadLinks(): Promise<DownloadLinks> {
    return request('/api/downloads/');
  },
  retryNow(): void {
    backendRetryAt = 0;
  },
  async getGoogleAuthorization(): Promise<{authorization_url:string}> { return request('/api/email/google/connect/?native=1'); },
  // Auth
  async updateOnboarding(action: 'manual' | 'complete'): Promise<Pick<UserProfile, 'onboarding_completed' | 'onboarding_manual' | 'rules_reviewed'>> {
    return request('/api/onboarding/', { method: 'POST', body: JSON.stringify({ action }) });
  },
  async getMe(): Promise<{ authenticated: boolean; user: UserProfile; preferences: UserPreferences }> {
    return request('/api/auth/me/');
  },
  async login(credentials: { username: string; password: string }): Promise<{ success: boolean; user: UserProfile; message?: string }> {
    pushCsrfToken = '';
    return request('/api/auth/login/', {
      method: 'POST',
      body: JSON.stringify(credentials),
    });
  },
  async register(data: { full_name?: string; username: string; email: string; password: string }): Promise<{ success: boolean; user: UserProfile; message?: string }> {
    pushCsrfToken = '';
    return request('/api/auth/register/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
  async requestPasswordReset(email: string): Promise<{ success: boolean; message: string }> {
    return request('/api/auth/password-reset/', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },
  async verifyPasswordResetToken(uid: string, token: string): Promise<{ valid: boolean; username?: string; error?: string }> {
    return request('/api/auth/password-reset/verify/', {
      method: 'POST',
      body: JSON.stringify({ uid, token }),
    });
  },
  async confirmPasswordReset(payload: { uid: string; token: string; new_password: string }): Promise<{ success: boolean; message: string }> {
    return request('/api/auth/password-reset/confirm/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  async logout(): Promise<{ success: boolean }> {

    let subscription: PushSubscription | null = null;
    try {
      const registration = 'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistration('/') : undefined;
      subscription = await registration?.pushManager?.getSubscription() || null;
    } catch { /* Signing out still works when the browser's push API is unavailable. */ }
    const result = await request<{ success: boolean }>('/api/auth/logout/', {
      method: 'POST', body: JSON.stringify({ push_endpoint: subscription?.endpoint }),
    });
    try { await subscription?.unsubscribe(); } catch { /* The server subscription has been removed. */ }
    localStorage.removeItem('cue_push_enabled');
    pushCsrfToken = '';
    return result;
  },

  // Dashboard Stats
  async getDashboardStats(signal?: AbortSignal): Promise<DashboardStats> {
    return request<DashboardStats>('/api/dashboard/stats/', { signal });
  },
  async getInboxCount(): Promise<{ pending_count: number; needs_review_count: number }> {
    return request('/api/inbox/count/');
  },

  // Inbox
  async getInbox(before?: number, meetingId?: number): Promise<{ meetings: Meeting[]; count: number; has_more: boolean }> {
    return request(meetingId ? `/api/inbox/?meeting_id=${meetingId}` : before ? `/api/inbox/?before=${before}` : '/api/inbox/');
  },
  async confirmMeeting(meetingId: number, location?: string): Promise<{ status: string; message: string; meeting_id: number }> {
    return request<{ status: string; message: string; meeting_id: number }>(`/api/inbox/confirm/${meetingId}/`, {
      method: 'POST',
      body: location !== undefined ? JSON.stringify({ location }) : undefined,
    });
  },
  async updateMeetingLocation(meetingId: number, location: string): Promise<{ success: boolean; meeting_id: number; location: string; message: string }> {
    return request(`/api/meeting/location/${meetingId}/`, {
      method: 'POST',
      body: JSON.stringify({ location }),
    });
  },
  async dismissMeeting(meetingId: number): Promise<{ status: string; message: string; meeting_id: number }> {
    return request<{ status: string; message: string; meeting_id: number }>(`/api/inbox/dismiss/${meetingId}/`, {
      method: 'POST',
    });
  },
  async mergeMeeting(meetingId: number): Promise<{ success: boolean; status: string; message: string; meeting_id: number }> {
    return request(`/api/inbox/merge/${meetingId}/`, { method: 'POST' });
  },

  // Schedule & Upcoming
  async getMeetingDetails(id: number): Promise<Meeting | undefined> {
    try {
      const result = await request<{ meetings: Meeting[] }>(`/api/upcoming/?meeting_id=${id}`);
      return result.meetings[0];
    } catch (error) {
      const saved = ['/api/upcoming/', '/api/upcoming/?section=active', '/api/upcoming/?section=completed']
        .flatMap((url) => (cachedResponse(url) as { meetings: Meeting[] } | undefined)?.meetings || []);
      const meeting = saved.find((item) => item.id === id);
      if (meeting) return meeting;
      throw error;
    }
  },
  async getUpcoming(after?: Pick<Meeting, 'starts_at' | 'id'>, section?: 'active' | 'completed'): Promise<{ meetings: Meeting[]; count: number; has_more: boolean }> {
    const params = new URLSearchParams();
    if (section) params.set('section', section);
    if (after) { params.set('after_start', after.starts_at); params.set('after_id', String(after.id)); }
    const result = await request<{ meetings: Meeting[]; count: number; has_more: boolean }>(`/api/upcoming/${params.size ? '?' + params : ''}`);
    const { pendingDeviceActions } = await import('./nativeAlarms');
    const pending = await pendingDeviceActions();
    return { ...result, meetings: result.meetings.map((meeting) => {
      const action = pending.filter((item) => item.alarm_id === meeting.alarm_id || (item.action === 'cancel_alarm' && item.meeting_id === meeting.id)).at(-1);
      if (!action) return meeting;
      const snoozed = action.action === 'snooze' || action.action === 'auto_snooze';
      return { ...meeting, alarm_status: snoozed ? 'snoozed' as const : action.action === 'missed' ? 'missed' as const : 'dismissed' as const,
        alarm_active: snoozed, remind_at: new Date(action.target_at).toISOString(), remind_at_display: new Date(action.target_at).toLocaleString() };
    }) };

  },
  async editMeeting(meetingId: number, data: {
    title?: string;
    starts_at?: string;
    location?: string;
    alarm_options?: import('../types').AlarmOverrides;
    reminder_minutes?: number;
    use_default_lead?: boolean;
    reminder_uses_default?: boolean;
    reminder_tier?: string;
    custom_advance_interval?: string;
    custom_same_day_interval?: string;
  }): Promise<{ success: boolean; meeting_id: number; message: string }> {
    return request(`/api/meeting/edit/${meetingId}/`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
  async deleteMeeting(meetingId: number): Promise<{ success: boolean; meeting_id: number; message: string }> {
    return request(`/api/meeting/delete/${meetingId}/`, {
      method: 'POST',
    });
  },

  // Alarms
  async getAlarms(): Promise<{ alarms: Alarm[]; count: number }> {
    return request<{ alarms: Alarm[]; count: number }>('/api/alarms/');
  },
  async toggleAlarm(alarmId: number): Promise<{ success: boolean; alarm_id: number; triggered: boolean; message: string }> {
    return request(`/api/alarms/toggle/${alarmId}/`, { method: 'POST' });
  },
  async applyDiscoveryAction(notificationId: number, action: 'approve' | 'dismiss') {
    if (!pushCsrfToken) await api.getPushConfig();
    return request('/api/native/discovery-action/', {method:'POST', headers:{'X-CSRFToken':pushCsrfToken}, body:JSON.stringify({notification_id:notificationId,action})});
  },
  async getDueAlarms(): Promise<{ due_alarms: DueAlarm[]; sound_enabled?: boolean; alarm_sound?: import('../types').SoundName; snooze_minutes?: number; repeat_chime?: boolean; immersive_alarm?: boolean }> {
    return request('/api/alarms/due/');
  },
  async getCustomSounds(): Promise<{sounds:{id:import('../types').SoundName;label:string;duration:number}[]}> { return request('/api/sounds/'); },
  async uploadSound(name:string,audio:string): Promise<{id:import('../types').SoundName;label:string;duration:number}> {
    const config=await this.getPushConfig();
    return request('/api/sounds/',{method:'POST',headers:{'X-CSRFToken':config.csrf_token},body:JSON.stringify({name,audio})});
  },
  async deleteSound(id:string): Promise<{success:boolean}> {
    const config=await this.getPushConfig();
    return request(`/api/sounds/${id.replace('custom_','')}/`,{method:'DELETE',headers:{'X-CSRFToken':config.csrf_token}});
  },
  async cancelEventAlarm(alarmId: number): Promise<{success: boolean}> {
    const config = await this.getPushConfig();
    return request(`/api/alarms/cancel-event/${alarmId}/`, {method:'POST', headers:{'X-CSRFToken':config.csrf_token}});
  },

  async dismissAlarm(alarmId: number): Promise<{ success: boolean; alarm_id: number }> {
    return request(`/api/alarms/dismiss/${alarmId}/`, { method: 'POST' });
  },
  async snoozeAlarm(alarmId: number, minutes?: number): Promise<{ success: boolean; alarm_id: number; snoozed_to: string }> {
    return request(`/api/alarms/snooze/${alarmId}/`, {
      method: 'POST',
      body: JSON.stringify({ minutes }),
    });
  },

  // Web Push
  async testPush(endpoint: string): Promise<{ success: boolean; sent_count: number }> {
    if (!pushCsrfToken) await api.getPushConfig();
    return request('/api/push/test/', { method: 'POST', headers: { 'X-CSRFToken': pushCsrfToken }, body: JSON.stringify({ endpoint }) });
  },
  async getPushConfig(): Promise<{ supported: boolean; public_key: string | null; subscription_count: number; csrf_token: string }> {
    const config = await request<{ supported: boolean; public_key: string | null; subscription_count: number; csrf_token: string }>('/api/push/config/');
    pushCsrfToken = config.csrf_token;
    return config;
  },
  async savePushSubscription(subscription: PushSubscriptionJSON): Promise<{ success: boolean }> {
    if (!pushCsrfToken) await api.getPushConfig();
    return request('/api/push/subscribe/', {
      headers: { 'X-CSRFToken': pushCsrfToken },
      method: 'POST',
      body: JSON.stringify(subscription),
    });
  },
  async removePushSubscription(endpoint: string): Promise<{ success: boolean }> {
    if (!pushCsrfToken) await api.getPushConfig();
    return request('/api/push/unsubscribe/', {
      headers: { 'X-CSRFToken': pushCsrfToken },
      method: 'POST',
      body: JSON.stringify({ endpoint }),
    });
  },
  async registerNativeDevice(platform: 'ios' | 'android', token: string): Promise<void> {
    await request('/api/native/register/', { method: 'POST', body: JSON.stringify({ platform, token }) });
  },
  async applyNativeAlarmAction(action: { alarm_id: number; expected_at: number; target_at: number; action: string }): Promise<{ applied: boolean }> {
    if (!pushCsrfToken) await api.getPushConfig();
    return request('/api/native/alarm-action/', { method: 'POST', headers: { 'X-CSRFToken': pushCsrfToken }, body: JSON.stringify(action) });
  },
  async syncNativeDevice(token: string, scheduled_alarms: Record<string, string>): Promise<void> {
    await request('/api/native/sync/', { method: 'POST', body: JSON.stringify({ token, scheduled_alarms }) });
  },
  async unregisterNativeDevice(token: string): Promise<void> {
    await request('/api/native/unregister/', { method: 'POST', body: JSON.stringify({ token }) });
  },

  // History
  async getHistory(reviewOnly = false, before?: number, messageId?: number): Promise<{ messages: Message[]; count: number; has_more: boolean }> {
    const params = new URLSearchParams();
    if (reviewOnly) params.set('filter', 'review');
    if (messageId) params.set('message_id', String(messageId));
    if (before) params.set('before', String(before));
    const query = params.toString();
    return request(`/api/history/${query ? `?${query}` : ''}`);
  },
  async getReviewProposal(messageId: number): Promise<{ title: string; starts_at: string; location: string }> {
    return request(`/api/history/${messageId}/approve-meeting/`);
  },
  async approveReviewMessage(messageId: number, details: { title: string; starts_at: string; location: string }): Promise<{ success: boolean; meeting_id: number; status: string; message: string }> {
    return request(`/api/history/${messageId}/approve-meeting/`, {
      method: 'POST',
      body: JSON.stringify(details),
    });
  },
  async dismissReviewMessage(messageId: number): Promise<{ success: boolean; message_id: number }> {
    return request(`/api/history/${messageId}/dismiss-review/`, { method: 'POST' });
  },
  async clearHistory(): Promise<{ success: boolean; deleted_count: number; message: string }> {
    return request('/api/history/clear/', { method: 'POST' });
  },
  async deleteMessage(messageId: number): Promise<{ success: boolean; message_id: number; message: string }> {
    return request(`/api/history/delete/${messageId}/`, { method: 'POST' });
  },

  // Rules & Settings
  async getRules(): Promise<UserPreferences> {
    return request<UserPreferences>('/api/rules/');
  },
  async updateRules(prefs: Partial<UserPreferences>): Promise<{ success: boolean; message: string; preferences: UserPreferences }> {
    return request('/api/rules/', {
      method: 'POST',
      body: JSON.stringify(prefs),
    });
  },
  async resetAllData(): Promise<{ success: boolean; deleted_messages: number; deleted_meetings: number; deleted_alarms: number; message: string }> {
    return request('/api/settings/reset-all/', { method: 'POST' });
  },

  // WhatsApp
  async getWhatsAppStatus(): Promise<WhatsAppStatus> {
    return request<WhatsAppStatus>('/api/whatsapp/status/');
  },
  async connectWhatsApp(): Promise<{ status: string; message: string; success?: boolean; request_id?: string }> {
    return request('/api/whatsapp/connect/', { method: 'POST' });
  },
  async restartWhatsApp(): Promise<{ status: string; message: string; success?: boolean; request_id?: string }> {
    return request('/api/whatsapp/restart/', { method: 'POST' });
  },
  async requestWhatsAppPairCode(phoneNumber: string, country: { countryIso?: string; countryName?: string; dialCode?: string; nationalNumber?: string } = {}): Promise<{ status: string; message: string; phone?: string; success?: boolean; request_id?: string }> {
    return request('/api/whatsapp/pair-code/', {
      method: 'POST',
      body: JSON.stringify({ phone_number: phoneNumber, country_iso: country.countryIso, country_name: country.countryName, country_calling_code: country.dialCode, national_number: country.nationalNumber }),
    });
  },
  async disconnectWhatsApp(): Promise<{ status: string; message: string; success?: boolean; request_id?: string }> {
    return request('/api/whatsapp/disconnect/', { method: 'POST' });
  },

  // Email
  async getEmailAccounts(): Promise<{ accounts: EmailAccount[]; count: number }> {
    return request<{ accounts: EmailAccount[]; count: number }>('/api/email/accounts/');
  },
  async authEmail(data: { name?: string; host: string; port?: number; email: string; password: string }): Promise<{ success: boolean; message: string; account?: EmailAccount }> {
    return request('/api/email/auth/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
  async scanEmailNow(): Promise<{ success: boolean; found_count: number; message: string }> {
    return request('/api/email/scan/', { method: 'POST' });
  },
  async deleteEmailAccount(accountId: number): Promise<{ success: boolean; account_id: number; message: string }> {
    return request(`/api/email/accounts/${accountId}/delete/`, { method: 'POST' });
  },

  // Text Ingestion / Direct Scan
  async scanText(text: string, senderName = 'Direct Ingest'): Promise<{ success: boolean; extracted_count: number; meetings: Meeting[]; message?: string }> {
    return request('/scan/message/', {
      method: 'POST',
      body: JSON.stringify({ message_text: text, sender_name: senderName }),
    });
  },

  // Global Unified Search
  async searchGlobal(query: string): Promise<GlobalSearchResult> {
    return request<GlobalSearchResult>(`/api/search/?q=${encodeURIComponent(query)}`);
  },

  // Account Security
  async changePassword(data: { current_password: string; new_password: string }): Promise<{ success: boolean; message: string }> {
    return request<{ success: boolean; message: string }>('/api/auth/change-password/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Contacts & Caller ID (.vcf)
  async getContacts(params?: { q?: string; page?: number; page_size?: number } | string): Promise<{ contacts: ContactAlias[]; total_count: number; page?: number; page_size?: number; total_pages?: number }> {
    const qStr = typeof params === 'string' ? params : params?.q;
    const page = typeof params === 'object' ? params?.page : undefined;
    const pageSize = typeof params === 'object' ? params?.page_size : undefined;
    const query = new URLSearchParams();
    if (qStr) query.set('q', qStr);
    if (page) query.set('page', String(page));
    if (pageSize) query.set('page_size', String(pageSize));
    const qs = query.toString();
    const url = qs ? `/api/contacts/?${qs}` : '/api/contacts/';
    return request<{ contacts: ContactAlias[]; total_count: number; page?: number; page_size?: number; total_pages?: number }>(url);
  },
  async saveContact(data: { display_name: string; phone_number: string }): Promise<{ success: boolean; contact: ContactAlias; total_count?: number }> {
    return request<{ success: boolean; contact: ContactAlias; total_count?: number }>('/api/contacts/save/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
  async importVcf(data: { vcf_content?: string; preview?: boolean; contacts?: Array<{ name: string; phone: string }> }): Promise<{ success: boolean; preview?: boolean; count?: number; contacts?: Array<{ name: string; phone: string }>; imported_count?: number; total_count?: number }> {
    return request('/api/contacts/import-vcf/', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
  async deleteContact(id: number): Promise<{ success: boolean; deleted: boolean }> {
    return request<{ success: boolean; deleted: boolean }>(`/api/contacts/${id}/delete/`, {
      method: 'POST',
    });
  },
};


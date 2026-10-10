export type SoundName = 'morning' | 'crystal' | 'cue' | 'soft' | 'urgent' | 'radar' | 'siren' | 'pulse' | `custom_${string}`;
export type AlarmOverrides = Partial<Pick<UserPreferences, 'sound_enabled' | 'alarm_sound' | 'notification_sound' | 'snooze_minutes' | 'repeat_chime' | 'immersive_alarm' | 'notification_duration_seconds' | 'alarm_duration_seconds' | 'missed_alarm_retries' | 'vibration_enabled'>>;
export type AlarmStatus = 'scheduled' | 'ringing' | 'snoozed' | 'dismissed' | 'missed' | 'delivered' | 'inactive';
export interface KeywordTheme {
  bg: string;
  color: string;
  border: string;
  icon?: string;
}

export interface Meeting {
  alarm_options?: AlarmOverrides;
  effective_alarm_options?: AlarmOverrides;
  is_completed?: boolean;
  remind_at_display?: string;
  id: number;
  title: string;
  starts_at: string;
  starts_at_display: string;
  location?: string;
  source: string;
  sender?: string;
  group?: string;
  channel?: string;
  keyword?: string;
  keyword_theme?: KeywordTheme;
  body_snippet?: string;
  original_message?: string;
  capture_status?: 'full' | 'preview' | 'unverified';
  scanned_at_relative?: string;
  sent_at_time_only?: string;
  sent_at_exact?: string;
  status: 'pending' | 'confirmed' | 'dismissed';
  alarm_id?: number;
  alarm_active?: boolean;
  alarm_status?: AlarmStatus;
  remind_at?: string;
  reminder_minutes?: number;
    use_default_lead?: boolean;
    reminder_uses_default?: boolean;
  reminder_interval_display?: string;
  reminder_tier?: 'standard' | 'intensive' | 'gentle' | 'custom';
  reminder_tier_display?: string;
  reminder_schedule_summary?: string;
  custom_advance_interval?: string;
  custom_same_day_interval?: string;
  is_edited?: boolean;
  original_title?: string;
  original_starts_at?: string;
  original_starts_at_display?: string;
  original_location?: string;
  is_expired?: boolean;
  received_at?: string;
  received_at_display?: string;
  match_status?: 'unique' | 'merged' | 'possible_duplicate' | 'conflict' | 'updated' | 'kept_separate' | 'manual';
  match_confidence?: number;
  source_count?: number;
  source_evidence?: Array<{
    id: number;
    message_id: number;
    decision: string;
    sender: string;
    channel: string;
    body_snippet: string;
    body: string;
    capture_status?: 'full' | 'preview' | 'unverified';
    received_at_display: string;
  }>;
  related_meeting?: {
    id: number;
    title: string;
    starts_at: string;
    starts_at_display: string;
    status: 'pending' | 'confirmed' | 'dismissed';
    location?: string;
    sender?: string;
    group?: string;
    channel?: string;
    original_message?: string;
    capture_status?: 'full' | 'preview' | 'unverified';
    received_at_display?: string;
    is_expired?: boolean;
  } | null;
}

export interface ExtractedMeetingSummary {
  id?: number;
  title: string;
  starts_at_display: string;
  event_status_display?: string;
  keyword_display?: string;
  keyword_theme?: KeywordTheme;
  status?: string;
}

export interface Message {
  id: number;
  sender: string;
  group_name?: string;
  is_group?: boolean;
  source: string;
  channel: string;
  body: string;
  capture_status?: 'full' | 'preview' | 'unverified';
  capture_source?: string;
  capture_checked_at?: string | null;
  received_at: string;
  received_at_display?: string;
  received_at_time_only?: string;
  received_at_relative?: string;
  has_meeting?: boolean;
  meeting_title?: string;
  meeting_time?: string;
  extracted_meetings?: ExtractedMeetingSummary[];
  review_details?: {
    reason: string;
    clues: string[];
    blocker: string;
    basis?: 'at_scan' | 'current_rules';
    version?: number;
  };
}

export interface Alarm {
  source_caption?: string;
  source_excerpt?: string;
  kind?: "alarm" | "reminder" | "heads_up";
  event_at?: number;
  event_countdown?: string;
  alarm_options?: AlarmOverrides;
  effective_alarm_options?: AlarmOverrides;
  alarm_status?: AlarmStatus;
  automatic_snooze_count?: number;
  meeting_status?: 'pending' | 'confirmed' | 'dismissed';
  id: number;
  meeting_id?: number;
  title: string;
  starts_at: string;
  starts_at_display: string;
  location: string;
  remind_at: string;
  remind_at_utc?: string | null;
  remind_at_display: string;
  triggered: boolean;
  reminder_minutes: number;
  source?: string;
  channel?: string;
  keyword_theme?: KeywordTheme;
}

export interface DueAlarm {
  source_caption?: string;
  source_excerpt?: string;
  kind?: "alarm" | "reminder" | "heads_up";
  event_at?: number;
  event_countdown?: string;
  alarm_options?: AlarmOverrides;
  effective_alarm_options?: AlarmOverrides;
  remind_at_utc?: string;
  automatic_snooze_count?: number;
  alarm_id: number;
  meeting_id: number;
  title: string;
  starts_at_display: string;
  location: string;
  remind_at: string;
  is_preview?: boolean;
}

export interface WhatsAppStatus {
  request_id?: string | null;
  linking_mode?: 'qr' | 'pair' | 'restart' | 'disconnect' | null;
  connected: boolean;
  alive: boolean;
  has_saved?: boolean;
  has_qr: boolean;
  qr_image: string | null;
  pairing_code: string | null;
  daemon_running?: boolean;
  daemon_status?: string;
  status?: string;
  status_detail?: string;
  heartbeat_age?: number | null;
}

export interface EmailAccount {
  id: number;
  name: string;
  email: string;
  host: string;
  port: number;
  auth_type?: 'imap' | 'google';
  is_active: boolean;
  last_scanned_at?: string | null;
  last_scanned_display?: string | null;
  created_at?: string;
}

export interface UserPreferences {
  trigger_keywords: string;
  ignore_keywords: string;
  reminder_minutes_before: number;
  default_reminder_tier?: 'standard' | 'intensive' | 'gentle' | 'custom';
  default_custom_advance?: string;
  default_custom_same_day?: string;
  auto_alarm: boolean;
  sound_enabled: boolean;
  alarm_sound?: SoundName;
  notice_repeat?: 'off' | 'auto' | '30m' | '1h' | '6h' | '12h' | '1d' | '7d';
  notification_sound?: SoundName;
  snooze_minutes?: number;
  repeat_chime?: boolean;
  immersive_alarm?: boolean;
  notification_duration_seconds?: number;
  alarm_duration_seconds?: number;
  missed_alarm_retries?: number;
  vibration_enabled?: boolean;
}

export interface UserProfile {
  onboarding_completed?: boolean;
  onboarding_manual?: boolean;
  rules_reviewed?: boolean;
  id?: number | null;
  username: string;
  email: string;
  display_name: string;
  initials: string;
}

export interface TimelineItem {
  alarm_status?: string;
  remind_at?: string | null;
  id: number;
  title: string;
  time_str: string;
  starts_at?: string;
  starts_at_display?: string;
  location: string;
  category: string;
  countdown_badge?: string | null;
  status: string;
  sender?: string;
  group?: string;
  channel?: string;
  keyword_theme?: KeywordTheme;
}

export interface RecentDetection {
  id: number;
  title: string;
  keyword_display: string;
  keyword_theme?: KeywordTheme;
  sender_display?: string;
  group_display?: string;
  source: string;
  source_label: string;
  starts_at_display: string;
  status: string;
  location: string;
  review_label: string;
}

export interface NeedsReviewMessage {
  id: number;
  sender: string;
  channel: string;
  body: string;
  capture_status?: 'full' | 'preview' | 'unverified';
  capture_source?: string;
  capture_checked_at?: string | null;
  received_at_relative: string;
}

export interface RecentActivity {
  id: string | number;
  text: string;
  source: string;
  time: string;
  exact_time?: string;
  is_alarm?: boolean;
}

export interface CategoryBreakdown {
  meetings: number;
  classes: number;
  interviews: number;
  others: number;
  pct_meetings: number;
  pct_classes: number;
  pct_interviews: number;
  pct_others: number;
}

export interface AccuracyStats {
  rate: number | null;
  display: string;
  sublabel: string;
  accepted: number;
  corrected: number;
  rejected: number;
  pending: number;
  total_reviewed: number;
  is_measured: boolean;
}

export interface DashboardStats {
  total_scanned: number;
  pending_count: number;
  upcoming_count: number;
  active_alarms_count: number;
  active_events_count?: number;
  needs_review_count?: number;
  needs_review_messages?: NeedsReviewMessage[];
  email_connected?: boolean;
  whatsapp: WhatsAppStatus;
  accuracy?: AccuracyStats;
  today_timeline?: TimelineItem[];
  recent_detections?: RecentDetection[];
  recent_activity?: RecentActivity[];
  categories?: CategoryBreakdown;
  user?: UserProfile;
}

export interface Toast {
  id: string;
  message: string;
  type: 'success' | 'error' | 'info' | 'warning';
}

export interface GlobalSearchResult {
  query: string;
  total_count: number;
  meetings: Array<{
    id: number;
    title: string;
    starts_at?: string;
    starts_at_display?: string;
    location?: string;
    source?: string;
    channel?: string;
    sender?: string;
    group?: string;
    status: string;
    alarm_active?: boolean;
  alarm_status?: AlarmStatus;
    reminder_tier_display?: string;
  }>;
  inbox: Array<{
    id: number;
    title: string;
    starts_at_display?: string;
    location?: string;
    channel?: string;
    sender?: string;
    status: string;
    received_at?: string;
  }>;
  logs: Array<{
    id: number;
    sender?: string;
    group_name?: string;
    channel?: string;
    body_snippet: string;
    received_at_display?: string;
    scanned_at_relative?: string;
  }>;
}

export interface ContactAlias {
  id: number;
  phone_number: string;
  display_name: string;
  source: string;
  created_at: string;
}



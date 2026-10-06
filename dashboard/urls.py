from django.urls import path
from dashboard import views

urlpatterns = [
    # Auth endpoints
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('api/auth/me/', views.api_auth_me, name='api_auth_me'),
    path('api/onboarding/', views.api_onboarding, name='api_onboarding'),
    path('api/auth/login/', views.login_view, name='api_auth_login'),
    path('api/auth/register/', views.register_view, name='api_auth_register'),
    path('api/auth/logout/', views.logout_view, name='api_auth_logout'),

    # Main dashboard pages
    path('', views.dashboard_view, name='dashboard'),
    path('inbox/', views.inbox_view, name='inbox'),
    path('upcoming/', views.upcoming_view, name='upcoming'),
    path('alarms/', views.alarms_view, name='alarms'),
    path('history/', views.history_view, name='history'),
    path('rules/', views.rules_view, name='rules'),
    path('integrations/', views.integrations_view, name='integrations'),
    path('settings/', views.settings_view, name='settings'),
    path('meetings/', views.upcoming_view, name='meetings'),
    path('whatsapp/', views.integrations_view, name='whatsapp'),

    # Action & Ingestion endpoints
    path('confirm/<int:meeting_id>/', views.confirm_view, name='confirm'),
    path('dismiss/<int:meeting_id>/', views.dismiss_view, name='dismiss'),
    path('api/inbox/confirm/<int:meeting_id>/', views.confirm_view, name='api_confirm'),
    path('api/inbox/dismiss/<int:meeting_id>/', views.dismiss_view, name='api_dismiss'),
    path('api/inbox/merge/<int:meeting_id>/', views.merge_meeting_view, name='api_merge_meeting'),
    path('scan/message/', views.quick_scan_message_view, name='quick_scan_message'),
    path('history/clear/', views.clear_history_view, name='clear_history'),
    path('history/delete/<int:message_id>/', views.delete_message_view, name='delete_message'),
    path('settings/reset-all/', views.reset_all_data_view, name='reset_all_data'),
    path('api/history/clear/', views.clear_history_view, name='api_clear_history'),
    path('api/history/delete/<int:message_id>/', views.delete_message_view, name='api_delete_message'),
    path('api/settings/reset-all/', views.reset_all_data_view, name='api_reset_all_data'),

    # WhatsApp endpoints
    path('whatsapp/connect/', views.whatsapp_connect_view, name='whatsapp_connect'),
    path('whatsapp/restart/', views.whatsapp_restart_view, name='whatsapp_restart'),
    path('whatsapp/pair-code/', views.whatsapp_pair_code_view, name='whatsapp_pair_code'),
    path('whatsapp/disconnect/', views.whatsapp_disconnect_view, name='whatsapp_disconnect'),
    path('api/whatsapp/status/', views.whatsapp_status_api, name='whatsapp_status_api'),
    path('api/whatsapp/connect/', views.whatsapp_connect_view, name='api_whatsapp_connect'),
    path('api/whatsapp/restart/', views.whatsapp_restart_view, name='api_whatsapp_restart'),
    path('api/whatsapp/pair-code/', views.whatsapp_pair_code_view, name='api_whatsapp_pair_code'),
    path('api/whatsapp/disconnect/', views.whatsapp_disconnect_view, name='api_whatsapp_disconnect'),

    # Email endpoints
    path('email/scan/', views.email_scan_now_view, name='email_scan_now'),
    path('email/auth/', views.email_auth_view, name='email_auth'),
    path('api/email/scan/', views.email_scan_now_view, name='api_email_scan'),
    path('api/email/auth/', views.email_auth_view, name='api_email_auth'),
    path('api/email/google/connect/', views.google_email_connect_view, name='api_google_email_connect'),
    path('api/email/google/callback/', views.google_email_callback_view, name='api_google_email_callback'),
    path('api/email/accounts/', views.api_email_accounts_list, name='api_email_accounts_list'),
    path('api/email/accounts/<int:account_id>/delete/', views.api_email_account_delete, name='api_email_account_delete'),

    # Live In-Browser Alarms APIs
    path('api/alarms/', views.api_alarms_list, name='api_alarms_list'),
    path('api/alarms/toggle/<int:alarm_id>/', views.api_alarm_toggle, name='api_alarm_toggle'),
    path('api/alarms/due/', views.alarms_due_api, name='alarms_due_api'),
    path('api/alarms/dismiss/<int:alarm_id>/', views.alarm_dismiss_api, name='alarm_dismiss_api'),
    path('api/alarms/snooze/<int:alarm_id>/', views.alarm_snooze_api, name='alarm_snooze_api'),
    path('api/push/config/', views.push_config_api, name='push_config_api'),
    path('api/push/subscribe/', views.push_subscribe_api, name='push_subscribe_api'),
    path('api/push/unsubscribe/', views.push_unsubscribe_api, name='push_unsubscribe_api'),
    path('api/push/test/', views.push_test_api, name='push_test_api'),
    path('api/native/register/', views.native_device_register_api, name='native_device_register_api'),
    path('api/native/sync/', views.native_device_sync_api, name='native_device_sync_api'),
    path('api/native/alarm-action/', views.native_alarm_action_api, name='native_alarm_action_api'),
    path('api/native/alarm-state/', views.native_alarm_state_api),
    path('api/native/unregister/', views.native_device_unregister_api, name='native_device_unregister_api'),

    # Rules & Mobile App & Web REST APIs
    path('api/rules/', views.api_rules_view, name='api_rules'),
    path('api/inbox/count/', views.inbox_count_api, name='api_inbox_count'),
    path('api/dashboard/stats/', views.dashboard_stats_api, name='api_dashboard_stats'),
    path('api/inbox/', views.inbox_list_api, name='api_inbox_list'),
    path('schedule/', views.upcoming_view, name='schedule'),
    path('logs/', views.history_view, name='logs'),
    path('api/upcoming/', views.upcoming_list_api, name='api_upcoming_list'),
    path('api/history/', views.history_list_api, name='api_history_list'),
    path('api/history/<int:message_id>/approve-meeting/', views.api_history_approve_meeting, name='api_history_approve_meeting'),
    path('api/history/<int:message_id>/dismiss-review/', views.api_dismiss_review_message, name='api_dismiss_review_message'),
    path('api/meeting/location/<int:meeting_id>/', views.api_meeting_update_location, name='api_meeting_update_location'),
    path('api/meeting/edit/<int:meeting_id>/', views.api_meeting_edit, name='api_meeting_edit'),
    path('api/meeting/delete/<int:meeting_id>/', views.api_meeting_delete, name='api_meeting_delete'),
    path('api/scan/text/', views.api_scan_text, name='api_scan_text'),
    path('api/search/', views.api_global_search, name='api_global_search'),
]

from django.http import JsonResponse


class DashboardAccessMiddleware:
    """Apply the same access rules to SPA endpoints and their legacy aliases."""

    public_views = {
        'login_view', 'register_view', 'api_auth_me', 'api_auth_csrf',
        'api_downloads', 'google_email_callback_view',
        'api_password_reset_request', 'api_password_reset_verify', 'api_password_reset_confirm',
        'api_password_reset_status',
    }
    post_views = {
        'logout_view', 'confirm_view', 'dismiss_view', 'clear_history_view',
        'reset_all_data_view', 'delete_message_view', 'quick_scan_message_view',
        'whatsapp_restart_view', 'whatsapp_connect_view', 'whatsapp_pair_code_view',
        'whatsapp_disconnect_view', 'email_auth_view', 'email_scan_now_view',
        'api_email_account_delete', 'alarm_dismiss_api', 'alarm_snooze_api',
        'api_alarm_toggle', 'api_meeting_edit', 'api_meeting_delete',
        'api_meeting_update_location', 'api_scan_text', 'push_subscribe_api',
        'push_unsubscribe_api', 'push_test_api', 'native_device_register_api',
        'native_device_sync_api', 'native_device_unregister_api',
        'api_password_reset_request', 'api_password_reset_verify', 'api_password_reset_confirm',
        'api_change_password', 'api_contact_create_or_update', 'api_contacts_import_vcf', 'api_contact_delete',
    }


    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if view_func.__module__ != 'dashboard.views':
            return None
        name = view_func.__name__
        if name not in self.public_views and not request.user.is_authenticated:
            return JsonResponse({'error': 'Please sign in to continue.'}, status=401)
        if name in self.post_views and request.method != 'POST':
            response = JsonResponse({'error': 'Use POST for this action.'}, status=405)
            response['Allow'] = 'POST'
            return response
        return None

"""Compatibility imports for the per-user WhatsApp controller."""
from dashboard.whatsapp_linking import (
    session_path, has_saved_whatsapp_session, get_whatsapp_status, link_session,
)

def _get_session_dir(user_id=None):
    return str(session_path(user_id))

def is_whatsapp_daemon_alive(user_id=None):
    return get_whatsapp_status(user_id)['alive']

def ensure_whatsapp_daemon_running(user_id=None, headless=True):
    if not is_whatsapp_daemon_alive(user_id):
        link_session(user_id, 'qr')
    return True

def stop_whatsapp_daemon(user_id=None):
    return link_session(user_id, 'disconnect')

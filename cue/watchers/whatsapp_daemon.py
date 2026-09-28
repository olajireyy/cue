"""
whatsapp_daemon.py - Fully autonomous in-app WhatsApp Web background worker.
Focuses strictly on INCOMING messages moving forward (no historical sync lag),
and extracts the sender/contact name with every message and meeting.

Features:
1. Live QR Code screenshot saved to 'whatsapp_session/qr_code.png'.
2. Auto-clicks reload button if QR expires to keep code live.
3. Supports instant phone pairing code requests.
4. Skips historical chat sync — initializes baseline seen messages and listens forward.
5. Captures exact sender name from chat headers, contact rows, and group author badges.
6. Real-time NLP meeting extraction and auto-alarm scheduling with sender attribution.
"""

import os
import sys
import re
import time
import json
import hashlib
import subprocess
import traceback
import qrcode
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Playwright invokes exposed callbacks on its event-loop thread. Django's
# sync ORM is safe here because callbacks are serialized by this sync worker.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cue_web.settings')
import django
django.setup()
from dashboard.services import (ingest_whatsapp_message, mark_whatsapp_capture_checked,
                                sanitize_whatsapp_capture, strip_whatsapp_trailing_author)
from cue.watchers.whatsapp_pairing import extract_pairing_code, sanitize_provider_error

if len(sys.argv) != 2 or not sys.argv[1].isdigit() or int(sys.argv[1]) < 1:
    raise SystemExit('Usage: whatsapp_daemon.py <user_id>')
USER_ID = int(sys.argv[1])
from dashboard.whatsapp_linking import session_path, write_json, read_json, write_process_record
from dashboard.worker_lock import worker_lock
from dashboard.whatsapp_runtime import browser_slot, browser_unavailable_reason
from pathlib import Path

SESSION_DIR = str(session_path(USER_ID))
USER_DATA_DIR = os.path.join(SESSION_DIR, "user_data")
QR_PATH = os.path.join(SESSION_DIR, "qr_code.png")
PAIR_CODE_PATH = os.path.join(SESSION_DIR, "pair_code.txt")
CONNECTED_FLAG = os.path.join(SESSION_DIR, "connected.flag")
PHONE_REQUEST_FILE = os.path.join(SESSION_DIR, "phone_request.txt")
STATUS_FILE = os.path.join(SESSION_DIR, "status.json")
HEARTBEAT_FILE = os.path.join(SESSION_DIR, "heartbeat.txt")
_LAST_QR_PAYLOAD = None


def has_saved_session(user_data_dir: str) -> bool:
    """Check if session directory contains an active authenticated session flag."""
    for s_dir in [SESSION_DIR]:
        if os.path.exists(os.path.join(s_dir, "connected.flag")):
            return True
    return False



def write_heartbeat():
    """Write current timestamp to heartbeat files so dashboard knows daemon is actively running."""
    now_ts = time.time()
    for s_dir in [SESSION_DIR]:
        try:
            os.makedirs(s_dir, exist_ok=True)
            with open(os.path.join(s_dir, "heartbeat.txt"), "w") as f:
                f.write(str(now_ts))
        except Exception:
            pass


def update_status(status: str, detail: str = ""):
    operation = read_json(Path(SESSION_DIR) / 'operation.json')
    previous = read_json(Path(STATUS_FILE))
    if (operation.get('mode') == 'pair' and previous.get('status') in ('pairing_failed', 'pair_code_ready')
            and status in ('qr_ready', 'initializing', 'waiting', 'navigating')):
        write_heartbeat()
        return
    write_json(Path(STATUS_FILE), {
        'status': status, 'detail': detail, 'timestamp': time.time(),
        'updated_at': datetime.now().isoformat(),
    })
    write_heartbeat()


def save_live_qr(page, qr_canvas) -> bool:
    """Persist the current WhatsApp QR without relying on a canvas screenshot."""
    global _LAST_QR_PAYLOAD
    temporary = QR_PATH + ".tmp"
    try:
        container = page.locator(
            '[data-testid="link-device-qr-code"][data-ref], div[data-ref]:has(canvas[aria-label*="QR code" i])'
        )
        payload = container.first.get_attribute('data-ref') if container.count() else None
        if payload:
            if payload == _LAST_QR_PAYLOAD and Path(QR_PATH).exists():
                Path(QR_PATH).touch()
                return True
            image = qrcode.make(payload)
            image.save(temporary, format='PNG')
        else:
            qr_canvas.first.screenshot(path=temporary, type='png')
        os.replace(temporary, QR_PATH)
        _LAST_QR_PAYLOAD = payload
        print("[WHATSAPP DAEMON] Live QR code ready.", flush=True)
        return True
    except Exception as exc:
        try:
            Path(temporary).unlink(missing_ok=True)
        except OSError:
            pass
        print(f"[WHATSAPP DAEMON] Could not save QR code: {type(exc).__name__}: {exc}", flush=True)
        return False


def click_first_with_dom(locator) -> bool:
    """Click a WhatsApp control without depending on Playwright viewport geometry."""
    try:
        count = locator.count()
    except Exception:
        return False
    for index in range(min(count, 10)):
        candidate = locator.nth(index)
        try:
            if candidate.is_visible():
                candidate.evaluate("element => element.click()")
                return True
        except Exception:
            continue
    if count:
        try:
            locator.first.evaluate("element => element.click()")
            return True
        except Exception:
            pass
    return False


def logout_whatsapp_web(page) -> bool:
    """Revoke the current WhatsApp Web linked-device session through its UI."""
    update_status("disconnecting", "Logging out from WhatsApp Web…")
    menu = page.locator(
        'button[aria-label="Menu"], [role="button"][aria-label="Menu"], '
        '[data-testid="menu"], button[title="Menu"], [data-icon="menu"]'
    )
    if not click_first_with_dom(menu):
        return False
    time.sleep(0.7)

    logout_item = page.locator(
        '[role="menuitem"]:has-text("Log out"), [role="button"]:has-text("Log out"), '
        'button:has-text("Log out"), li:has-text("Log out"), span:has-text("Log out")'
    )
    if not click_first_with_dom(logout_item):
        return False
    time.sleep(0.7)

    confirm = page.locator(
        '[data-testid="popup-controls-ok"]:has-text("Log out"), '
        'div[role="dialog"] button:has-text("Log out"), '
        'div[role="dialog"] [role="button"]:has-text("Log out")'
    )
    if confirm.count() > 0:
        click_first_with_dom(confirm)

    landing = page.locator(
        '[data-testid="qrcode"], [data-testid="link-device-qr-code"], '
        'div:has-text("To use WhatsApp on your computer"), '
        'span:has-text("Link with phone number")'
    )
    for _ in range(24):
        try:
            if landing.count() > 0:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def select_pairing_country(page, country_name: str, calling_code: str) -> bool:
    """Select the country in WhatsApp's phone-link form before filling the number."""
    # WhatsApp renders the calling code separately from the input. If it is
    # already correct (often inferred from locale), do not reopen the picker.
    prefix = page.get_by_text(f'+{calling_code}', exact=True)
    try:
        if prefix.count() > 0 and prefix.first.is_visible():
            return True
    except Exception:
        pass

    controls = page.locator(
        '[data-testid="phone-number-country-selector"], '
        '[data-testid*="country-selector"], [data-testid*="country_select"], '
        '[role="combobox"], button[aria-label*="country" i], '
        '[role="button"][aria-label*="country" i]'
    )
    if not click_first_with_dom(controls):
        return False
    time.sleep(0.5)
    search = page.locator(
        'input[placeholder*="Search" i], input[aria-label*="Search" i], '
        'input[placeholder*="country" i], '
        '[role="textbox"][contenteditable="true"]'
    )
    if search.count() > 0:
        try:
            search.first.fill(country_name)
            time.sleep(0.35)
        except Exception:
            pass
    # Keep the match inside the open list. An unscoped text match can click the
    # selector behind the overlay and close it without choosing the country.
    option_selector = (
        '[role="listbox"] [role="button"], [role="listbox"] button, '
        '[role="listbox"] [aria-label^="Selected country:"]'
    )
    options = page.locator(option_selector).filter(has_text=country_name)
    if not click_first_with_dom(options):
        options = page.locator(option_selector).filter(has_text=f'+{calling_code}')
        if not click_first_with_dom(options):
            return False

    time.sleep(0.35)
    prefix = page.get_by_text(f'+{calling_code}', exact=True)
    try:
        return prefix.count() > 0 and prefix.first.is_visible()
    except Exception:
        return False


def _hash_msg(sender: str, text: str) -> str:
    """Create a unique hash for a sender + message combination."""
    return hashlib.md5(f"{sender}:{text}".encode('utf-8')).hexdigest()


def chromium_user_agent(executable_path: str = '') -> str:
    """Use the installed Chromium version without its automation-only Headless token."""
    version = '154.0.0.0'
    if executable_path:
        try:
            output = subprocess.check_output(
                [executable_path, '--version'], stderr=subprocess.DEVNULL,
                text=True, timeout=5,
            )
            candidates = re.findall(r'\b\d{3}\.\d+\.\d+\.\d+\b', output)
            if candidates:
                version = candidates[-1]
        except (OSError, subprocess.SubprocessError):
            pass
    return (f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            f'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36')


def _run_single_session():
    os.makedirs(SESSION_DIR, exist_ok=True)
    # Read startup state before Playwright starts its event loop. Django's
    # synchronous ORM rejects queries on that thread once Playwright is live.
    from dashboard.models import Message as SavedMessage
    saved_partial_candidates = [
        {'id': item.id, 'contact': item.group_name or item.sender,
         'sender': item.sender, 'group': item.group_name or '', 'preview': item.body,
         'timestamp': item.received_at_dt.strftime('%I:%M %p, %d/%m/%Y') if item.received_at_dt else ''}
        for item in SavedMessage.objects.filter(
            user_id=USER_ID, source__startswith='whatsapp',
            capture_status='preview',
        ).order_by('-id')[:100]
    ]
    from dashboard.whatsapp_session_store import BrowserProfileBackup, restore_profile
    restored_profile = restore_profile(USER_ID, USER_DATA_DIR)
    if restored_profile:
        update_status("restoring_session", "Restoring encrypted WhatsApp session backup…")
    # Clean lock files to avoid Chromium lock crashes
    lock_names = ["SingletonLock", "SingletonCookie", "SingletonSocket", "lockfile"]
    for lock_name in lock_names:
        lp = os.path.join(USER_DATA_DIR, lock_name)
        if os.path.exists(lp):
            try:
                os.remove(lp)
            except Exception:
                pass
    # Also clean Default/ subdirectory lock files
    default_dir = os.path.join(USER_DATA_DIR, "Default")
    if os.path.exists(default_dir):
        for lock_name in ["LOCK", "lockfile"]:
            lp = os.path.join(default_dir, lock_name)
            if os.path.exists(lp):
                try:
                    os.remove(lp)
                except Exception:
                    pass

    from playwright.sync_api import sync_playwright
    import shutil

    print(f"[WHATSAPP DAEMON] Starting headless 24/7 engine for User {USER_ID or 'default'}...", flush=True)
    update_status("initializing", "Starting browser engine...")

    # Launch browser with retry — if profile is corrupted, clean and retry
    browser = None
    page = None
    pw_context = None

    for attempt in range(2):
        try:
            if attempt > 0:
                print("[WHATSAPP DAEMON] Cleaning corrupted browser locks for retry...", flush=True)
                update_status("retrying", "Retrying browser startup...")
                time.sleep(2)

            pw_context = sync_playwright().start()
            launch_options = {}
            chromium_path = os.getenv('CUE_CHROMIUM_PATH', '').strip()
            if chromium_path:
                launch_options['executable_path'] = chromium_path
            browser = pw_context.chromium.launch_persistent_context(
                user_data_dir=USER_DATA_DIR,
                headless=True,
                user_agent=chromium_user_agent(chromium_path),
                viewport={"width": 1024, "height": 700},
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--disable-sync",
                    "--disable-translate",
                    "--disable-component-update",
                    "--disable-crash-reporter",
                    "--disable-breakpad",
                    "--disable-default-apps",
                    "--disable-domain-reliability",
                    "--disable-notifications",
                    "--disable-print-preview",
                    "--disable-speech-api",
                    "--disable-software-rasterizer",
                    "--disk-cache-size=1048576",
                    "--media-cache-size=1048576",
                    "--renderer-process-limit=1",
                    "--disable-background-timer-throttling",
                    "--disable-backgrounding-occluded-windows",
                    "--disable-renderer-backgrounding",
                    "--disable-features=BackForwardCache,CalculateNativeWinOcclusion,InterestFeedContentSuggestions,IntensiveWakeUpThrottling,MediaRouter,OptimizationHints,Translate,ThrottleDisplayableJavascript",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-infobars",
                    "--disable-session-crashed-bubble"
                ],
                **launch_options,
            )
            page = browser.pages[0] if browser.pages else browser.new_page()

            page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                window.navigator.chrome = { runtime: {} };
                Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
                Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });

                // Lock Page Visibility state to 'visible' so WhatsApp Web NEVER enters background sleep/standby mode
                Object.defineProperty(document, 'visibilityState', { get: () => 'visible' });
                Object.defineProperty(document, 'hidden', { get: () => false });
                window.addEventListener('visibilitychange', (e) => { e.stopImmediatePropagation(); }, true);
                document.addEventListener('visibilitychange', (e) => { e.stopImmediatePropagation(); }, true);

                // Anti-idle heartbeat inside browser context: keeps WebSocket ping alive so phone shows 'Active now'
                setInterval(() => {
                    try {
                        window.dispatchEvent(new Event('focus'));
                        document.dispatchEvent(new Event('focus'));
                        const pane = document.querySelector('#pane-side');
                        if (pane) {
                            pane.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: 50, clientY: 50 }));
                        }
                    } catch(e) {}
                }, 12000);
            """)

            update_status("navigating", "Connecting to WhatsApp Web...")
            page.goto("https://web.whatsapp.com/", wait_until="domcontentloaded", timeout=60000)
            print(f"[WHATSAPP DAEMON] WhatsApp page loaded (attempt {attempt + 1}); waiting for QR or authenticated chats.", flush=True)
            break  # Success — exit retry loop

        except Exception as e:
            print(f"[WHATSAPP DAEMON] Attempt {attempt + 1} failed: {e}", flush=True)
            # Clean up the failed browser
            try:
                if browser:
                    browser.close()
            except Exception:
                pass
            try:
                if pw_context:
                    pw_context.stop()
            except Exception:
                pass
            browser = None
            page = None
            pw_context = None

            if attempt == 0:
                time.sleep(2)
            else:
                print("[WHATSAPP DAEMON] All attempts failed. Exiting.", flush=True)
                update_status("error", f"Could not start browser: {e}")
                return

    if not browser or not page:
        update_status("error", "Browser failed to start")
        return

    # Record daemon PID so dashboard process manager can terminate cleanly
    for s_dir in [SESSION_DIR]:
        try:
            os.makedirs(s_dir, exist_ok=True)
            write_process_record(Path(s_dir) / 'daemon.pid')
        except Exception:
            pass

    logged_in = False
    recent_msg_events = {}  # (sender, text) -> float timestamp
    last_contact_previews = {}
    pending_full_chats = {}
    pending_retry_at = {}
    for candidate in saved_partial_candidates:
        if candidate['contact']:
            pending_full_chats.setdefault(candidate['contact'], candidate)
    preview_baseline_complete = False
    observer_attached = False


    def is_system_or_info_message(text: str) -> bool:
        if not text:
            return True
        t = text.strip().lower()
        system_phrases = [
            "end-to-end encrypted",
            "messages and calls are end-to-end",
            "whatsapp group invite",
            "group invite",
            "joined using this group",
            "added you to",
            "created group",
            "changed the subject",
            "changed this group",
            "security code changed",
            "waiting for this message",
            "this message was deleted",
            "you deleted this message",
            "missed voice call",
            "missed video call",
            "click to learn more",
            "tap to add to contacts",
            "block contact",
            " is typing",
            "typing…",
            "typing�",
            " is recording audio"
        ]
        return any(p in t for p in system_phrases)

    def clean_message_body_and_author(raw_text: str, sender: str = "", grp_name: str = "") -> tuple:
        import re
        t = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0\u00a0]', ' ', raw_text).strip()

        # 1. Strip generic leading author handle with colon (e.g. 'Mariam\n: \n', 'Mariam : ', '~okcoder:\n')
        m_lead = re.match(r'^(?:~?\s*([A-Za-z0-9_\-\. ]{2,30})[\s\n]*:[\s\n]*)+', t)
        detected_author = m_lead.group(1).strip() if m_lead else ''
        if m_lead:
            t = t[m_lead.end():].strip()

        if sender and sender != grp_name and not detected_author:
            detected_author = sender

        # 2. Strip trailing author handle placed at end of WhatsApp Web preview spans (e.g. 'class tomorrow by 5  Mariam')
        trailing_handle = re.search(r'[\s\n]+~([A-Za-z][A-Za-z0-9_\-\.]{1,25})$', t)
        if trailing_handle and not detected_author:
            detected_author = trailing_handle.group(1)
        t = strip_whatsapp_trailing_author(t, sender, detected_author)

        names = []
        if detected_author:
            names.extend([detected_author, detected_author.split()[0]])
        for s in [sender, grp_name]:
            if s:
                s_clean = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0\u00a0]', ' ', s).strip()
                if s_clean and len(s_clean) >= 2:
                    names.append(s_clean)
                    names.append(s_clean.split()[0])
        for n in set(names):
            if len(n) >= 2 and n.lower() not in ('group', 'chat', 'direct'):
                esc = re.escape(n)
                t = re.sub(rf'^(?:~?\s*{esc}\s*[:\-\n]+\s*)+', '', t, flags=re.IGNORECASE).strip()
                t = re.sub(rf'(?:[\s\n]+~?\s*{esc}\s*)+$', '', t, flags=re.IGNORECASE).strip()
        t = re.sub(r'^[:\-\s\n]+', '', t).strip()
        return t, detected_author

    def parse_whatsapp_timestamp(raw_ts: str, reference_date=None) -> datetime:
        if not raw_ts:
            return datetime.now()
        if reference_date is None:
            reference_date = datetime.now()
            
        s = raw_ts.strip().strip('[]()')
        
        # Format 1: data-pre-plain-text e.g. "04:08 PM, 20/08/2026" or "16:08, 20/08/2026" or "4:08 pm, 8/20/2026"
        m_pre = re.search(r'(\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?),\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})', s, re.I)
        if m_pre:
            time_part = m_pre.group(1).strip()
            date_part = m_pre.group(2).strip()
            dp = [int(x) for x in re.split(r'[/-]', date_part)]
            if len(dp) == 3:
                d1, d2, yr = dp[0], dp[1], dp[2]
                if yr < 100:
                    yr += 2000
                if d1 > 12:
                    day, month = d1, d2
                elif d2 > 12:
                    month, day = d1, d2
                else:
                    day, month = d1, d2
                t_match = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?', time_part, re.I)
                if t_match:
                    hr = int(t_match.group(1))
                    mn = int(t_match.group(2))
                    sec = int(t_match.group(3) or 0)
                    ampm = t_match.group(4)
                    if ampm:
                        if ampm.lower() == 'pm' and hr != 12:
                            hr += 12
                        elif ampm.lower() == 'am' and hr == 12:
                            hr = 0
                    try:
                        return datetime(yr, month, day, hr, mn, sec)
                    except Exception:
                        pass

        # Format 2: Time only string e.g. "04:08 PM", "4:08 pm", "16:08", "11:23 AM"
        t_match = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?', s, re.I)
        if t_match:
            hr = int(t_match.group(1))
            mn = int(t_match.group(2))
            sec = int(t_match.group(3) or 0)
            ampm = t_match.group(4)
            if ampm:
                if ampm.lower() == 'pm' and hr != 12:
                    hr += 12
                elif ampm.lower() == 'am' and hr == 12:
                    hr = 0
            
            target_date = reference_date.date()
            if 'yesterday' in s.lower():
                target_date = target_date - timedelta(days=1)
                
            return datetime(target_date.year, target_date.month, target_date.day, hr, mn, sec)
            
        return datetime.now()

    # Expose fast, instant Python callback to browser JavaScript
    def on_incoming_message_js(sender: str, text: str, group_name: str = "", sent_time_str: str = "", message_id: str = "", from_preview: bool = False):
        # Opening an old chat mounts its entire history as new DOM nodes.
        # Only ingest a bubble selected by a changed sidebar preview or an
        # explicitly saved incomplete capture.
        if not from_preview:
            return None
        if not sender or not text:
            return
        sender = sender.strip()
        group_name = group_name.strip() if group_name else ""

        cleaned_text, detected_author = clean_message_body_and_author(text, sender=sender, grp_name=group_name)
        text = cleaned_text

        if detected_author and (not sender or sender == group_name or "group" in sender.lower() or not group_name):
            if sender and sender != detected_author and not group_name:
                group_name = sender
            sender = detected_author

        # 1. Guard against unread counter tooltips or identical sender/body
        if "unread message" in sender.lower() or "unread messages" in sender.lower():
            return
        if "unread message" in text.lower() or "unread messages" in text.lower():
            return
        if sender.lower() == text.lower():
            return
        if len(text) < 2:
            return
        if re.search(r'\b(?:is\s+typing|is\s+recording\s+audio)\s*(?:\.{0,3}|…|�)*$', text, re.I):
            return
        # Guard against text being just an author handle (e.g. "~okcoder")
        if text.startswith("~") and len(text.split()) == 1:
            return

        # 2. Guard against WhatsApp System & Info banners
        if is_system_or_info_message(text) or is_system_or_info_message(sender):
            return

        # 3. Rolling debounce by chat/group + normalized text. WhatsApp can
        # re-render a stale row preview many minutes later.
        now_ts = time.time()
        clean_norm_text = re.sub(r'[\u202a\u202c\u200e\u200f\ufeff\xa0\s]+', ' ', text).strip().lower()
        fp = f"{group_name or sender}:{clean_norm_text}"
        if fp in recent_msg_events and (now_ts - recent_msg_events[fp]) < 43200.0:
            return
        recent_msg_events[fp] = now_ts

        # 4. Parse actual message sent timestamp from WhatsApp
        sent_dt = parse_whatsapp_timestamp(sent_time_str)

        # Run ORM writes off Playwright's event-loop thread. The Future is
        # awaited so failures propagate and the durable write finishes first.
        from concurrent.futures import ThreadPoolExecutor
        identity = message_id or _hash_msg(f"{sender}:{group_name}:{sent_time_str or sent_dt.date().isoformat()}", text)
        with ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(ingest_whatsapp_message, USER_ID, sender, text,
                                 group_name, sent_dt, identity).result()
        if result.message and not result.duplicate:
            print(f"[WHATSAPP] Saved message {result.message.pk}; {len(result.meetings)} event(s).", flush=True)
        return result

    def on_chat_preview_changed(contact: str, preview: str):
        """A sidebar row is only a preview; open its chat for the full bubble."""
        contact = (contact or '').strip()
        preview = (preview or '').strip()
        if not contact or not preview or last_contact_previews.get(contact) == preview:
            return
        is_saved_partial = any(
            candidate['contact'] and candidate['contact'].casefold() == contact.casefold()
            and (candidate['preview'].casefold().startswith(preview.casefold())
                 or preview.casefold().startswith(candidate['preview'].casefold()))
            for candidate in saved_partial_candidates
        )
        first_seen_during_baseline = contact not in last_contact_previews and not preview_baseline_complete
        last_contact_previews[contact] = preview
        if not first_seen_during_baseline or is_saved_partial:
            pending_full_chats.setdefault(contact, {
                'id': None, 'contact': contact, 'sender': contact,
                'group': '', 'preview': preview, 'timestamp': '',
            })

    def recover_preview_from_chat(candidate):
        """Find the saved preview's bubble, even when it is not the newest one."""
        def fingerprint(value):
            return ' '.join(re.findall(r'[a-z0-9]+', (value or '').casefold()))

        expected = fingerprint(candidate['preview'])
        if not expected:
            return False
        matched_bubbles = 0
        for _ in range(2):
            bubbles = page.evaluate("""() => Array.from(document.querySelectorAll('[data-pre-plain-text]'))
                .slice(-80).map(element => {
                    const nodes = Array.from(element.querySelectorAll('.selectable-text'))
                        .filter(node => !node.parentElement.closest('.selectable-text'));
                    return {text: nodes.map(node => (node.innerText || '').trim()).filter(Boolean).join('\\n'),
                        stamp: element.getAttribute('data-pre-plain-text') || '',
                        id: element.getAttribute('data-id') || ''};
                })""")
            for payload in reversed(bubbles):
                try:
                    raw_text = (payload.get('text') or '').strip()
                    _, clean_text, _ = sanitize_whatsapp_capture(
                        candidate['sender'], raw_text, candidate['group'],
                    )
                    actual = fingerprint(clean_text)
                    if not actual.startswith(expected):
                        continue
                    matched_bubbles += 1
                    stamp_match = re.search(r'\[(.*?)\]', payload.get('stamp') or '')
                    sent_time = stamp_match.group(1) if stamp_match else candidate.get('timestamp', '')
                    bubble_sender = candidate['sender']
                    bubble_group = candidate['group']
                    if candidate['id'] is None:
                        author_match = re.search(r'\[[^\]]+\]\s*([^:]+):', payload.get('stamp') or '')
                        if author_match:
                            author = author_match.group(1).strip().lstrip('~').strip()
                            if author and not same_chat_title(author, candidate['contact']) and author != 'You':
                                bubble_sender, bubble_group = author, candidate['contact']
                            elif author:
                                bubble_sender = author
                    result = on_incoming_message_js(
                        bubble_sender, raw_text, bubble_group,
                        sent_time, payload.get('id') or '', from_preview=True,
                    )
                    if result and result.message and (
                        candidate['id'] is None or result.message.id == candidate['id']
                    ):
                        return True
                except Exception:
                    continue
            if not bubbles:
                break
            try:
                page.locator('[data-pre-plain-text]').first.scroll_into_view_if_needed(timeout=1000)
                page.wait_for_timeout(200)
            except Exception:
                break
        if candidate['id'] is not None:
            print(f"[WHATSAPP DAEMON] Recovery candidate {candidate['id']}: "
                  f"matched_bubbles={matched_bubbles}", flush=True)
        return False

    def same_chat_title(left, right):
        if left.casefold() == right.casefold():
            return True
        # Contact names shown in WhatsApp can include emoji decorations that
        # were absent from an older captured sender name.
        plain = lambda value: ' '.join(re.findall(r'\w+', value.casefold()))
        return bool(plain(left) and plain(left) == plain(right))


    try:
        page.expose_function("onIncomingMessageDirect", on_incoming_message_js)
        page.expose_function("onChatPreviewChanged", on_chat_preview_changed)
    except Exception:
        pass

    has_saved = restored_profile or has_saved_session(USER_DATA_DIR)
    if has_saved:
        print("[WHATSAPP DAEMON] Saved session detected. Restoring WhatsApp Web connection...", flush=True)
        update_status("restoring_session", "Restoring WhatsApp session and syncing chats...")
        # Clear any stale QR code from previous unauthenticated state
        for stale in [QR_PATH, PAIR_CODE_PATH]:
            if os.path.exists(stale):
                try:
                    os.remove(stale)
                except Exception:
                    pass
    else:
        update_status("initializing", "Waiting for login or QR code...")

    session_start_time = time.time()
    last_qr_reload_time = 0
    profile_backup = BrowserProfileBackup()

    try:
        while True:
            # Close abandoned linking screens instead of keeping Chromium in
            # memory indefinitely. A new explicit request gets a fresh window.
            operation = read_json(Path(SESSION_DIR) / 'operation.json')
            if not logged_in and time.time() - max(session_start_time, operation.get('timestamp', 0)) > 180:
                update_status('error', 'WhatsApp linking expired. Generate a new QR code or pairing code to retry.')
                return
            # 0. Revoke the linked device before a user-requested disconnect.
            logout_request = os.path.join(SESSION_DIR, "logout.flag")
            if os.path.exists(logout_request):
                logout_complete = os.path.join(SESSION_DIR, "logout_complete.flag")
                logout_failed = os.path.join(SESSION_DIR, "logout_failed.flag")
                try:
                    success = logout_whatsapp_web(page)
                    Path(logout_complete if success else logout_failed).write_text(str(time.time()))
                    if success:
                        Path(CONNECTED_FLAG).unlink(missing_ok=True)
                        update_status("disconnected", "WhatsApp was unlinked from Cue and your phone.")
                    else:
                        update_status("disconnecting", "Could not confirm remote logout; removing Cue's local session.")
                except Exception as exc:
                    Path(logout_failed).write_text(str(exc), encoding="utf-8")
                finally:
                    Path(logout_request).unlink(missing_ok=True)
                write_heartbeat()

            # 1. Check stop flag for instant graceful shutdown
            for s_dir in [SESSION_DIR]:
                if os.path.exists(os.path.join(s_dir, "stop.flag")):
                    print("[WHATSAPP DAEMON] Stop flag received. Closing browser and exiting gracefully...", flush=True)
                    try:
                        if browser:
                            browser.close()
                    except Exception:
                        pass
                    try:
                        if pw_context:
                            pw_context.stop()
                    except Exception:
                        pass
                    update_status("disconnected", "WhatsApp stopped")
                    return

            # 2. Check for QR Code canvas or landing page (NOT logged in!)
            qr_canvas = page.locator('canvas[aria-label*="QR code" i], div[data-ref] canvas, [data-testid="link-device-qr-code"] canvas, [data-testid="qrcode"] canvas, div._ak96 canvas, [data-testid="qrcode"]')
            qr_present = False
            try:
                qr_present = qr_canvas.count() > 0
            except Exception:
                pass

            landing_text = page.locator('div:has-text("To use WhatsApp on your computer"), span:has-text("Log in with phone number"), span:has-text("Link with phone number"), [data-testid="link-device-qrcode-alt-linking-hint"]')
            is_landing_prompt = False
            try:
                is_landing_prompt = landing_text.count() > 0
            except Exception:
                pass

            # 2. Check for Logout / Unlinked modal dialog (e.g. user unlinked from phone or switched phone)
            logout_modal = page.locator('div:has-text("You have been logged out"), div:has-text("You\'ve been logged out"), div:has-text("Logged out"), div:has-text("Session expired"), div:has-text("Device unlinked"), [data-testid="popup-controls-ok"]:has-text("Log out")')
            has_logout_modal = False
            try:
                has_logout_modal = logout_modal.count() > 0
            except Exception:
                pass

            if has_logout_modal:
                print("[WHATSAPP DAEMON] Detected 'Logged Out' / Unlinked notification. Session revoked on phone.", flush=True)
                logged_in = False
                has_saved = False
                # Remove connected.flag and pair_code.txt immediately from all session directories
                for s_dir in [SESSION_DIR]:
                    for sf in ["connected.flag", "pair_code.txt"]:
                        cf = os.path.join(s_dir, sf)
                        if os.path.exists(cf):
                            try:
                                os.remove(cf)
                            except Exception:
                                pass

                update_status("qr_ready", "Session was unlinked on phone. Reconnecting...")
                # Auto-click OK / Log Out button on modal to transition to QR screen
                try:
                    ok_btn = page.locator('button:has-text("Log out"), button:has-text("Log Out"), button:has-text("OK"), [data-testid="popup-controls-ok"]')
                    if ok_btn.count() > 0:
                        ok_btn.first.click(force=True)
                        time.sleep(1.5)
                except Exception:
                    pass
                write_heartbeat()
                time.sleep(1)
                continue

            # If QR canvas is present or we are on the landing screen without chat pane:
            chat_pane = page.locator('#pane-side, [data-testid="chat-list"], div[aria-label="Chat list"]')
            chat_pane_count = 0
            try:
                chat_pane_count = chat_pane.count()
            except Exception:
                pass

            if qr_present or (is_landing_prompt and chat_pane_count == 0):
                if logged_in:
                    print("[WHATSAPP DAEMON] WhatsApp Web returned to login/QR screen. Disconnected.", flush=True)
                    logged_in = False
                    has_saved = False
                    # Remove connected.flag immediately
                    for s_dir in [SESSION_DIR]:
                        for sf in ["connected.flag", "pair_code.txt"]:
                            cf = os.path.join(s_dir, sf)
                            if os.path.exists(cf):
                                try:
                                    os.remove(cf)
                                except Exception:
                                    pass

                # Check if QR code expired -> auto-click reload (strictly debounced to prevent token invalidation loops)
                try:
                    reload_btn = page.locator('div[data-ref] [role="button"], [data-testid="qrcode"] [role="button"], [data-testid="reload-qr"], button:has-text("Click to reload QR code"), span:has-text("Click to reload QR code")')
                    if reload_btn.count() > 0 and reload_btn.first.is_visible():
                        now_reload = time.time()
                        if (now_reload - last_qr_reload_time) > 20:
                            last_qr_reload_time = now_reload
                            print("[WHATSAPP DAEMON] QR code expired, refreshing live token...", flush=True)
                            try:
                                reload_btn.first.evaluate("e => e.click()")
                            except Exception:
                                reload_btn.first.click(force=True)
                            time.sleep(2)
                except Exception:
                    pass

                # Prefer WhatsApp's live data-ref payload. Canvas screenshots can
                # fail in headless Chromium even while the QR is visible.
                if qr_present:
                    if save_live_qr(page, qr_canvas):
                        update_status("qr_ready", "QR Code ready to scan")
                    else:
                        update_status("qr_ready", "Generating live QR code...")
                else:
                    update_status("qr_ready", "Generating live QR code...")

                # Process any queued phone pairing request
                req_phone = None
                pairing_request = {}
                phone_request_paths = [
                    PHONE_REQUEST_FILE,
                ]
                for pr_path in phone_request_paths:
                    if os.path.exists(pr_path):
                        try:
                            with open(pr_path, 'r', encoding='utf-8') as f:
                                raw_request = f.read().strip()
                            try:
                                pairing_request = json.loads(raw_request)
                            except (TypeError, ValueError):
                                pairing_request = {'phone': raw_request}
                            req_phone = str(pairing_request.get('phone') or '').strip()
                            os.remove(pr_path)
                        except Exception:
                            pass
                        if req_phone:
                            break

                if req_phone:
                    try:
                        print("[WHATSAPP DAEMON] Processing phone pairing request...", flush=True)
                        update_status("pairing_requested", "Opening WhatsApp phone pairing…")

                        # 1. Open the phone form. WhatsApp changes test IDs often, so
                        # prefer visible controls and wait for any genuine phone input.
                        link_sel = '[data-testid="link_device_qr_phone_number_shortcut_link"], [data-testid="link_device_qr_phone_number_link"], [data-testid="link-device-qrcode-alt-linking-hint"], [data-testid="link-device-phone-number"], span:has-text("Link with phone number"), button:has-text("Link with phone number"), [role="button"]:has-text("phone number")'
                        phone_sel = 'input[data-testid="phone-number-input"], input[type="tel"], input[inputmode="tel"], input[aria-label*="phone" i]'
                        phone_input = page.locator(phone_sel)
                        if phone_input.count() == 0:
                            link_btn = page.locator(link_sel)
                            if link_btn.count() > 0:
                                click_first_with_dom(link_btn)
                            for _ in range(40):
                                phone_input = page.locator(phone_sel)
                                if phone_input.count() > 0 and phone_input.first.is_visible():
                                    break
                                time.sleep(0.4)

                        if phone_input.count() > 0:
                            clean_phone = re.sub(r'[^\d+]', '', req_phone.strip())
                            if not clean_phone.startswith('+'):
                                clean_phone = '+' + clean_phone
                            country_name = str(pairing_request.get('country_name') or '').strip()
                            calling_code = re.sub(r'\D', '', str(pairing_request.get('country_calling_code') or ''))
                            national_number = re.sub(r'\D', '', str(pairing_request.get('national_number') or '')).lstrip('0')
                            country_selected = bool(country_name and calling_code and select_pairing_country(page, country_name, calling_code))
                            phone_input = page.locator(phone_sel)
                            provider_number = national_number if country_selected and national_number else clean_phone.lstrip('+')
                            phone_input.first.fill(provider_number)
                            update_status("pairing_requested", "Phone number submitted. Waiting for WhatsApp…")
                            time.sleep(0.6)

                            next_btn = page.locator('button[data-testid="phone-number-submit"], button:has-text("Next"), button:has-text("Continue"), [role="button"]:has-text("Next")')
                            if next_btn.count() > 0:
                                click_first_with_dom(next_btn)
                            else:
                                phone_input.first.press("Enter")

                            # Poll the actual linking panel. The helper accepts a
                            # formatted code or eight split cells, but never joins
                            # arbitrary letters from the rest of the page.
                            pair_code = None
                            error_msg = None
                            for _poll in range(23):
                                write_heartbeat()
                                time.sleep(2)
                                pair_code = extract_pairing_code(page)
                                if pair_code:
                                    break

                                err_el = page.locator('div[role="alert"], [data-testid="popup-contents"], span:has-text("valid phone number"), span:has-text("invalid"), span:has-text("try again"), span:has-text("too many attempts")')
                                if err_el.count() > 0:
                                    err_txt = sanitize_provider_error(err_el.first.inner_text())
                                    if err_txt:
                                        error_msg = err_txt
                                        break

                            if pair_code:
                                for s_dir in [SESSION_DIR]:
                                    try:
                                        os.makedirs(s_dir, exist_ok=True)
                                        with open(os.path.join(s_dir, 'pair_code.txt'), 'w') as f:
                                            f.write(pair_code)
                                    except Exception:
                                        pass
                                update_status("pair_code_ready", "Pairing code ready to enter on your phone.")
                                print("[WHATSAPP DAEMON] Pairing code received.", flush=True)
                            else:
                                final_err = error_msg or "WhatsApp did not return a pairing code. Check the country code and try again, or use QR linking."
                                update_status("pairing_failed", final_err)
                                print(f"[WHATSAPP DAEMON] Pairing failed: {final_err}", flush=True)
                        else:
                            update_status("pairing_failed", "WhatsApp's phone-number form did not open. Try again or use QR linking.")
                    except Exception as e:
                        update_status("pairing_failed", f"Phone pairing error: {e}")

                write_heartbeat()
                time.sleep(1.5)
                continue

            # 3. Check for "Use Here" prompt (session claimed by another browser or device)
            use_here_btn = page.locator('button:has-text("Use Here"), button:has-text("USE HERE"), [data-testid="popup-controls-ok"]:has-text("Use Here"), [role="button"]:has-text("Use Here")')
            try:
                if use_here_btn.count() > 0:
                    print("[WHATSAPP DAEMON] Detected 'Use Here' prompt, auto-clicking to reclaim session...", flush=True)
                    update_status("connecting", "Reclaiming WhatsApp session...")
                    use_here_btn.first.click(force=True)
                    time.sleep(1)
                    write_heartbeat()
                    continue
            except Exception:
                pass

            # 4. Check for loading / syncing indicators
            loading_indicators = page.locator('progress, div[role="progressbar"], [data-testid="startup-progress"], div._ak8h, [aria-label*="Loading"], div:has-text("Loading your chats"), div:has-text("Connecting to WhatsApp"), div:has-text("Downloading messages")')
            try:
                # WhatsApp can leave a hidden loading/progress node mounted even
                # after the chat list is ready. The visible chat pane is the
                # authoritative connected signal, so never let a stale loader
                # delay the connected state or erase a freshly issued pair code.
                if loading_indicators.count() > 0 and not logged_in and chat_pane_count == 0:
                    elapsed = time.time() - session_start_time
                    if has_saved:
                        update_status("syncing_chats", "Loading WhatsApp chats & messages...")
                    else:
                        update_status("connecting", "Connecting to WhatsApp Web...")
                    write_heartbeat()
                    time.sleep(1.5)
                    continue
            except Exception:
                pass

            # 5. Check if logged in (Chat list visible)
            if chat_pane_count > 0:
                if not logged_in:
                    logged_in = True
                    for s_dir in [SESSION_DIR]:
                        try:
                            with open(os.path.join(s_dir, "connected.flag"), "w") as f:
                                f.write("connected")
                        except Exception:
                            pass
                    for p_file in [QR_PATH, PAIR_CODE_PATH]:
                        if os.path.exists(p_file):
                            try:
                                os.remove(p_file)
                            except Exception:
                                pass
                    update_status("connected", "Connected and actively watching incoming messages in real-time")
                    print("[WHATSAPP DAEMON] Connected! Attaching real-time event observer...", flush=True)

                # Render's filesystem is temporary. Keep one encrypted profile
                # snapshot in Neon so restarts can restore the linked device.
                if profile_backup.run_if_due(USER_ID, USER_DATA_DIR):
                    print("[WHATSAPP DAEMON] Encrypted session backup updated.", flush=True)

                # WhatsApp can cover the chat list with a post-login "What's
                # new" dialog. Dismiss it before trying to open queued chats.
                try:
                    if page.get_by_text("What’s new on WhatsApp Web", exact=True).count() > 0:
                        click_first_with_dom(page.get_by_role('button', name='Continue'))
                except Exception:
                    pass

                # Attach instant DOM MutationObserver inside browser page
                if not observer_attached:
                    try:
                        page.evaluate(r"""
                        () => {
                            function isSystemBanner(txt) {
                                if (!txt) return true;
                                const t = txt.toLowerCase();
                                const sysPhrases = [
                                    'end-to-end encrypted',
                                    'group invite',
                                    'joined using',
                                    'added you to',
                                    'created group',
                                    'changed the subject',
                                    'security code',
                                    'waiting for this message',
                                    'this message was deleted',
                                    'you deleted this message',
                                    'missed voice call',
                                    'missed video call',
                                    'click to learn more',
                                    'unread message',
                                    ' is typing',
                                    'typing…',
                                    'typing�',
                                    ' is recording audio'
                                ];
                                return sysPhrases.some(p => t.includes(p));
                            }

                            function getActiveHeaderTitle() {
                                const header = document.querySelector('#main header, [data-testid="conversation-header"]')
                                    || Array.from(document.querySelectorAll('header')).at(-1);
                                if (!header) return "WhatsApp Contact";
                                const titleEl = header.querySelector('span[dir="auto"], span[data-testid="conversation-info-header-chat-title"], span[title]');
                                if (titleEl) {
                                    const t = (titleEl.getAttribute('title') || titleEl.innerText).trim();
                                    if (t && !isSystemBanner(t) && !t.toLowerCase().includes('click here')) {
                                        return t;
                                    }
                                }
                                return "WhatsApp Contact";
                            }

                            function checkNode(node) {
                                if (!node || node.nodeType !== 1) return;

                                // A: In-Chat message bubble (.message-in or .message-out or child)
                                const isMsgOut = node.classList && (node.classList.contains('message-out') || (node.getAttribute && (node.getAttribute('data-id')||'').startsWith('true_')));
                                const msgBubble = (node.classList && (node.classList.contains('message-in') || node.classList.contains('message-out') || node.matches('[data-pre-plain-text]') || (node.getAttribute && ((node.getAttribute('data-id')||'').startsWith('false_') || (node.getAttribute('data-id')||'').startsWith('true_')))))
                                    ? node 
                                    : (node.querySelector ? node.querySelector('div.message-in, div.message-out, [data-pre-plain-text], div[data-id^="false_"], div[data-id^="true_"]') : null);

                                if (msgBubble) {
                                    if (msgBubble.querySelector('[data-testid="system-message"], .system-message')) return;

                                    const textParts = Array.from(msgBubble.querySelectorAll('.selectable-text'))
                                        .filter(el => !el.parentElement.closest('span.selectable-text'))
                                        .map(el => (el.innerText || '').trim()).filter(Boolean);
                                    const textEl = msgBubble.querySelector('span[dir="ltr"], span[dir="rtl"], div._akbu span');
                                    const text = textParts.length ? textParts.join('\n') : (textEl ? textEl.innerText.trim() : '');
                                    if (text && text.length > 1 && !isSystemBanner(text)) {
                                        const chatTitle = getActiveHeaderTitle();
                                        let author = '';
                                        let sentTime = '';

                                        if (isMsgOut || (msgBubble.classList && msgBubble.classList.contains('message-out')) || (msgBubble.getAttribute && (msgBubble.getAttribute('data-id')||'').startsWith('true_'))) {
                                            author = 'You';
                                        } else {
                                            const copyableParent = (msgBubble.getAttribute && msgBubble.getAttribute('data-pre-plain-text') ? msgBubble : null) || msgBubble.querySelector('[data-pre-plain-text]');
                                            if (copyableParent) {
                                                const pre = copyableParent.getAttribute('data-pre-plain-text') || '';
                                                const match = pre.match(/\[(.*?)\]\s*([^:]+):/);
                                                if (match) {
                                                    sentTime = match[1].trim();
                                                    author = match[2].trim();
                                                }
                                            }
                                            if (!sentTime) {
                                                const metaSpan = msgBubble.querySelector('[data-testid="msg-meta"] span, div._ak8i span, span._ak8i, span[data-testid="msg-meta"]');
                                                if (metaSpan) {
                                                    sentTime = (metaSpan.innerText || '').trim();
                                                }
                                            }
                                            if (!author) {
                                                const authorEl = msgBubble.querySelector('span[data-testid="author"], span._ao3e, span.x1iyjqo2, span.x1rg5ohu, div._ak8j span');
                                                author = authorEl ? (authorEl.getAttribute('title') || authorEl.innerText || '').trim() : '';
                                            }
                                            if (author) {
                                                author = author.replace(/^~/, '').replace(/:\s*$/, '').trim();
                                            }
                                        }

                                        let finalSender = author;
                                        let groupName = "";

                                        if (author && chatTitle && author.toLowerCase() !== chatTitle.toLowerCase()) {
                                            groupName = chatTitle;
                                            finalSender = author;
                                        } else {
                                            finalSender = author || chatTitle || "WhatsApp Contact";
                                            groupName = "";
                                        }

                                        if (finalSender && text && !isSystemBanner(finalSender)) {
                                            const cleanText = text.replace(/^~/, '').trim();
                                            if (cleanText.toLowerCase() !== author.toLowerCase() && cleanText.toLowerCase() !== chatTitle.toLowerCase()) {
                                                window.onIncomingMessageDirect(finalSender, text, groupName, sentTime, msgBubble.getAttribute('data-id') || '');
                                            }
                                        }
                                    }
                                    return;
                                }

                                // B: Chat List Row Preview Update (in #pane-side)
                                const rowSelector = '[role="row"], [role="listitem"], [data-testid="cell-frame-container"]';
                                const row = (node.matches && node.matches(rowSelector)) ? node : (node.closest ? node.closest(rowSelector) : null);
                                if (row) {
                                    const titleEl = row.querySelector('[data-testid="cell-frame-title"] span[dir="auto"], [data-testid="cell-frame-title"] span[title]');
                                    if (!titleEl) return;
                                    let contact = (titleEl.getAttribute('title') || titleEl.innerText).trim();
                                    if (!contact || isSystemBanner(contact) || /^\d+$/.test(contact)) return;

                                    const secondary = row.querySelector('[data-testid="cell-frame-secondary"], div._ak8l, [data-testid="cell-frame-container"] > div:last-child');
                                    if (!secondary) return;
                                    const isOut = secondary.querySelector('[data-testid="status-check"], [data-testid="status-dblcheck"], [data-icon="status-check"], [data-icon="status-dblcheck"], [data-icon="msg-check"], [data-icon="msg-dblcheck"]');
                                    if (isOut) return;

                                    let rowSentTime = '';
                                    const timeEl = row.querySelector('[data-testid="cell-frame-title"] + div span, div._ak8f span, [data-testid="cell-frame-title"] ~ div span, span[dir="auto"]._ak8i');
                                    if (timeEl) rowSentTime = (timeEl.innerText || '').trim();

                                    const spans = Array.from(secondary.querySelectorAll('span[dir="auto"], span.selectable-text, span._ao3e, span[title]'))
                                        .map(s => (s.getAttribute('title') || s.innerText || '').trim())
                                        .filter(t => t && !isSystemBanner(t) && !/^\d{1,2}:\d{2}\s*(am|pm)?$/i.test(t) && !/^\d+$/.test(t));

                                    if (spans.length === 0) return;

                                    // A time can be split into spans such as
                                    // ["We have scheduled 10:", "30am ..."].
                                    // Never interpret a digit-bearing first span as an author.
                                    if (spans.length >= 2 && !/\d/.test(spans[0])) {
                                        let author = spans[0].replace(/^~/, '').replace(/:\s*$/, '').trim();
                                        const bodyText = spans.slice(1).join(' ').trim();
                                        if (author && bodyText && !isSystemBanner(bodyText)) {
                                            if (bodyText.toLowerCase() !== author.toLowerCase()) {
                                                const grp = (author.toLowerCase() !== contact.toLowerCase()) ? contact : "";
                                                window.onChatPreviewChanged(contact, bodyText);
                                                return;
                                            }
                                        }
                                    }

                                    let combined = spans.reduce((text, part) => {
                                        if (!text) return part;
                                        return /\d:\s*$/.test(text) && /^\d/.test(part)
                                            ? text + part
                                            : text + ' ' + part;
                                    }, '').trim();
                                    const groupMatch = combined.match(/^(?:~?)([^:\n]{2,30}):\s+(.+)$/);
                                    if (groupMatch && !/\d/.test(groupMatch[1])) {
                                        const author = groupMatch[1].replace(/^~/, '').trim();
                                        const bodyText = groupMatch[2].trim();
                                        if (bodyText && !isSystemBanner(bodyText) && bodyText.toLowerCase() !== author.toLowerCase()) {
                                            const grp = (author.toLowerCase() !== contact.toLowerCase()) ? contact : "";
                                            window.onChatPreviewChanged(contact, bodyText);
                                            return;
                                        }
                                    }

                                    if (!combined.startsWith('~') && combined && combined.toLowerCase() !== contact.toLowerCase() && !isSystemBanner(combined)) {
                                        window.onChatPreviewChanged(contact, combined);
                                    }
                                }
                            }

                            const observer = new MutationObserver((mutations) => {
                                for (const m of mutations) {
                                    // WhatsApp often reuses a chat row and replaces its text or
                                    // metadata instead of inserting a new row.
                                    if (m.type === 'characterData') {
                                        checkNode(m.target.parentElement);
                                    } else if (m.type === 'attributes') {
                                        checkNode(m.target);
                                    } else {
                                        checkNode(m.target);
                                    }
                                    for (const n of m.addedNodes) {
                                        checkNode(n.nodeType === 1 ? n : n.parentElement);
                                    }
                                }
                            });
                            observer.observe(document.body, {
                                childList: true,
                                characterData: true,
                                attributes: true,
                                attributeFilter: ['title', 'aria-label', 'data-id', 'data-pre-plain-text'],
                                subtree: true
                            });
                        }
                        """)
                        observer_attached = True
                    except Exception as e:
                        pass

                # Fallback poll every second to guarantee 100% sequential message capture
                try:
                    header_el = page.locator('header').last.locator('span[dir="auto"], span[data-testid="conversation-info-header-chat-title"], span[title]').first
                    active_sender = "WhatsApp Contact"
                    if header_el and header_el.count() > 0:
                        h_txt = header_el.inner_text().strip()
                        if h_txt and not is_system_or_info_message(h_txt):
                            active_sender = h_txt

                    # In-chat message bubbles (incoming and outgoing)
                    for bubble in page.locator('[data-pre-plain-text]').all()[-1:]:
                        try:
                            is_out = bubble.locator('.message-out').count() > 0 or 'message-out' in (bubble.get_attribute('class') or '') or (bubble.get_attribute('data-id') or '').startswith('true_')
                            author = "You" if is_out else ""
                            sent_time_str = ""
                            if not is_out:
                                pre_text = bubble.get_attribute('data-pre-plain-text') or ""
                                if pre_text:
                                    pre_match = re.search(r'\[(.*?)\]\s*([^:]+):', pre_text)
                                    if pre_match:
                                        sent_time_str = pre_match.group(1).strip()
                                        author = pre_match.group(2).strip()
                                if not sent_time_str:
                                    meta_el = bubble.locator('[data-testid="msg-meta"] span, div._ak8i span, span._ak8i').first
                                    if meta_el.count() > 0:
                                        sent_time_str = meta_el.inner_text().strip()
                                if not author:
                                    auth_el = bubble.locator('span[data-testid="author"], span._ao3e, span.x1iyjqo2').first
                                    author = auth_el.inner_text().strip() if auth_el.count() > 0 else ""
                                if author:
                                    author = re.sub(r'^~', '', author).strip().rstrip(':')

                            text_parts = [part.inner_text().strip() for part in bubble.locator('.selectable-text').all()]
                            t = '\n'.join(part for part in text_parts if part)
                            if t:
                                if t and len(t) > 1 and not is_system_or_info_message(t):
                                    clean_t = re.sub(r'^~', '', t).strip()
                                    if clean_t.lower() != author.lower() and clean_t.lower() != active_sender.lower():
                                        if author and active_sender and author.lower() != active_sender.lower():
                                            on_incoming_message_js(author, t, active_sender, sent_time_str, bubble.get_attribute('data-id') or '')
                                        else:
                                            on_incoming_message_js(author or active_sender, t, '', sent_time_str, bubble.get_attribute('data-id') or '')
                        except Exception:
                            pass

                    # Chat list rows in #pane-side (scan up to 25 rows to catch up on unread/recent chats)
                    for row in page.locator('div[role="row"], div[role="listitem"], [data-testid="cell-frame-container"]').all()[:50]:
                        try:
                            title_el = row.locator('[data-testid="cell-frame-title"] span[dir="auto"], [data-testid="cell-frame-title"] span[title]').first
                            contact = title_el.inner_text().strip() if title_el.count() > 0 else ""
                            if not contact or is_system_or_info_message(contact):
                                continue

                            sec_el = row.locator('[data-testid="cell-frame-secondary"], div._ak8l, [data-testid="cell-frame-container"] > div:last-child').first
                            if sec_el.count() > 0:
                                is_out = sec_el.locator('[data-testid="status-check"], [data-testid="status-dblcheck"], [data-icon="status-check"], [data-icon="status-dblcheck"]').count() > 0

                                time_el = row.locator('[data-testid="cell-frame-title"] + div span, div._ak8f span, [data-testid="cell-frame-title"] ~ div span, span[dir="auto"]._ak8i').first
                                row_sent_time = time_el.inner_text().strip() if time_el.count() > 0 else ""

                                spans = [s.inner_text().strip() for s in sec_el.locator('span[dir="auto"], span.selectable-text, span._ao3e, span[title]').all()]
                                spans = [s for s in spans if s and not is_system_or_info_message(s) and not re.match(r'^\d{1,2}(:\d{2})?\s*(am|pm)?$', s, re.I) and not re.match(r'^\d+$', s)]
                                spans = [s for s in spans if not (len(s) == 2 and s.isupper())]

                                if not spans:
                                    continue

                                # WhatsApp may split 10:30am between spans. A sender
                                # label cannot contain that clock fragment.
                                if len(spans) >= 2 and not re.search(r'\d', spans[0]):
                                    author = re.sub(r'^~', '', spans[0]).strip().rstrip(':')
                                    body_text = " ".join(spans[1:]).strip()
                                    if author and body_text and not is_system_or_info_message(body_text):
                                        if body_text.lower() != author.lower():
                                            on_chat_preview_changed(contact, body_text)
                                            continue

                                combined = " ".join(spans).strip()
                                combined = re.sub(r'(?<=\d):\s+(?=\d)', ':', combined)
                                m_auth = re.match(r"^(?:~?)([^:\n]{2,30}):\s*(.+)$", combined)
                                if m_auth and not re.search(r'\d', m_auth.group(1)):
                                    author_name = re.sub(r'^~', '', m_auth.group(1)).strip()
                                    body_clean = m_auth.group(2).strip()
                                    if not is_system_or_info_message(body_clean) and body_clean.lower() != author_name.lower():
                                        on_chat_preview_changed(contact, body_clean)
                                        continue

                                if is_out:
                                    body_clean = re.sub(r'^you:\s*', '', combined, flags=re.I).strip()
                                    if body_clean and not is_system_or_info_message(body_clean):
                                        on_chat_preview_changed(contact, body_clean)
                                        continue

                                if combined and not combined.startswith('~') and combined.lower() != contact.lower() and not is_system_or_info_message(combined):
                                    on_chat_preview_changed(contact, combined)
                        except Exception:
                            pass

                except Exception:
                    pass

                preview_baseline_complete = True
                # A sidebar preview can stop in the middle of a sentence.
                # Open one changed chat per cycle; the bubble observer and the
                # next poll read the complete message from the conversation.
                ready_chat = next((item for item in pending_full_chats.items()
                                   if time.time() >= pending_retry_at.get(item[0], 0)), None)
                if ready_chat:
                    contact, candidate = ready_chat
                    pending_full_chats.pop(contact, None)
                    opened = False
                    recovered = False
                    try:
                        for row in page.locator('div[role="row"], div[role="listitem"], [data-testid="cell-frame-container"]').all()[:50]:
                            title_el = row.locator('[data-testid="cell-frame-title"] span[dir="auto"], [data-testid="cell-frame-title"] span[title]').first
                            if title_el.count() == 0:
                                continue
                            row_title = (title_el.get_attribute('title') or title_el.inner_text()).strip()
                            if same_chat_title(row_title, contact):
                                row.click(timeout=4000)
                                opened = True
                                page.wait_for_timeout(500)
                                recovered = recover_preview_from_chat(candidate)
                                break
                    except Exception:
                        pass
                    if candidate['id'] is not None:
                        print(f"[WHATSAPP DAEMON] Capture recovery message {candidate['id']}: "
                              f"chat_opened={opened}, full_bubble_found={recovered}", flush=True)
                    if not recovered and candidate['id'] is not None:
                        from concurrent.futures import ThreadPoolExecutor
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            pool.submit(mark_whatsapp_capture_checked, USER_ID, candidate['id']).result()
                    if not recovered and (candidate['id'] is not None or not opened):
                        # Keep incomplete saved captures on a bounded retry cycle.
                        pending_full_chats[contact] = candidate
                        pending_retry_at[contact] = time.time() + 60

                write_heartbeat()
                time.sleep(1)
                continue

            # If chat pane was not present in this cycle:
            if logged_in:
                print("[WHATSAPP DAEMON] Chat pane not visible in active session. Verifying...", flush=True)
                time.sleep(1.5)
                # If QR code canvas appeared or logout dialog appeared, mark disconnected immediately
                try:
                    if page.locator('div[data-ref] canvas, [data-testid="qrcode"], div:has-text("logged out"), div:has-text("Logged out")').count() > 0:
                        print("[WHATSAPP DAEMON] Disconnection confirmed from phone.", flush=True)
                        logged_in = False
                        has_saved = False
                        for s_dir in [SESSION_DIR]:
                            for sf in ["connected.flag", "pair_code.txt"]:
                                cf = os.path.join(s_dir, sf)
                                if os.path.exists(cf):
                                    try:
                                        os.remove(cf)
                                    except Exception:
                                        pass
                        update_status("qr_ready", "Session was disconnected on phone.")
                except Exception:
                    pass

            write_heartbeat()
            time.sleep(1.5)
    except Exception as e:
        traceback.print_exc()
        update_status('error', 'WhatsApp connection interrupted. Retry linking.')
    finally:
        try:
            if browser:
                browser.close()
        except Exception:
            pass
        try:
            if pw_context:
                pw_context.stop()
        except Exception:
            pass


def run_whatsapp_daemon():
    """Supervisor watchdog loop: keeps WhatsApp running 24/7 with automatic self-healing and graceful shutdown."""
    print("[WHATSAPP SUPERVISOR] Starting persistent 24/7 watchdog supervisor...", flush=True)
    for attempt in range(3):
        # Check stop flag before starting session
        for s_dir in [SESSION_DIR]:
            stop_file = os.path.join(s_dir, "stop.flag")
            if os.path.exists(stop_file):
                print("[WHATSAPP SUPERVISOR] Stop flag detected. Exiting supervisor permanently.", flush=True)
                return

        try:
            _run_single_session()
            # Failed startup and abandoned login screens need an explicit retry.
            # Never endlessly relaunch a crashing browser alongside the web app.
            if read_json(Path(STATUS_FILE)).get('status') == 'error':
                return
        except Exception as e:
            traceback.print_exc()
            print(f"[WHATSAPP SUPERVISOR] Engine closed; retry {attempt + 1}/3.", flush=True)
            update_status("reconnecting", "Reconnecting to WhatsApp Web...")

        # Check stop flag after session ends
        for s_dir in [SESSION_DIR]:
            stop_file = os.path.join(s_dir, "stop.flag")
            if os.path.exists(stop_file):
                print("[WHATSAPP SUPERVISOR] Stop flag detected. Exiting supervisor permanently.", flush=True)
                return

        time.sleep(3 * (attempt + 1))
    update_status('error', 'WhatsApp could not stay running. Check the worker log and retry linking.')


if __name__ == "__main__":
    Path(SESSION_DIR).mkdir(parents=True, exist_ok=True)
    with worker_lock(Path(SESSION_DIR) / 'daemon.lock') as acquired:
        if not acquired:
            raise SystemExit('A WhatsApp worker already owns this session.')
        write_process_record(Path(SESSION_DIR) / 'daemon.pid')
        update_status('initializing', 'Opening WhatsApp…')
        try:
            unavailable = browser_unavailable_reason()
            if unavailable:
                update_status('error', unavailable)
            else:
                with browser_slot(Path(SESSION_DIR).parent) as available:
                    if available:
                        run_whatsapp_daemon()
                    else:
                        update_status('error', 'All WhatsApp browser slots are in use. Disconnect another session before retrying.')
        finally:
            Path(SESSION_DIR, 'daemon.pid').unlink(missing_ok=True)
            Path(SESSION_DIR, 'daemon.started').unlink(missing_ok=True)
            Path(HEARTBEAT_FILE).unlink(missing_ok=True)
            if read_json(Path(STATUS_FILE)).get('status') != 'error':
                update_status('disconnected', 'WhatsApp worker stopped.')


"""
telegram_bot.py - Real Telegram Bot for forwarding WhatsApp & email messages into Cue.

HOW TO USE:
1. Create a free bot on Telegram via @BotFather and copy your BOT_TOKEN.
2. Run: python -m cue.watchers.telegram_bot YOUR_BOT_TOKEN
3. Whenever you forward any message from WhatsApp, Telegram groups, or SMS to your bot,
   Cue immediately parses the meeting time, saves it, and sets an alarm!
"""

import sys
import os
import time
import requests
from datetime import datetime, timedelta

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from cue.extractor import extract_meetings, should_scan
from cue.extractor.preferences import UserPreferences
from cue.storage.database import save_message, save_meeting, mark_message_processed, save_alarm, create_tables


def start_telegram_bot(bot_token: str):
    """
    Long-polling Telegram Bot that receives forwarded messages in real-time.
    """
    create_tables()
    prefs = UserPreferences.load_preferences(os.path.join(BASE_DIR, 'config.json'))
    
    print(f"[TELEGRAM] Starting Cue Telegram Bot...")
    base_url = f"https://api.telegram.org/bot{bot_token}"

    # Verify bot token
    try:
        res = requests.get(f"{base_url}/getMe", timeout=10).json()
        if not res.get("ok"):
            print(f"[TELEGRAM ERROR] Invalid Bot Token: {res.get('description')}")
            return
        bot_name = res["result"]["username"]
        print(f"[TELEGRAM] Connected as @{bot_name}!")
        print("[TELEGRAM] Send or forward messages to the bot to detect meetings.")
    except Exception as e:
        print(f"[TELEGRAM ERROR] Network error connecting to Telegram: {e}")
        return

    offset = 0

    while True:
        try:
            updates = requests.get(
                f"{base_url}/getUpdates",
                params={"offset": offset, "timeout": 25},
                timeout=30
            ).json()

            if updates.get("ok") and updates.get("result"):
                for update in updates["result"]:
                    offset = update["update_id"] + 1
                    msg = update.get("message")
                    if not msg:
                        continue

                    chat_id = msg["chat"]["id"]
                    text = msg.get("text", "")
                    sender = msg.get("from", {}).get("first_name", "Telegram User")

                    if text.startswith("/start"):
                        welcome = (
                            "👋 Welcome to Cue Bot!\n\n"
                            "Forward any meeting messages, schedules, or zoom links to me, "
                            "and I'll automatically add them to your Cue Dashboard and set alarms!"
                        )
                        requests.post(f"{base_url}/sendMessage", json={"chat_id": chat_id, "text": welcome})
                        continue

                    if not text:
                        continue

                    print(f"[TELEGRAM MSG] From {sender}: {text[:60]}")

                    # Run Extractor & keyword check
                    meetings = extract_meetings(text, prefs, source="telegram")
                    has_keywords = should_scan(text, prefs)

                    if not meetings and not has_keywords:
                        requests.post(
                            f"{base_url}/sendMessage",
                            json={
                                "chat_id": chat_id,
                                "text": "👀 Message received, but no meeting keywords or specific date/time were detected."
                            }
                        )
                        continue

                    print(f"[TELEGRAM MATCH] From {sender}: {text[:60]}")

                    # Save raw message to DB only when match is found
                    msg_id = save_message(
                        source="telegram:bot",
                        sender=sender,
                        subject="",
                        body=text,
                        received_at=datetime.now()
                    )

                    if meetings:
                        for m in meetings:
                            m_id = save_meeting(m, source_message_id=msg_id)
                            reply = (
                                f"✅ Meeting Detected!\n\n"
                                f"📌 Title: {m.title}\n"
                                f"🕒 Time: {m.starts_at.strftime('%A, %b %d at %I:%M %p')}\n"
                                f"📍 Location: {m.location or 'Not specified'}\n\n"
                                f"Added to your Cue Inbox at http://127.0.0.1:8000/"
                            )
                            if prefs.auto_alarm:
                                remind_at = m.starts_at - timedelta(minutes=prefs.reminder_minutes_before)
                                save_alarm(m_id, remind_at)
                                reply += f"\n⏰ Alarm scheduled {prefs.reminder_minutes_before}m before!"

                            requests.post(f"{base_url}/sendMessage", json={"chat_id": chat_id, "text": reply})
                    else:
                        requests.post(
                            f"{base_url}/sendMessage",
                            json={
                                "chat_id": chat_id,
                                "text": "📝 Message logged to History, but no specific date/time was detected for a calendar meeting."
                            }
                        )

                    mark_message_processed(msg_id)

            time.sleep(1)
        except KeyboardInterrupt:
            print("\n[TELEGRAM] Bot stopped.")
            break
        except Exception as e:
            time.sleep(3)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m cue.watchers.telegram_bot <YOUR_TELEGRAM_BOT_TOKEN>")
    else:
        start_telegram_bot(sys.argv[1])

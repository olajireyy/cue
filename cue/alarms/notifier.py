"""
notifier.py - Sends desktop notifications and alarm sounds.

This is the part that actually gets your attention. When a meeting
is approaching, this module:
    1. Pops up a Windows toast notification (the popup in the corner)
    2. Plays an alarm sound

WINOTIFY:
    We use 'winotify' for Windows toast notifications — it uses the
    modern Windows notification system (the ones that slide in from
    the bottom-right corner). More reliable than plyer on Windows 10/11.

WINSOUND:
    For the alarm sound, we use Python's built-in 'winsound' module.
    No install needed — it comes with Python on Windows.
"""

import platform


def send_notification(title: str, message: str, sound_enabled: bool = True):
    """
    Show a desktop notification (toast popup).

    Args:
        title: Bold text at the top (e.g., "Meeting in 15 min")
        message: Body text (e.g., "Team standup at 3:00 PM in Room 3")
    """
    if platform.system() == 'Windows':
        try:
            from winotify import Notification, audio

            toast = Notification(
                app_id="Cue",
                title=title,
                msg=message,
                duration="long",
            )
            toast.set_audio(audio.Default if sound_enabled else audio.Silent, loop=False)
            toast.show()
            print(f"[NOTIFY] {title}: {message}")
            return

        except Exception as e:
            print(f"[NOTIFY] winotify failed: {e}")

    # Fallback: just print to console
    print(f"[NOTIFY] >>> {title} <<<")
    print(f"[NOTIFY] >>> {message} <<<")


def play_alarm_sound():
    """
    Play an alarm sound to get your attention.
    Uses Windows built-in sounds — no external files needed.
    """
    if platform.system() == 'Windows':
        try:
            import winsound
            # Three short beeps — hard to ignore
            for _ in range(3):
                winsound.Beep(1000, 300)  # 1000 Hz for 300ms
        except Exception:
            print("[NOTIFY] *BEEP* (could not play sound)")
    else:
        print("[NOTIFY] *ALARM*")


def send_meeting_alert(title: str, time_str: str,
                       location: str = None, minutes_before: int = 15):
    """
    The main alert function — notification + sound for a meeting.
    This is what the scheduler calls when an alarm fires.
    """
    # Build the notification message
    if location:
        message = f"{time_str}\nLocation: {location}"
    else:
        message = time_str

    # Set the notification title
    if minutes_before > 0:
        notif_title = f"Meeting in {minutes_before} min: {title}"
    else:
        notif_title = f"Meeting NOW: {title}"

    # Fire!
    play_alarm_sound()
    send_notification(notif_title, message)

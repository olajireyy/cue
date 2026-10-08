"""Show one full-screen Windows alarm with dismiss and snooze controls."""
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from dashboard.models import Alarm, UserPreference, CustomSound, _to_aware_dt
from dashboard.alarm_options import effective_options, event_countdown
from dashboard.views import _notify_alarm_change
import tempfile


class Command(BaseCommand):
    help = 'Display one due alarm on the local Windows desktop.'

    def add_arguments(self, parser):
        parser.add_argument('alarm_id', type=int)

    def handle(self, *args, **options):
        alarm = Alarm.objects.select_related('meeting', 'meeting__user').filter(pk=options['alarm_id'], triggered=0).first()
        if not alarm or not alarm.meeting:
            return
        pref = UserPreference.objects.filter(user=alarm.meeting.user).first()
        prefs=effective_options(alarm.meeting,pref)
        reminder=alarm.kind=='reminder'
        heads_up=alarm.kind=='heads_up'
        sound_enabled=prefs['sound_enabled'] and (not reminder or prefs['notification_duration_seconds']>0)
        sound=prefs['notification_sound' if reminder else 'alarm_sound']
        snooze_minutes=prefs['snooze_minutes']
        repeat=not reminder and prefs['repeat_chime']
        immersive=not reminder and prefs['immersive_alarm']
        duration=prefs['notification_duration_seconds'] if reminder else prefs['alarm_duration_seconds']
        temporary_audio=None

        try:
            import tkinter as tk
            import winsound
            from cue.alarms.notifier import send_notification

            root = tk.Tk()
        except Exception as error:
            alarm.desktop_alerted_at = None
            alarm.save(update_fields=['desktop_alerted_at'])
            self.stderr.write(f'Desktop alarm display unavailable: {error}')
            return

        navy, mint, muted = '#101b2d', '#75dfcd', '#a8b9c4'
        root.title('Cue alarm')
        root.configure(bg=navy)
        root.attributes('-topmost', True)
        if immersive:
            root.attributes('-fullscreen', True)
        else:
            root.geometry('580x420')
            root.minsize(480, 350)
        if reminder: root.withdraw()
        else:
            root.lift()
            root.focus_force()

        frame = tk.Frame(root, bg=navy)
        frame.place(relx=.5, rely=.5, anchor='center')
        tk.Label(frame, text=event_countdown(alarm.meeting.starts_at) if reminder or heads_up else 'ALARM NOW', bg=navy, fg=mint, font=('Segoe UI', 12, 'bold')).pack(pady=(0, 18))
        tk.Label(frame, text=alarm.meeting.display_title, bg=navy, fg='white', font=('Segoe UI', 30, 'bold'), wraplength=760, justify='center').pack(pady=(0, 16))
        tk.Label(frame, text=alarm.meeting.starts_at_display, bg=navy, fg='white', font=('Segoe UI', 17, 'bold')).pack()
        if alarm.meeting.location:
            tk.Label(frame, text=alarm.meeting.location, bg=navy, fg=muted, font=('Segoe UI', 12), wraplength=650).pack(pady=(8, 0))
        actions = tk.Frame(frame, bg=navy)
        actions.pack(pady=(32, 0))

        def stop_and_close():
            winsound.PlaySound(None, 0)
            root.destroy()
            if temporary_audio: temporary_audio.unlink(missing_ok=True)

        def dismiss():
            alarm.refresh_from_db()
            alarm.triggered = True
            alarm.acknowledged_at = timezone.now()
            alarm.save(update_fields=['triggered', 'acknowledged_at'])
            _notify_alarm_change(alarm.meeting.user_id)
            stop_and_close()

        def snooze(automatic=False):
            alarm.refresh_from_db()
            alarm.remind_at = _to_aware_dt(datetime.now() + timedelta(minutes=snooze_minutes))
            alarm.triggered = False
            alarm.acknowledged_at = None
            alarm.push_sent_at = None
            alarm.desktop_alerted_at = None
            alarm.native_sent_at = None
            alarm.snoozed_at=timezone.now()
            alarm.automatic_snooze_count=alarm.automatic_snooze_count+1 if automatic else 0
            alarm.save()
            _notify_alarm_change(alarm.meeting.user_id)
            stop_and_close()

        if not (reminder or heads_up): tk.Button(actions, text=f'Snooze {snooze_minutes} min', command=snooze, bg='#2b3949', fg='white', activebackground='#425468', activeforeground='white', borderwidth=0, font=('Segoe UI', 12, 'bold'), padx=28, pady=14).pack(side='left', padx=6)
        tk.Button(actions, text='Got it' if heads_up or reminder else 'Dismiss alarm', command=dismiss, bg=mint, fg=navy, activebackground='#9beadf', activeforeground=navy, borderwidth=0, font=('Segoe UI', 12, 'bold'), padx=28, pady=14).pack(side='left', padx=6)
        def cancel_event():
            alarm.meeting.alarms.filter(triggered=False).update(triggered=True,acknowledged_at=timezone.now())
            _notify_alarm_change(alarm.meeting.user_id);stop_and_close()
        if heads_up: tk.Button(actions,text='Cancel alarm',command=cancel_event).pack(side='left',padx=6)
        root.protocol('WM_DELETE_WINDOW', dismiss)

        audio_path = Path(settings.BASE_DIR) / 'frontend' / 'public' / 'sounds' / f'cue_{sound}.wav'
        if sound.startswith('custom_'):
            custom=CustomSound.objects.filter(pk=sound[7:],user=alarm.meeting.user).first()
            if custom:
                with tempfile.NamedTemporaryFile(suffix='.wav',delete=False) as output: output.write(bytes(custom.audio));temporary_audio=Path(output.name)
                audio_path=temporary_audio
        def chime():
            if sound_enabled and audio_path.exists():
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if repeat:
                    flags |= winsound.SND_LOOP
                winsound.PlaySound(str(audio_path), flags)

        def check_state():
            try:
                alarm.refresh_from_db()
            except Alarm.DoesNotExist:
                stop_and_close()
                return
            if alarm.triggered or alarm.remind_at_dt and alarm.remind_at_dt > datetime.now() + timedelta(seconds=5):
                stop_and_close()
                return
            root.after(2000, check_state)

        def timeout():
            alarm.refresh_from_db()
            if alarm.triggered: stop_and_close();return
            if reminder: dismiss();return
            if not heads_up and alarm.automatic_snooze_count<prefs['missed_alarm_retries']:
                snooze(automatic=True);return
            alarm.triggered=True;alarm.acknowledged_at=None;alarm.save(update_fields=['triggered','acknowledged_at'])
            _notify_alarm_change(alarm.meeting.user_id);stop_and_close()
        # Avoid a second OS tone over the selected, duration-bounded audio.
        send_notification(f'{event_countdown(alarm.meeting.starts_at) if reminder or heads_up else "Alarm now"}: {alarm.meeting.display_title}', alarm.meeting.starts_at_display, False)
        root.after(max(1,duration)*1000,timeout)
        chime()
        root.after(2000, check_state)
        root.mainloop()

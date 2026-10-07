package app.cue.reminders;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;
import androidx.core.content.ContextCompat;

public class CueAlarmReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        try {
            if (!"app.cue.ALARM".equals(intent.getAction())) { CueAlarmStore.restore(context); return; }
            deliver(context,intent.getIntExtra("id",0),intent.getLongExtra("at",0));
        } catch (Exception e) { Log.e("CueAlarm", "Device alarm could not start", e); }
    }
    static void deliver(Context context,int id,long at) throws Exception {
            if (CueAlarmStore.claim(context,id,at)) {
                org.json.JSONObject reminder=CueAlarmStore.get(context,id);
                if(reminder!=null && "reminder".equals(reminder.optString("kind"))) {
                    CueReminderNotification.show(context,reminder);
                    CueAlarmStore.act(context,id,at,false);
                    return;
                }
                try { ContextCompat.startForegroundService(context,new Intent(context,CueAlarmService.class)); }
                catch (RuntimeException denied) {
                    // Inexact delivery may not qualify for background playback.
                    org.json.JSONObject row=CueAlarmStore.ringing(context);
                    if(row!=null) context.getSystemService(android.app.NotificationManager.class).notify(CueAlarmService.NOTICE,CueAlarmService.notification(context,row));
                    Log.w("CueAlarm","Showing notification because background ringing is unavailable",denied);
                }
            }
    }
}

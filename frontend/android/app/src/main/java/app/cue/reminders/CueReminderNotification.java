package app.cue.reminders;

import android.app.*;
import android.content.*;
import android.media.AudioAttributes;
import android.net.Uri;
import androidx.core.app.NotificationCompat;
import org.json.JSONObject;

/** A single notification chime; no alarm service, full-screen Activity or snooze. */
final class CueReminderNotification {
    static String countdown(JSONObject row) {
        long event=row.optLong("event_at"); if(event==0) return "Upcoming event";
        long minutes=(long)Math.ceil((event-System.currentTimeMillis())/60000.0);
        if(minutes<=0) return "Event now";
        long value=minutes>=1440?minutes/1440:minutes>=60?minutes/60:minutes;
        String unit=minutes>=1440?"day":minutes>=60?"hour":"minute";
        return "Event in "+value+" "+unit+(value==1?"":"s");
    }
    static void show(Context c, JSONObject row) {
        String sound=row.optString("sound","cue"), channelId="cue-reminders-"+sound+"-"+CueSoundCache.duration(row)+"-"+row.optBoolean("vibrate",true)+"-v2";
        NotificationManager manager=c.getSystemService(NotificationManager.class);
        if(manager.getNotificationChannel(channelId)==null) {
            NotificationChannel channel=new NotificationChannel(channelId,"Cue reminders",NotificationManager.IMPORTANCE_HIGH);
            channel.setDescription("Upcoming event reminders");
            channel.enableVibration(row.optBoolean("vibrate",true));
            int resource=c.getResources().getIdentifier("cue_"+sound,"raw",c.getPackageName());
            channel.setSound(CueSoundCache.notification(c,sound,CueSoundCache.duration(row)),
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build());
            manager.createNotificationChannel(channel);
        }
        Intent details=new Intent(Intent.ACTION_VIEW,Uri.parse("cue://open/schedule?meeting="+row.optInt("meeting")),c,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent open=PendingIntent.getActivity(c,row.optInt("id"),details,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        manager.notify("cue-reminder",row.optInt("id"),new NotificationCompat.Builder(c,channelId)
            .setSmallIcon(R.mipmap.ic_launcher).setContentTitle(countdown(row)+" · "+row.optString("title"))
            .setContentText(row.optString("body")).setStyle(new NotificationCompat.BigTextStyle().bigText(row.optString("body")))
            .setCategory(NotificationCompat.CATEGORY_REMINDER).setPriority(NotificationCompat.PRIORITY_HIGH)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE).setContentIntent(open).addAction(0,"Details",open)
            .addAction(0,"Cancel alarm",CueAlarmService.cancelEvent(c,row))
            .setAutoCancel(true).setOnlyAlertOnce(true).build());
    }
}

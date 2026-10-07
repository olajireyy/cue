package app.cue.reminders;

import android.app.*;
import android.content.*;
import android.media.AudioAttributes;
import android.net.Uri;
import androidx.core.app.NotificationCompat;
import org.json.JSONObject;

/** A single notification chime; no alarm service, full-screen Activity or snooze. */
final class CueReminderNotification {
    static void show(Context c, JSONObject row) {
        String sound=row.optString("sound","cue"), channelId="cue-reminders-"+sound+"-v1";
        NotificationManager manager=c.getSystemService(NotificationManager.class);
        if(manager.getNotificationChannel(channelId)==null) {
            NotificationChannel channel=new NotificationChannel(channelId,"Cue reminders",NotificationManager.IMPORTANCE_HIGH);
            channel.setDescription("Upcoming event reminders");
            channel.enableVibration(true);
            int resource=c.getResources().getIdentifier("cue_"+sound,"raw",c.getPackageName());
            channel.setSound("silent".equals(sound)?null:Uri.parse("android.resource://"+c.getPackageName()+"/"+(resource==0?R.raw.cue_cue:resource)),
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build());
            manager.createNotificationChannel(channel);
        }
        Intent details=new Intent(Intent.ACTION_VIEW,Uri.parse("cue://open/schedule?meeting="+row.optInt("meeting")),c,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent open=PendingIntent.getActivity(c,row.optInt("id"),details,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        manager.notify("cue-reminder",row.optInt("id"),new NotificationCompat.Builder(c,channelId)
            .setSmallIcon(R.mipmap.ic_launcher).setContentTitle("Reminder · "+row.optString("title"))
            .setContentText(row.optString("body")).setStyle(new NotificationCompat.BigTextStyle().bigText(row.optString("body")))
            .setCategory(NotificationCompat.CATEGORY_REMINDER).setPriority(NotificationCompat.PRIORITY_HIGH)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE).setContentIntent(open).addAction(0,"Details",open)
            .setAutoCancel(true).setOnlyAlertOnce(true).build());
    }
}

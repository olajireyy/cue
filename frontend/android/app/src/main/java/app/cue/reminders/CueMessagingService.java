package app.cue.reminders;

import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.media.AudioAttributes;
import android.net.Uri;
import android.os.Build;

import androidx.annotation.NonNull;
import androidx.core.app.NotificationCompat;

import com.capacitorjs.plugins.pushnotifications.PushNotificationsPlugin;
import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;

import java.util.Map;

public class CueMessagingService extends FirebaseMessagingService {
    @Override
    public void onMessageReceived(@NonNull RemoteMessage message) {
        PushNotificationsPlugin.sendRemoteMessage(message);
        Map<String, String> data = message.getData();
        String title = data.getOrDefault("title", "Cue reminder");
        String body = data.getOrDefault("body", "Open Cue for details.");
        String type = data.getOrDefault("cue_notification_type", "update");
        if ("alarm_state".equals(type)) {
            if(String.valueOf(CueAlarmStore.read(this).optInt("owner")).equals(data.get("cue_user_id"))) CueAlarmSync.run(this);
            return;
        }
        boolean alarm = "alarm".equals(type);
        // A locally owned alarm already has an offline full-screen path.
        // Keep FCM for alarms this installation has not synchronized yet.
        if (alarm || "reminder".equals(type) || "heads_up".equals(type)) {
            try {
                int alarmId = Integer.parseInt(data.getOrDefault("cue_alarm_id", "0"));
                int owner=CueAlarmStore.read(this).optInt("owner");
                if (data.containsKey("cue_user_id") && Integer.parseInt(data.get("cue_user_id")) != owner) return;
                org.json.JSONObject local=CueAlarmStore.get(this,alarmId);
                long remoteAt=Long.parseLong(data.getOrDefault("cue_alarm_at","0"));
                if (local!=null && local.optLong("at")>=remoteAt &&
                    (local.optBoolean("armed") || !"waiting".equals(local.optString("state")))) return;
                if (remoteAt < System.currentTimeMillis() - 60_000L) return;
                if(remoteAt>0 && data.containsKey("cue_user_id")) {
                    org.json.JSONObject row=new org.json.JSONObject().put("duration",Integer.parseInt(data.getOrDefault("duration","60"))).put("notification_duration",Integer.parseInt(data.getOrDefault("notification_duration","3"))).put("max_retries",Integer.parseInt(data.getOrDefault("max_retries","2"))).put("vibrate",!"false".equals(data.get("vibrate")))
                        .put("kind",type).put("event_at",Long.parseLong(data.getOrDefault("cue_event_at","0"))).put("id",alarmId).put("at",remoteAt)
                        .put("meeting",Integer.parseInt(data.getOrDefault("cue_meeting_id","0")))
                        .put("retries",Integer.parseInt(data.getOrDefault("cue_retry_count","0")))
                        .put("title",data.getOrDefault("cue_event_title",title)).put("body",body)
                        .put("location",data.getOrDefault("cue_event_location",""))
                        .put("source_caption",data.getOrDefault("cue_event_source",""))
                        .put("details",data.getOrDefault("cue_event_details",""))
                        .put("sound",data.getOrDefault("sound","morning"))
                        .put("snooze",Integer.parseInt(data.getOrDefault("snooze_minutes","5")))
                        .put("repeat",!"false".equals(data.get("repeat_chime"))).put("immersive",!"false".equals(data.get("immersive_alarm")));
                    CueSoundCache.prepare(this,new org.json.JSONArray().put(row),null);
                    if(CueAlarmStore.receiveRemote(this,owner,row)) CueAlarmReceiver.deliver(this,alarmId,remoteAt);
                    return;
                }
            } catch (Exception error) { android.util.Log.e("CueAlarm","Remote alarm could not be handled",error); return; }
        }
        int updateId=stableId(data.get("cue_notification_id"));
        int owner=CueAlarmStore.read(this).optInt("owner");
        if(!alarm && (!String.valueOf(owner).equals(data.get("cue_user_id")) || !data.containsKey("cue_notification_id"))) return;
        int sequence=0; try { sequence=Integer.parseInt(data.getOrDefault("cue_notice_sequence","0")); } catch(NumberFormatException ignored) {}
        String noticeKey=CueDiscoveryActions.key(owner,updateId);
        android.content.SharedPreferences rounds=getSharedPreferences("cue_notice_rounds",MODE_PRIVATE);
        if(!alarm && (CueDiscoveryActions.pending(this).contains(noticeKey) || rounds.getInt(noticeKey,-1)>=sequence)) return;
        int id = alarm ? stableId(data.get("cue_alarm_id")) : CueDiscoveryActions.notice(updateId);
        String sound = data.getOrDefault("sound", "cue");
        int soundSeconds;try{soundSeconds=Integer.parseInt(data.getOrDefault("notification_duration","3"));}catch(NumberFormatException e){soundSeconds=3;}
        boolean vibrate=!"false".equals(data.get("vibrate"));
        String channelId = "cue-" + (alarm ? "alarm-" : "updates-") + sound + "-"+soundSeconds+"-"+vibrate+"-v6";
        NotificationManager manager = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        createChannel(manager, channelId, sound, alarm, soundSeconds, vibrate);

        PendingIntent open = appIntent(data.getOrDefault("url", "/schedule"), null, id, alarm);
        NotificationCompat.Builder notification = new NotificationCompat.Builder(this, channelId)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(new NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(open)
            .setAutoCancel(true).setOnlyAlertOnce(sequence==0)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setCategory(alarm ? NotificationCompat.CATEGORY_ALARM : NotificationCompat.CATEGORY_REMINDER)
            .setColor(Color.rgb(13, 148, 136));

        if (alarm) {
            notification.setOngoing(true).setFullScreenIntent(open, true);
            String minutes = data.getOrDefault("snooze_minutes", "5");
            String alarmId = data.getOrDefault("cue_alarm_id", String.valueOf(id));
            notification.addAction(0, "Snooze " + minutes + "m", appIntent("/schedule?alarm=" + alarmId + "&minutes=" + minutes, "snooze", id + 100000, true));
            notification.addAction(0, "Dismiss", appIntent("/schedule?alarm=" + alarmId, "dismiss", id + 200000, true));
        } else if ("detected".equals(type)) {
            String meetingId = data.getOrDefault("cue_meeting_id", String.valueOf(id));
            notification.addAction(0, "Approve", CueDiscoveryActions.action(this,owner,updateId,"approve"));
            notification.addAction(0, "Review", open);
            notification.addAction(0, "Dismiss", CueDiscoveryActions.action(this,owner,updateId,"dismiss"));
        }
        if("alarm_set".equals(type)) {
            notification.addAction(0,"Dismiss alarm",CueDiscoveryActions.action(this,owner,updateId,"dismiss"));
            notification.addAction(0,"Details",open);
        }
        if("needs_review".equals(type)) {
            notification.addAction(0,"Review",open);
            notification.addAction(0,"Dismiss",CueDiscoveryActions.action(this,owner,updateId,"dismiss"));
        }
        manager.notify(id, notification.build());
        if(!alarm) { CueDiscoveryActions.remember(this,owner,updateId); rounds.edit().putInt(noticeKey,sequence).apply(); }
    }

    @Override
    public void onNewToken(@NonNull String token) {
        PushNotificationsPlugin.onNewToken(token);
    }

    private PendingIntent appIntent(String path, String action, int requestCode, boolean fullScreen) {
        Uri.Builder uri = Uri.parse("cue://open" + path).buildUpon();
        if (action != null) uri.appendQueryParameter("action", action);
        Intent intent = new Intent(Intent.ACTION_VIEW, uri.build(), this, MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra("cue_full_screen_alarm", fullScreen);
        return PendingIntent.getActivity(this, requestCode, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private void createChannel(NotificationManager manager, String id, String sound, boolean alarm, int seconds, boolean vibrate) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || manager.getNotificationChannel(id) != null) return;
        NotificationChannel channel = new NotificationChannel(id, alarm ? "Cue alarm" : "Cue updates", NotificationManager.IMPORTANCE_HIGH);
        channel.setDescription(alarm ? "Full-screen meeting alarms" : "Meeting detection updates");
        channel.enableVibration(vibrate);
        channel.setLockscreenVisibility(NotificationCompat.VISIBILITY_PUBLIC);
        if ("silent".equals(sound)) {
            channel.setSound(null, null);
        } else {
            int resource = getResources().getIdentifier("cue_" + sound, "raw", getPackageName());
            if (resource == 0) resource = R.raw.cue_cue;
            AudioAttributes attributes = new AudioAttributes.Builder().setUsage(alarm ? AudioAttributes.USAGE_ALARM : AudioAttributes.USAGE_NOTIFICATION).build();
            channel.setSound(CueSoundCache.notification(this,sound,seconds), attributes);
        }
        manager.createNotificationChannel(channel);
    }

    private int stableId(String raw) {
        try { return Math.max(1, Integer.parseInt(raw)); }
        catch (Exception ignored) { return Math.abs((raw == null ? String.valueOf(System.nanoTime()) : raw).hashCode()); }
    }
}

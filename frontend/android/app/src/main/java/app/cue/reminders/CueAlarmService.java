package app.cue.reminders;

import android.app.*;
import android.content.*;
import android.media.*;
import android.net.Uri;
import android.os.*;
import androidx.core.app.NotificationCompat;
import org.json.JSONObject;

/** A single foreground ringing service queues simultaneous alarms. */
public class CueAlarmService extends Service {
    private static CueAlarmService running;
    static final int NOTICE=47001;
    private static final String CHANNEL="cue-device-alarm-v1";
    private MediaPlayer player;
    private Vibrator vibrator;
    private AudioManager audio;
    private AudioFocusRequest focus;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private String playing="";
    private final Runnable quiet=() -> {
        JSONObject row=CueAlarmStore.ringing(this);
        stopSound();
        if(row!=null) try { CueAlarmStore.timeout(this,row.optInt("id"),row.optLong("at")); }
        catch(Exception e) { android.util.Log.e("CueAlarm","Could not save missed alarm",e); }
    };
    private final Runnable reconcile=new Runnable() { public void run() {
        CueAlarmSync.request(CueAlarmService.this); handler.postDelayed(this,15000);
    }};

    public static void refresh(Context c) {
        CueAlarmService service=running;
        if(service!=null) service.handler.post(service::showNext);
        else if(CueAlarmStore.ringing(c)==null) c.getSystemService(NotificationManager.class).cancel(NOTICE);
    }
    @Override public void onCreate() { super.onCreate(); running=this; handler.post(reconcile); }
    @Override public int onStartCommand(Intent intent,int flags,int startId) { showNext(); return START_NOT_STICKY; }
    @Override public IBinder onBind(Intent intent) { return null; }
    static PendingIntent open(Context c,JSONObject row) {
        Intent intent=new Intent(c,CueAlarmActivity.class).setFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra("id",row.optInt("id")).putExtra("at",row.optLong("at"));
        return PendingIntent.getActivity(c,row.optInt("id"),intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static PendingIntent action(Context c,JSONObject row,boolean snooze) {
        Intent intent=new Intent(c,CueAlarmActionReceiver.class).setData(Uri.parse("cue-action://"+(snooze?"snooze":"dismiss")+"/"+row.optInt("id")+"/"+row.optLong("at")))
            .putExtra("id",row.optInt("id")).putExtra("at",row.optLong("at")).putExtra("snooze",snooze);
        return PendingIntent.getBroadcast(c,0,intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static PendingIntent cancelEvent(Context c,JSONObject row) {
        Intent intent=new Intent(c,CueAlarmActionReceiver.class).setData(Uri.parse("cue-action://cancel-event/"+row.optInt("id")+"/"+row.optLong("at")))
            .putExtra("id",row.optInt("id")).putExtra("at",row.optLong("at")).putExtra("cancel_event",true);
        return PendingIntent.getBroadcast(c,0,intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static Notification notification(Context context,JSONObject row) {
        NotificationManager manager=context.getSystemService(NotificationManager.class);
        if(Build.VERSION.SDK_INT>=26) {
            NotificationChannel channel=new NotificationChannel(CHANNEL,"Device alarms",NotificationManager.IMPORTANCE_HIGH);
            channel.setSound(null,null); channel.setLockscreenVisibility(Notification.VISIBILITY_PRIVATE); manager.createNotificationChannel(channel);
        }
        boolean headsUp="heads_up".equals(row.optString("kind"));
        NotificationCompat.Builder builder = new NotificationCompat.Builder(context,CHANNEL).setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle((headsUp?CueReminderNotification.countdown(row)+" · ":"")+row.optString("title","Cue alarm")).setContentText(row.optString("body"))
            .setStyle(new NotificationCompat.BigTextStyle().bigText(row.optString("body")))
            .setAutoCancel(false)
            .setCategory(NotificationCompat.CATEGORY_ALARM).setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE).setOngoing(true).setOnlyAlertOnce(true)
            .setContentIntent(open(context,row)).setFullScreenIntent(row.optBoolean("immersive",true)?open(context,row):null,true)
            ;
        if(!headsUp) builder.addAction(0,"Snooze "+row.optInt("snooze",5)+"m",action(context,row,true));
        builder.addAction(0,headsUp?"Got it":"Dismiss",action(context,row,false));
        if(headsUp) builder.addAction(0,"Cancel alarm",cancelEvent(context,row));
        return builder.addAction(0,"Details",PendingIntent.getActivity(context,row.optInt("id")+200000,
                new Intent(Intent.ACTION_VIEW,Uri.parse("cue://open/schedule?meeting="+row.optInt("meeting")),context,MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE)).build();
    }
    private void showNext() {
        JSONObject row=CueAlarmStore.ringing(this);
        if(row==null) { stopForeground(true); stopSelf(); return; }
        startForeground(NOTICE,notification(this,row));
        String key=row.optInt("id")+":"+row.optLong("at");
        if(key.equals(playing)) return;
        stopSound(); playing=key;
        if(!"silent".equals(row.optString("sound"))) {
            try {
                audio=getSystemService(AudioManager.class);
                AudioAttributes attributes=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
                if(Build.VERSION.SDK_INT>=26) { focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(attributes).build(); audio.requestAudioFocus(focus); }
                int resource=getResources().getIdentifier("cue_"+row.optString("sound","morning"),"raw",getPackageName());
                if(resource==0) resource=R.raw.cue_morning;
                player=new MediaPlayer(); player.setAudioAttributes(attributes);
                player.setDataSource(this,row.optString("sound").startsWith("custom_")?CueSoundCache.ensure(this,row.optString("sound"),10):Uri.parse("android.resource://"+getPackageName()+"/"+resource));
                player.setWakeMode(this,PowerManager.PARTIAL_WAKE_LOCK);
                player.setLooping(row.optBoolean("repeat",true)); player.prepare(); player.start();
            } catch(Exception e) { android.util.Log.e("CueAlarm","Alarm sound unavailable",e); stopSound(); }
        }
        if(row.optBoolean("vibrate",true)) {
            vibrator=(Vibrator)getSystemService(VIBRATOR_SERVICE);
            int vibrationRepeat=row.optBoolean("repeat",true)?0:-1;
            if(Build.VERSION.SDK_INT>=26) vibrator.vibrate(VibrationEffect.createWaveform(new long[]{0,500,700},vibrationRepeat));
            else vibrator.vibrate(new long[]{0,500,700},vibrationRepeat);
        }
        handler.postDelayed(quiet,Math.max(5,Math.min(120,row.optInt("duration",60)))*1000L);
    }
    private void stopSound() {
        handler.removeCallbacks(quiet);
        if(player!=null) { player.release(); player=null; }
        if(vibrator!=null) { vibrator.cancel(); vibrator=null; }
        if(audio!=null && focus!=null && Build.VERSION.SDK_INT>=26) audio.abandonAudioFocusRequest(focus);
        focus=null;
    }
    @Override public void onDestroy() { handler.removeCallbacks(reconcile); stopSound(); if(running==this) running=null; super.onDestroy(); }
}

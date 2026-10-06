package app.cue.reminders;

import android.content.*;

public class CueAlarmActionReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context,Intent intent) {
        try { CueAlarmStore.act(context,intent.getIntExtra("id",0),intent.getLongExtra("at",0),intent.getBooleanExtra("snooze",false)); }
        catch(Exception e) { android.util.Log.e("CueAlarm","Alarm action was not saved",e); }
    }
}

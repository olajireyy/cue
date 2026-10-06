package app.cue.reminders;

import android.app.Activity;
import android.content.*;
import android.graphics.Color;
import android.os.*;
import android.view.*;
import android.widget.*;
import androidx.core.content.ContextCompat;
import org.json.JSONObject;

/** Native lock-screen surface. Does not load a WebView or require a server. */
public class CueAlarmActivity extends Activity {
    private final BroadcastReceiver changed=new BroadcastReceiver() {
        @Override public void onReceive(Context c,Intent i) { draw(); }
    };
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        androidx.core.view.WindowCompat.setDecorFitsSystemWindows(getWindow(),false);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if(Build.VERSION.SDK_INT>=27) { setShowWhenLocked(true); setTurnScreenOn(true); }
        else getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED|WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON);
        ContextCompat.registerReceiver(this,changed,new IntentFilter("app.cue.ALARM_CHANGED"),ContextCompat.RECEIVER_NOT_EXPORTED);
        draw();
    }
    @Override protected void onNewIntent(Intent intent) { super.onNewIntent(intent); setIntent(intent); draw(); }
    @Override protected void onResume() {
        super.onResume();
        if(CueAlarmStore.ringing(this)!=null) {
            try { ContextCompat.startForegroundService(this,new Intent(this,CueAlarmService.class)); }
            catch(RuntimeException error) { android.util.Log.w("CueAlarm","Ringing service unavailable",error); }
        }
    }
    private void draw() {
        JSONObject row=CueAlarmStore.ringing(this);
        if(row==null) { finish(); return; }
        LinearLayout content=new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL); content.setGravity(Gravity.CENTER);
        int pad=(int)(24*getResources().getDisplayMetrics().density); content.setPadding(pad,pad*2,pad,pad*2);
        content.setBackgroundColor(Color.rgb(7,28,25));
        label(content,"CUE ALARM",16); label(content,row.optString("title","Reminder"),30); label(content,row.optString("body"),18);
        button(content,"↻",row,true);
        button(content,"✕",row,false);
        Button details=new Button(this); details.setText("Details"); content.addView(details);
        details.setOnClickListener(view -> {
            Intent intent=new Intent(this,MainActivity.class).setAction(Intent.ACTION_VIEW)
                .setData(android.net.Uri.parse("cue://open/schedule?meeting="+row.optInt("meeting")))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP);
            if(Build.VERSION.SDK_INT>=26 && getSystemService(android.app.KeyguardManager.class).isKeyguardLocked()) {
                getSystemService(android.app.KeyguardManager.class).requestDismissKeyguard(this,new android.app.KeyguardManager.KeyguardDismissCallback() {
                    @Override public void onDismissSucceeded() { startActivity(intent); }
                });
            } else startActivity(intent);
        });
        ScrollView scroll=new ScrollView(this); scroll.setFillViewport(true); scroll.addView(content); setContentView(scroll);
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(scroll,(view,insets)-> {
            androidx.core.graphics.Insets bars=insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemBars() | androidx.core.view.WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left,bars.top,bars.right,bars.bottom); return androidx.core.view.WindowInsetsCompat.CONSUMED;
        });
        androidx.core.view.ViewCompat.requestApplyInsets(scroll);
    }
    private void label(LinearLayout parent,String text,int size) {
        TextView label=new TextView(this); label.setText(text); label.setTextColor(Color.WHITE); label.setTextSize(size); label.setGravity(Gravity.CENTER); label.setPadding(0,16,0,16); parent.addView(label);
    }
    private void button(LinearLayout parent,String title,JSONObject row,boolean snooze) {
        Button button=new Button(this); button.setText(title); button.setContentDescription(snooze?"Snooze alarm":"Dismiss alarm"); button.setAllCaps(false); button.setTextSize(18);
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.WRAP_CONTENT); params.topMargin=16; parent.addView(button,params);
        button.setOnClickListener(view -> {
            try { CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),snooze); draw(); }
            catch(Exception e) { Toast.makeText(this,"Could not save the alarm action. Please retry.",Toast.LENGTH_LONG).show(); }
        });
    }
    @Override protected void onDestroy() { unregisterReceiver(changed); super.onDestroy(); }
}

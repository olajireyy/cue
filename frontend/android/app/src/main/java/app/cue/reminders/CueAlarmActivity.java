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
    private int dp(float value) { return (int)(value*getResources().getDisplayMetrics().density); }
    private android.graphics.drawable.GradientDrawable surface(String color,int radius) {
        android.graphics.drawable.GradientDrawable shape=new android.graphics.drawable.GradientDrawable();
        shape.setColor(Color.parseColor(color)); shape.setCornerRadius(dp(radius)); return shape;
    }
    private TextView text(LinearLayout parent,String value,int size,String color,boolean bold) {
        TextView view=new TextView(this); view.setText(value); view.setTextSize(size); view.setTextColor(Color.parseColor(color));
        view.setFontFeatureSettings("kern"); view.setGravity(Gravity.CENTER);
        view.setTypeface(android.graphics.Typeface.create(bold?"sans-serif-medium":"sans-serif",0));
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2); params.bottomMargin=dp(12);
        parent.addView(view,params); return view;
    }
    private void draw() {
        JSONObject row=CueAlarmStore.ringing(this);
        if(row==null) { finish(); return; }
        getWindow().setStatusBarColor(Color.parseColor("#0C171B"));
        getWindow().setNavigationBarColor(Color.parseColor("#0C171B"));
        androidx.core.view.WindowInsetsControllerCompat controller=new androidx.core.view.WindowInsetsControllerCompat(getWindow(),getWindow().getDecorView());
        controller.setAppearanceLightStatusBars(false); controller.setAppearanceLightNavigationBars(false);
        LinearLayout content=new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL); content.setGravity(Gravity.CENTER);
        content.setPadding(dp(28),dp(32),dp(28),dp(32));
        content.setBackground(new android.graphics.drawable.GradientDrawable(android.graphics.drawable.GradientDrawable.Orientation.TL_BR,
            new int[]{Color.parseColor("#153935"),Color.parseColor("#0C171B"),Color.parseColor("#101D27")}));
        TextView brand=text(content,"cue",26,"#A6E5D5",true); brand.setLetterSpacing(0.08f);
        boolean headsUp="heads_up".equals(row.optString("kind"));
        TextView state=text(content,headsUp?CueReminderNotification.countdown(row):"ALARM · NOW",12,"#D8B775",true); state.setLetterSpacing(0.18f); state.setPadding(0,dp(20),0,0);
        TextClock clock=new TextClock(this); clock.setFormat12Hour("h:mm"); clock.setFormat24Hour("HH:mm");
        clock.setTextColor(Color.WHITE); clock.setTextSize(64); clock.setGravity(Gravity.CENTER);
        clock.setTypeface(android.graphics.Typeface.create("sans-serif-light",0)); content.addView(clock,new LinearLayout.LayoutParams(-1,-2));
        text(content,android.text.format.DateFormat.format("EEE, d MMM",System.currentTimeMillis()).toString(),14,"#9BB5B4",false);

        LinearLayout card=new LinearLayout(this); card.setOrientation(LinearLayout.VERTICAL); card.setPadding(dp(22),dp(24),dp(22),dp(16));
        card.setBackground(surface("#203936",26));
        LinearLayout.LayoutParams cardParams=new LinearLayout.LayoutParams(-1,-2); cardParams.topMargin=dp(20); cardParams.bottomMargin=dp(24); content.addView(card,cardParams);
        text(card,row.optString("title","Reminder"),28,"#F2F8F5",true);
        String body=row.optString("body","").trim();
        if(!body.isEmpty()) text(card,body,16,"#C0D4D0",false);
        TextView details=text(card,"Details  →",14,"#97E5CF",true);
        details.setMinHeight(dp(48)); details.setBackground(surface("#2C4943",14));
        details.setContentDescription("Open full event details in Cue"); details.setFocusable(true);
        details.setOnClickListener(view -> openDetails(row));

        text(content,headsUp?"Your alarm stays set for the event time":"Snooze for "+row.optInt("snooze",5)+" minutes, or dismiss",13,"#A6BFBA",false);
        LinearLayout actions=new LinearLayout(this); actions.setGravity(Gravity.CENTER); actions.setOrientation(LinearLayout.HORIZONTAL);
        content.addView(actions,new LinearLayout.LayoutParams(-1,dp(108)));
        if(headsUp) {
            Button gotIt=new Button(this); gotIt.setText("Got it"); gotIt.setTextColor(Color.parseColor("#0C171B")); gotIt.setBackground(surface("#9EE3CB",24));
            actions.addView(gotIt,new LinearLayout.LayoutParams(-1,dp(60)));
            gotIt.setOnClickListener(view -> {try {CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),false);draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        } else { actionButton(actions,row,true); actionButton(actions,row,false); }
        if(headsUp) {
            TextView cancel=text(content,"Cancel alarm",14,"#A6BFBA",false); cancel.setMinHeight(dp(48)); cancel.setFocusable(true);
            cancel.setOnClickListener(view -> {try {CueAlarmStore.cancelEvent(this,row.optInt("id"),row.optLong("at"));draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        }
        text(content,"Your alarm works without a connection",12,"#78968F",false);
        ScrollView scroll=new ScrollView(this); scroll.setBackgroundColor(Color.parseColor("#0C171B")); scroll.setFillViewport(true); scroll.addView(content); setContentView(scroll);
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(scroll,(view,insets)-> {
            androidx.core.graphics.Insets bars=insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemBars() | androidx.core.view.WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left,bars.top,bars.right,bars.bottom); return androidx.core.view.WindowInsetsCompat.CONSUMED;
        });
        androidx.core.view.ViewCompat.requestApplyInsets(scroll);
    }
    private void openDetails(JSONObject row) {
        Intent intent=new Intent(this,MainActivity.class).setAction(Intent.ACTION_VIEW)
            .setData(android.net.Uri.parse("cue://open/schedule?meeting="+row.optInt("meeting")))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        android.app.KeyguardManager keyguard=getSystemService(android.app.KeyguardManager.class);
        if(Build.VERSION.SDK_INT>=26 && keyguard.isKeyguardLocked()) {
            keyguard.requestDismissKeyguard(this,new android.app.KeyguardManager.KeyguardDismissCallback() {
                @Override public void onDismissSucceeded() { startActivity(intent); }
            });
        } else startActivity(intent);
    }
    private void actionButton(LinearLayout parent,JSONObject row,boolean snooze) {
        View button=new View(this) {
            private final android.graphics.Paint paint=new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(android.graphics.Canvas canvas) {
                super.onDraw(canvas); canvas.save(); canvas.translate(getWidth()/2f,getHeight()/2f);
                paint.setColor(Color.parseColor(snooze?"#F1CC82":"#102B25")); paint.setStyle(android.graphics.Paint.Style.STROKE);
                paint.setStrokeWidth(dp(2.5f)); paint.setStrokeCap(android.graphics.Paint.Cap.ROUND); paint.setStrokeJoin(android.graphics.Paint.Join.ROUND);
                if(snooze) {
                    float r=dp(13); canvas.drawCircle(0,0,r,paint); canvas.drawLine(0,-dp(7),0,0,paint); canvas.drawLine(0,0,dp(6),dp(3),paint);
                    canvas.drawLine(-dp(14),-dp(14),-dp(9),-dp(18),paint); canvas.drawLine(dp(9),-dp(18),dp(14),-dp(14),paint);
                } else {
                    canvas.drawLine(-dp(10),-dp(10),dp(10),dp(10),paint); canvas.drawLine(dp(10),-dp(10),-dp(10),dp(10),paint);
                }
                canvas.restore();
            }
            @Override public CharSequence getAccessibilityClassName() { return Button.class.getName(); }
        };
        button.setContentDescription(snooze?"Snooze alarm for "+row.optInt("snooze",5)+" minutes":"Dismiss alarm");
        button.setFocusable(true); button.setClickable(true);
        button.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(Color.parseColor("#40808080")),
            surface(snooze?"#3B3930":"#9EE3CB",40),null));
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(dp(80),dp(80)); params.setMargins(dp(12),0,dp(12),dp(16)); parent.addView(button,params);
        button.setOnClickListener(view -> {
            try { CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),snooze); draw(); }
            catch(Exception e) { Toast.makeText(this,"Could not save the alarm action. Please retry.",Toast.LENGTH_LONG).show(); }
        });
    }
    @Override protected void onDestroy() { unregisterReceiver(changed); super.onDestroy(); }
}

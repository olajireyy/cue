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
        getWindow().setStatusBarColor(Color.parseColor("#F4F8F5"));
        getWindow().setNavigationBarColor(Color.parseColor("#F4F8F5"));
        androidx.core.view.WindowInsetsControllerCompat controller=new androidx.core.view.WindowInsetsControllerCompat(getWindow(),getWindow().getDecorView());
        controller.setAppearanceLightStatusBars(true); controller.setAppearanceLightNavigationBars(true);
        LinearLayout content=new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL); content.setGravity(Gravity.CENTER);
        content.setPadding(dp(24),dp(40),dp(24),dp(40));
        content.setBackgroundColor(Color.parseColor("#F4F8F5"));
        LinearLayout header=new LinearLayout(this); header.setOrientation(LinearLayout.HORIZONTAL); header.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams headerParams=new LinearLayout.LayoutParams(-1,dp(40)); headerParams.bottomMargin=dp(34); content.addView(header,headerParams);
        TextView brand=new TextView(this); brand.setText("cue"); brand.setTextSize(24); brand.setTextColor(Color.parseColor("#173C3A"));
        brand.setTypeface(android.graphics.Typeface.create("sans-serif",android.graphics.Typeface.BOLD));
        header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
        TextClock clock=new TextClock(this); clock.setFormat12Hour("h:mm a"); clock.setFormat24Hour("HH:mm");
        clock.setTextColor(Color.parseColor("#49635F")); clock.setTextSize(18);
        clock.setTypeface(android.graphics.Typeface.create("sans-serif-medium",0));
        header.addView(clock,new LinearLayout.LayoutParams(-2,-2));
        boolean headsUp="heads_up".equals(row.optString("kind"));
        TextView state=text(content,headsUp?CueReminderNotification.countdown(row):"ALARM NOW",12,"#087F73",true);
        state.setGravity(Gravity.START|Gravity.CENTER_VERTICAL); state.setLetterSpacing(0.12f);
        LinearLayout.LayoutParams stateParams=(LinearLayout.LayoutParams)state.getLayoutParams(); stateParams.bottomMargin=dp(16); state.setLayoutParams(stateParams);

        LinearLayout card=new LinearLayout(this); card.setOrientation(LinearLayout.VERTICAL); card.setPadding(dp(22),dp(24),dp(22),dp(16));
        card.setBackground(surface("#FFFFFF",24)); card.setElevation(dp(5));
        LinearLayout.LayoutParams cardParams=new LinearLayout.LayoutParams(-1,-2); cardParams.bottomMargin=dp(20); content.addView(card,cardParams);
        TextView title=text(card,row.optString("title","Cue alarm"),30,"#173C3A",true);
        title.setGravity(Gravity.START); title.setMaxLines(3); title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        String source=row.optString("source_caption","").trim();
        if(!source.isEmpty()) {
            TextView caption=text(card,source,14,"#60736F",false); caption.setGravity(Gravity.START);
            caption.setMaxLines(2); caption.setEllipsize(android.text.TextUtils.TruncateAt.END);
        }
        long eventAt=row.optLong("event_at"); if(eventAt<=0) eventAt=row.optLong("at");
        TextView when=text(card,android.text.format.DateFormat.format("EEE, d MMM · h:mm a",eventAt).toString(),16,"#49635F",true);
        when.setGravity(Gravity.START);
        String place=row.optString("location","").trim();
        if(!place.isEmpty()) {
            TextView location=text(card,place,14,"#60736F",false); location.setGravity(Gravity.START);
            location.setMaxLines(2); location.setEllipsize(android.text.TextUtils.TruncateAt.END);
        }
        TextView details=text(card,"Details  →",14,"#087F73",true);
        details.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
        details.setContentDescription("Open full event details in Cue"); details.setFocusable(true);
        details.setOnClickListener(view -> openDetails(row));

        LinearLayout actions=new LinearLayout(this); actions.setGravity(Gravity.CENTER); actions.setOrientation(LinearLayout.HORIZONTAL);
        content.addView(actions,new LinearLayout.LayoutParams(-1,dp(96)));
        if(headsUp) {
            Button gotIt=new Button(this); gotIt.setText("Got it"); gotIt.setAllCaps(false);
            gotIt.setTextSize(17); gotIt.setTextColor(Color.WHITE); gotIt.setBackground(surface("#0B9587",18));
            actions.addView(gotIt,new LinearLayout.LayoutParams(-1,dp(60)));
            gotIt.setOnClickListener(view -> {try {CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),false);draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        } else { actionButton(actions,row,true); actionButton(actions,row,false); }
        if(headsUp) {
            TextView cancel=text(content,"Cancel alarm",14,"#60736F",false); cancel.setMinHeight(dp(48)); cancel.setFocusable(true);
            cancel.setOnClickListener(view -> {try {CueAlarmStore.cancelEvent(this,row.optInt("id"),row.optLong("at"));draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        }
        ScrollView scroll=new ScrollView(this); scroll.setBackgroundColor(Color.parseColor("#F4F8F5")); scroll.setFillViewport(true); scroll.addView(content); setContentView(scroll);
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
                super.onDraw(canvas);
                paint.setColor(Color.parseColor(snooze?"#087F73":"#FFFFFF")); paint.setStyle(android.graphics.Paint.Style.FILL);
                paint.setTypeface(android.graphics.Typeface.create("sans-serif",android.graphics.Typeface.BOLD));
                paint.setTextSize(dp(snooze?23:34));
                String label=snooze?"Zzz":"×";
                android.graphics.Paint.FontMetrics metrics=paint.getFontMetrics();
                canvas.drawText(label,(getWidth()-paint.measureText(label))/2f,getHeight()/2f-(metrics.ascent+metrics.descent)/2f,paint);
            }
            @Override public CharSequence getAccessibilityClassName() { return Button.class.getName(); }
        };
        button.setContentDescription(snooze?"Snooze alarm for "+row.optInt("snooze",5)+" minutes":"Dismiss alarm");
        button.setFocusable(true); button.setClickable(true);
        button.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(Color.parseColor("#40808080")),
            surface(snooze?"#FFFFFF":"#0B9587",40),null));
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(dp(80),dp(80)); params.setMargins(dp(20),0,dp(20),dp(16)); parent.addView(button,params);
        button.setOnClickListener(view -> {
            try { CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),snooze); draw(); }
            catch(Exception e) { Toast.makeText(this,"Could not save the alarm action. Please retry.",Toast.LENGTH_LONG).show(); }
        });
    }
    @Override protected void onDestroy() { unregisterReceiver(changed); super.onDestroy(); }
}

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
    private android.graphics.drawable.GradientDrawable gradient(String first,String second,int radius) {
        android.graphics.drawable.GradientDrawable shape=new android.graphics.drawable.GradientDrawable(
            android.graphics.drawable.GradientDrawable.Orientation.TL_BR,
            new int[]{Color.parseColor(first),Color.parseColor(second)});
        shape.setCornerRadius(dp(radius)); return shape;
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
        getWindow().setStatusBarColor(Color.parseColor("#EAF5F0"));
        getWindow().setNavigationBarColor(Color.parseColor("#EAF5F0"));
        androidx.core.view.WindowInsetsControllerCompat controller=new androidx.core.view.WindowInsetsControllerCompat(getWindow(),getWindow().getDecorView());
        controller.setAppearanceLightStatusBars(true); controller.setAppearanceLightNavigationBars(true);
        LinearLayout content=new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL); content.setGravity(Gravity.TOP);
        content.setPadding(dp(26),dp(30),dp(26),dp(34));
        content.setBackground(gradient("#FFFFFF","#EFF9F3",30));
        LinearLayout header=new LinearLayout(this); header.setOrientation(LinearLayout.HORIZONTAL); header.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams headerParams=new LinearLayout.LayoutParams(-1,dp(40)); headerParams.bottomMargin=dp(54); content.addView(header,headerParams);
        TextView brand=new TextView(this); brand.setText("cue"); brand.setTextSize(24); brand.setTextColor(Color.parseColor("#173C3A"));
        brand.setTypeface(android.graphics.Typeface.create("sans-serif",android.graphics.Typeface.BOLD));
        header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
        TextClock clock=new TextClock(this); clock.setFormat12Hour("h:mm a"); clock.setFormat24Hour("HH:mm");
        clock.setTextColor(Color.parseColor("#49635F")); clock.setTextSize(18);
        clock.setTypeface(android.graphics.Typeface.create("sans-serif-medium",0));
        header.addView(clock,new LinearLayout.LayoutParams(-2,-2));
        boolean headsUp="heads_up".equals(row.optString("kind"));
        View icon=new View(this) {
            private final android.graphics.Paint paint=new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(android.graphics.Canvas canvas) {
                super.onDraw(canvas);
                paint.setColor(Color.parseColor("#087F73")); paint.setStyle(android.graphics.Paint.Style.STROKE);
                paint.setStrokeWidth(dp(2.3f)); paint.setStrokeCap(android.graphics.Paint.Cap.ROUND);
                android.graphics.RectF bell=new android.graphics.RectF(dp(18),dp(18),dp(46),dp(47));
                canvas.drawArc(bell,195,150,false,paint);
                canvas.drawLine(dp(17),dp(45),dp(47),dp(45),paint);
                canvas.drawArc(new android.graphics.RectF(dp(28),dp(45),dp(36),dp(52)),0,180,false,paint);
            }
        };
        icon.setBackground(gradient("#DDF4E9","#FFF3D7",18));
        LinearLayout.LayoutParams iconParams=new LinearLayout.LayoutParams(dp(64),dp(64)); iconParams.bottomMargin=dp(32); content.addView(icon,iconParams);
        TextView state=text(content,headsUp?CueReminderNotification.countdown(row).toUpperCase():"ALARM NOW",12,"#087F73",true);
        state.setGravity(Gravity.START|Gravity.CENTER_VERTICAL); state.setLetterSpacing(0.12f);
        LinearLayout.LayoutParams stateParams=(LinearLayout.LayoutParams)state.getLayoutParams(); stateParams.bottomMargin=dp(12); state.setLayoutParams(stateParams);

        TextView title=text(content,row.optString("title","Cue alarm"),34,"#173C3A",true);
        title.setGravity(Gravity.START); title.setMaxLines(4); title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        String source=row.optString("source_caption","").trim();
        if(!source.isEmpty()) {
            TextView caption=text(content,source,14,"#60736F",false); caption.setGravity(Gravity.START);
            caption.setMaxLines(2); caption.setEllipsize(android.text.TextUtils.TruncateAt.END);
        }
        long eventAt=row.optLong("event_at"); if(eventAt<=0) eventAt=row.optLong("at");
        TextView when=text(content,android.text.format.DateFormat.format("EEE, d MMM · h:mm a",eventAt).toString(),16,"#49635F",true);
        when.setGravity(Gravity.START);
        LinearLayout.LayoutParams whenParams=(LinearLayout.LayoutParams)when.getLayoutParams(); whenParams.topMargin=dp(12); when.setLayoutParams(whenParams);

        content.addView(new View(this),new LinearLayout.LayoutParams(1,0,1));
        LinearLayout utility=new LinearLayout(this); utility.setOrientation(LinearLayout.HORIZONTAL); utility.setGravity(Gravity.CENTER_VERTICAL);
        content.addView(utility,new LinearLayout.LayoutParams(-1,dp(50)));
        TextView details=new TextView(this); details.setText("Details  ⌄"); details.setTextSize(14);
        details.setTextColor(Color.parseColor("#087F73")); details.setTypeface(android.graphics.Typeface.create("sans-serif-medium",0));
        details.setGravity(Gravity.START|Gravity.CENTER_VERTICAL); details.setContentDescription("Show saved event message");
        details.setFocusable(true); details.setClickable(true);
        utility.addView(details,new LinearLayout.LayoutParams(0,-1,1));
        if(headsUp) {
            TextView cancel=new TextView(this); cancel.setText("Cancel alarm"); cancel.setTextSize(14);
            cancel.setTextColor(Color.parseColor("#60736F")); cancel.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
            cancel.setFocusable(true); cancel.setClickable(true); utility.addView(cancel,new LinearLayout.LayoutParams(-2,-1));
            cancel.setOnClickListener(view -> {try {CueAlarmStore.cancelEvent(this,row.optInt("id"),row.optLong("at"));draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        }
        String place=row.optString("location","").trim();
        String message=row.optString("details","").trim();
        String detailsBody=(message.isEmpty()?"":message)+(place.isEmpty()?"":(message.isEmpty()?"":"\n\n")+"Location: "+place);
        if(detailsBody.isEmpty()) detailsBody="No other details were saved for this event.";
        TextView detailPanel=new TextView(this); detailPanel.setText(detailsBody); detailPanel.setTextSize(14);
        detailPanel.setTextColor(Color.parseColor("#173C3A")); detailPanel.setPadding(dp(18),dp(18),dp(18),dp(18));
        detailPanel.setBackground(surface("#FFFFFF",18)); detailPanel.setVisibility(View.GONE);
        LinearLayout.LayoutParams detailParams=new LinearLayout.LayoutParams(-1,-2); detailParams.bottomMargin=dp(16); content.addView(detailPanel,detailParams);
        details.setOnClickListener(view -> {boolean open=detailPanel.getVisibility()!=View.VISIBLE; detailPanel.setVisibility(open?View.VISIBLE:View.GONE); details.setText(open?"Hide details  ⌃":"Details  ⌄");});

        LinearLayout actions=new LinearLayout(this); actions.setGravity(Gravity.CENTER); actions.setOrientation(LinearLayout.HORIZONTAL);
        content.addView(actions,new LinearLayout.LayoutParams(-1,dp(96)));
        if(headsUp) {
            Button gotIt=new Button(this); gotIt.setText("Got it"); gotIt.setAllCaps(false);
            gotIt.setTextSize(17); gotIt.setTextColor(Color.WHITE); gotIt.setBackground(surface("#0B9587",18));
            actions.addView(gotIt,new LinearLayout.LayoutParams(-1,dp(60)));
            gotIt.setOnClickListener(view -> {try {CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),false);draw();} catch(Exception e) {Toast.makeText(this,"Please try again",Toast.LENGTH_SHORT).show();}});
        } else {
            int initialSnooze=row.optInt("snooze",5);
            if(initialSnooze<=0) initialSnooze=5;
            final int[] snoozeMins=new int[]{initialSnooze};

            LinearLayout stepper=new LinearLayout(this);
            stepper.setOrientation(LinearLayout.HORIZONTAL);
            stepper.setGravity(Gravity.CENTER);
            stepper.setBackground(surface("#FFFFFF",20));
            LinearLayout.LayoutParams stepperParams=new LinearLayout.LayoutParams(-2,dp(42));
            stepperParams.gravity=Gravity.CENTER_HORIZONTAL;
            stepperParams.bottomMargin=dp(12);
            content.addView(stepper,content.indexOfChild(actions),stepperParams);

            TextView minus=new TextView(this);
            minus.setText("−"); minus.setTextSize(22); minus.setTextColor(Color.parseColor("#087F73"));
            minus.setGravity(Gravity.CENTER); minus.setPadding(dp(16),0,dp(14),0);
            minus.setTypeface(android.graphics.Typeface.create("sans-serif",android.graphics.Typeface.BOLD));
            minus.setContentDescription("Decrease snooze minutes");
            stepper.addView(minus,new LinearLayout.LayoutParams(-2,-1));

            TextView snoozeLabel=new TextView(this);
            snoozeLabel.setText("Snooze "+snoozeMins[0]+" min");
            snoozeLabel.setTextSize(14); snoozeLabel.setTextColor(Color.parseColor("#173C3A"));
            snoozeLabel.setGravity(Gravity.CENTER); snoozeLabel.setPadding(dp(4),0,dp(4),0);
            snoozeLabel.setTypeface(android.graphics.Typeface.create("sans-serif-medium",0));
            stepper.addView(snoozeLabel,new LinearLayout.LayoutParams(-2,-1));

            TextView plus=new TextView(this);
            plus.setText("+"); plus.setTextSize(22); plus.setTextColor(Color.parseColor("#087F73"));
            plus.setGravity(Gravity.CENTER); plus.setPadding(dp(14),0,dp(16),0);
            plus.setTypeface(android.graphics.Typeface.create("sans-serif",android.graphics.Typeface.BOLD));
            plus.setContentDescription("Increase snooze minutes");
            stepper.addView(plus,new LinearLayout.LayoutParams(-2,-1));

            minus.setOnClickListener(v -> {
                snoozeMins[0] = snoozeMins[0] <= 5 ? Math.max(1, snoozeMins[0] - 1) : snoozeMins[0] - 5;
                snoozeLabel.setText("Snooze "+snoozeMins[0]+" min");
            });
            plus.setOnClickListener(v -> {
                snoozeMins[0] = snoozeMins[0] < 5 ? snoozeMins[0] + 1 : Math.min(1440, snoozeMins[0] + 5);
                snoozeLabel.setText("Snooze "+snoozeMins[0]+" min");
            });

            actionButton(actions,row,true,snoozeMins);
            actionButton(actions,row,false,null);
        }
        ScrollView scroll=new ScrollView(this); scroll.setBackground(gradient("#E3F4EC","#F8EFE1",0)); scroll.setFillViewport(true); scroll.setClipToPadding(false); scroll.addView(content); setContentView(scroll);
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(scroll,(view,insets)-> {
            androidx.core.graphics.Insets bars=insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemBars() | androidx.core.view.WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left+dp(12),bars.top+dp(12),bars.right+dp(12),bars.bottom+dp(12)); return androidx.core.view.WindowInsetsCompat.CONSUMED;
        });
        androidx.core.view.ViewCompat.requestApplyInsets(scroll);
    }
    private void actionButton(LinearLayout parent,JSONObject row,boolean snooze,final int[] customMinutes) {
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
        int mins=customMinutes!=null&&customMinutes.length>0?customMinutes[0]:row.optInt("snooze",5);
        button.setContentDescription(snooze?"Snooze alarm for "+mins+" minutes":"Dismiss alarm");
        button.setFocusable(true); button.setClickable(true);
        button.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(Color.parseColor("#40808080")),
            surface(snooze?"#FFFFFF":"#0B9587",40),null));
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(dp(80),dp(80)); params.setMargins(dp(20),0,dp(20),dp(16)); parent.addView(button,params);
        button.setOnClickListener(view -> {
            try {
                int chosen=customMinutes!=null&&customMinutes.length>0?customMinutes[0]:0;
                CueAlarmStore.act(this,row.optInt("id"),row.optLong("at"),snooze,chosen);
                draw();
            }
            catch(Exception e) { Toast.makeText(this,"Could not save the alarm action. Please retry.",Toast.LENGTH_LONG).show(); }
        });
    }
    @Override protected void onDestroy() { unregisterReceiver(changed); super.onDestroy(); }
}

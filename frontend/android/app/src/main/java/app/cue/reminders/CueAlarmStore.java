package app.cue.reminders;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.UUID;

/** Device-owned schedule and ordered action outbox; no network needed to ring. */
public final class CueAlarmStore {
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("cue_device_alarms", Context.MODE_PRIVATE); }
    static JSONObject read(Context c) {
        try { return new JSONObject(prefs(c).getString("state", "{}")); }
        catch (Exception e) { throw new IllegalStateException("Saved device alarms could not be read", e); }
    }
    static void save(Context c, JSONObject state) {
        if (!prefs(c).edit().putString("state", state.toString()).commit()) throw new IllegalStateException("Device alarm storage failed");
    }
    static JSONObject records(JSONObject state) {
        JSONObject rows = state.optJSONObject("alarms");
        return rows == null ? new JSONObject() : rows;
    }
    static JSONArray actions(JSONObject state) {
        JSONArray rows = state.optJSONArray("actions");
        return rows == null ? new JSONArray() : rows;
    }
    static PendingIntent pending(Context c, int id, long at) {
        Intent intent = new Intent(c, CueAlarmReceiver.class).setAction("app.cue.ALARM")
            .setData(Uri.parse("cue-alarm://alarm/" + id)).putExtra("id", id).putExtra("at", at);
        return PendingIntent.getBroadcast(c, id, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }
    static void cancel(Context c, int id) {
        ((AlarmManager)c.getSystemService(Context.ALARM_SERVICE)).cancel(pending(c, id, 0));
    }
    static boolean exact(Context c) {
        return Build.VERSION.SDK_INT < 31 || ((AlarmManager)c.getSystemService(Context.ALARM_SERVICE)).canScheduleExactAlarms();
    }
    static void schedule(Context c, JSONObject row) {
        int id = row.optInt("id"); long at = row.optLong("at");
        if (!"waiting".equals(row.optString("state"))) return;
        if (at < System.currentTimeMillis() - 60_000L) {
            try {
                row.put("state", "handled");
                row.put("status", "missed");
                row.put("armed", false);
            } catch(Exception ignored) {}
            return;
        }
        long deliveryAt=Math.max(at,System.currentTimeMillis()+1000);
        AlarmManager manager = (AlarmManager)c.getSystemService(Context.ALARM_SERVICE);
        PendingIntent alarm = pending(c, id, at);
        try { if (exact(c)) {
            PendingIntent show = PendingIntent.getActivity(c, id, new Intent(c, MainActivity.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            if("reminder".equals(row.optString("kind"))) manager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,deliveryAt,alarm);
            else manager.setAlarmClock(new AlarmManager.AlarmClockInfo(deliveryAt, show), alarm);
        } else manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, deliveryAt, alarm);
        } catch(SecurityException revoked) { manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,deliveryAt,alarm); }
        try { row.put("armed",true); } catch(Exception e) { throw new IllegalStateException(e); }
    }
    public static synchronized void clear(Context c) {
        JSONObject state = read(c); JSONObject rows = records(state);
        for (java.util.Iterator<String> it = rows.keys(); it.hasNext();) cancel(c, Integer.parseInt(it.next()));
        for(String key:CueDiscoveryActions.store(c).getAll().keySet()) if(key.startsWith(state.optInt("owner")+":")) {
            int noticeId=Integer.parseInt(key.substring(key.indexOf(':')+1));
            c.getSystemService(android.app.NotificationManager.class).cancel(CueDiscoveryActions.notice(noticeId));
        }
        CueDiscoveryActions.pending(c).edit().clear().commit();
        save(c, new JSONObject());
        c.stopService(new Intent(c, CueAlarmService.class));
        c.getSystemService(android.app.NotificationManager.class).cancel(CueAlarmService.NOTICE);
        c.sendBroadcast(new Intent("app.cue.ALARM_CHANGED").setPackage(c.getPackageName()));
    }
    public static synchronized void owner(Context c, int user) throws Exception {
        if (read(c).optInt("owner") == user) return;
        clear(c);
        JSONObject state = new JSONObject(); state.put("owner", user); save(c, state);
    }
    public static synchronized JSONArray pendingActions(Context c) { return actions(read(c)); }
    public static synchronized void acknowledge(Context c, String uuid) throws Exception {
        JSONObject state = read(c); JSONArray kept = new JSONArray(); JSONArray old = actions(state);
        for (int i=0;i<old.length();i++) if (!uuid.equals(old.getJSONObject(i).optString("uuid"))) kept.put(old.get(i));
        state.put("actions", kept); save(c, state);
    }
    public static synchronized void sync(Context c, JSONArray incoming) throws Exception {
        JSONObject state = read(c);
        if (state.optInt("owner") <= 0) throw new IllegalStateException("Sign in before scheduling alarms");
        if (actions(state).length() != 0) throw new IllegalStateException("Sync pending alarm actions first");
        JSONObject old = records(state), next = new JSONObject();
        if (incoming.length() > 60) throw new IllegalArgumentException("Too many alarms");
        for (int i=0; i<incoming.length(); i++) {
            JSONObject row = incoming.getJSONObject(i); int id = row.getInt("id"); long at = row.getLong("at");
            if (id <= 0 || at <= 0) throw new IllegalArgumentException("Invalid alarm");
            JSONObject previous = old.optJSONObject(String.valueOf(id));
            row.put("state", previous != null && previous.optLong("at") == at ? previous.optString("state", "waiting") : "waiting"); row.put("armed",previous!=null && previous.optLong("at")==at && previous.optBoolean("armed") && "waiting".equals(previous.optString("state")));
            next.put(String.valueOf(id), row);
        }
        // Retain recent completed revisions to reject delayed FCM copies.
        for(java.util.Iterator<String> it=old.keys();it.hasNext();) {
            String key=it.next(); JSONObject row=old.getJSONObject(key);
            if(!next.has(key) && next.length()<180 && row.optLong("at")>System.currentTimeMillis()-24*60*60_000L) {
                row.put("state","handled"); next.put(key,row);
            }
        }
        state.put("alarms", next); save(c, state);
        for (java.util.Iterator<String> it=old.keys();it.hasNext();) {
            String key=it.next(); JSONObject row=next.optJSONObject(key);
            if(row==null || !row.optBoolean("armed") || !"waiting".equals(row.optString("state"))) cancel(c,Integer.parseInt(key));
        }
        for (java.util.Iterator<String> it=next.keys();it.hasNext();) {
            JSONObject row=next.getJSONObject(it.next()); if(!row.optBoolean("armed")) schedule(c,row);
        }
        save(c,state);
        CueAlarmService.refresh(c);
        c.sendBroadcast(new Intent("app.cue.ALARM_CHANGED").setPackage(c.getPackageName()));
    }
    public static synchronized JSONObject get(Context c, int id) { return records(read(c)).optJSONObject(String.valueOf(id)); }
    public static synchronized boolean receiveRemote(Context c,int owner,JSONObject row) throws Exception {
        JSONObject state=read(c), rows=records(state);
        if(owner<=0 || state.optInt("owner")!=owner) return false;
        JSONObject old=rows.optJSONObject(String.valueOf(row.getInt("id")));
        if(old!=null && old.optLong("at")>=row.getLong("at") &&
           (old.optBoolean("armed") || !"waiting".equals(old.optString("state")))) return false;
        if(row.getLong("at")<System.currentTimeMillis()-60_000L || row.getLong("at")>System.currentTimeMillis()+1000) return false;
        row.put("state","waiting"); rows.put(String.valueOf(row.getInt("id")),row); state.put("alarms",rows); save(c,state);
        return true;
    }
    public static synchronized boolean claim(Context c, int id, long at) throws Exception {
        JSONObject state=read(c), row=records(state).optJSONObject(String.valueOf(id));
        if (row == null || row.optLong("at") != at || !"waiting".equals(row.optString("state"))) return false;
        if (at > System.currentTimeMillis()+1000 || System.currentTimeMillis()-at > 60_000L) return false;
        row.put("state", "ringing"); row.put("delivered_at",System.currentTimeMillis()); row.put("late_ms",Math.max(0,System.currentTimeMillis()-at)); save(c,state); return true;
    }
    public static synchronized void act(Context c, int id, long expected, boolean snooze) throws Exception {
        act(c,id,expected,snooze?"snooze":"dismiss",0);
    }
    public static synchronized void act(Context c, int id, long expected, boolean snooze, int customMinutes) throws Exception {
        act(c,id,expected,snooze?"snooze":"dismiss",customMinutes);
    }
    public static synchronized void cancelEvent(Context c,int id,long expected) throws Exception {
        JSONObject state=read(c), rows=records(state), source=rows.optJSONObject(String.valueOf(id));
        if(source==null || source.optLong("at")!=expected) return;
        JSONArray queue=actions(state);
        queue.put(new JSONObject().put("uuid",UUID.randomUUID().toString()).put("alarm_id",id)
            .put("meeting_id",source.optInt("meeting")).put("expected_at",expected).put("target_at",expected).put("action","cancel_alarm"));
        state.put("actions",queue);
        for(java.util.Iterator<String> it=rows.keys();it.hasNext();) {
            JSONObject row=rows.getJSONObject(it.next());
            if(row.optInt("meeting")==source.optInt("meeting")) {
                row.put("state","handled"); row.put("status","dismissed"); row.put("armed",false);
                cancel(c,row.optInt("id"));
                c.getSystemService(android.app.NotificationManager.class).cancel("cue-reminder",row.optInt("id"));
            }
        }
        save(c,state); CueAlarmService.refresh(c); CueAlarmSync.request(c);
        c.sendBroadcast(new Intent("app.cue.ALARM_CHANGED").setPackage(c.getPackageName()));
    }
    public static synchronized void timeout(Context c,int id,long expected) throws Exception {
        JSONObject row=get(c,id); if(row==null) return;
        act(c,id,expected,"heads_up".equals(row.optString("kind"))?"missed":row.optInt("retries")<row.optInt("max_retries",2)?"auto_snooze":"missed",0);
    }
    private static void act(Context c,int id,long expected,String kind,int customMinutes) throws Exception {
        boolean snooze="snooze".equals(kind)||"auto_snooze".equals(kind);
        JSONObject state=read(c), row=records(state).optJSONObject(String.valueOf(id));
        if (row==null || row.optLong("at")!=expected || !"ringing".equals(row.optString("state"))) return;
        int mins=customMinutes>0?customMinutes:row.optInt("snooze",5);
        long target=snooze ? System.currentTimeMillis()+Math.max(1, Math.min(1440,mins))*60_000L : expected;
        JSONArray queue=actions(state);
        queue.put(new JSONObject().put("uuid",UUID.randomUUID().toString()).put("alarm_id",id)
            .put("expected_at",expected).put("action",kind).put("target_at",target));
        state.put("actions",queue);
        row.put("snooze",mins);
        row.put("retries","auto_snooze".equals(kind)?row.optInt("retries")+1:"snooze".equals(kind)?0:row.optInt("retries"));
        row.put("status",snooze?"snoozed":"missed".equals(kind)?"missed":"dismissed");
        row.put("state",snooze?"waiting":"handled"); row.put("at",target); row.put("armed",false); save(c,state);
        cancel(c,id); if(snooze) schedule(c,row);
        CueAlarmSync.request(c);
        save(c,state);
        CueAlarmService.refresh(c);
        c.sendBroadcast(new Intent("app.cue.ALARM_CHANGED").setPackage(c.getPackageName()));
    }
    public static synchronized JSONObject ringing(Context c) {
        JSONObject rows=records(read(c));
        for(java.util.Iterator<String> it=rows.keys();it.hasNext();) {
            JSONObject row=rows.optJSONObject(it.next());
            if ("ringing".equals(row.optString("state")) && !"reminder".equals(row.optString("kind"))) return row;
        }
        return null;
    }
    public static synchronized void restore(Context c) throws Exception {
        JSONObject state=read(c), rows=records(state);
        for(java.util.Iterator<String> it=rows.keys();it.hasNext();) {
            JSONObject row=rows.getJSONObject(it.next());
            // Boot restores future alarms only; never launch playback from boot.
            if(row.optLong("at")<=System.currentTimeMillis()) row.put("state","handled");
            else schedule(c,row);
        }
        save(c,state);
    }
}

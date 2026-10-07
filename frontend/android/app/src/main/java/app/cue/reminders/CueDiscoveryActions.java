package app.cue.reminders;

import android.app.*;
import android.content.*;
import android.webkit.CookieManager;
import org.json.*;

/** Notification actions use the signed-in session, without launching an Activity. */
public class CueDiscoveryActions extends BroadcastReceiver {
    static int notice(int id) { return 1000000 + id; }
    static android.content.SharedPreferences store(Context c) { return c.getSharedPreferences("cue_discovery",Context.MODE_PRIVATE); }
    static String key(int owner,int id) { return owner+":"+id; }
    static boolean seen(Context c,int owner,int id) { return store(c).contains(key(owner,id)); }
    static void remember(Context c,int owner,int id) { store(c).edit().putLong(key(owner,id),System.currentTimeMillis()).apply(); }
    static void reconcile(Context c,JSONObject response) throws JSONException {
        int owner=response.optInt("owner"); if(owner!=CueAlarmStore.read(c).optInt("owner")) return;
        JSONArray active=response.optJSONArray("active_notifications"); if(active==null) return;
        java.util.HashSet<Integer> ids=new java.util.HashSet<>(); for(int i=0;i<active.length();i++) ids.add(active.getInt(i));
        for(String key:store(c).getAll().keySet()) if(key.startsWith(owner+":")) {
            int id=Integer.parseInt(key.substring(key.indexOf(':')+1));
            if(!ids.contains(id)) c.getSystemService(NotificationManager.class).cancel(notice(id));
        }
    }
    @Override public void onReceive(Context context,Intent intent) {
        PendingResult pending=goAsync();
        new Thread(() -> {
            try {
                JSONObject state=CueAlarmStore.read(context); int owner=intent.getIntExtra("owner",0), id=intent.getIntExtra("notification",0);
                if(owner<=0 || state.optInt("owner")!=owner || id<=0) return;
                String origin=state.optString("origin"), csrf=state.optString("csrf");
                String cookies=CookieManager.getInstance().getCookie(origin);
                if(!origin.startsWith("https://") || cookies==null || csrf.isEmpty()) throw new Exception("No session");
                JSONObject response=CueAlarmSync.exchange(origin+"/api/native/discovery-action/",cookies,csrf,
                    new JSONObject().put("notification_id",id).put("action",intent.getStringExtra("action")));
                synchronized(CueAlarmStore.class) {
                    if(CueAlarmStore.read(context).optInt("owner")==owner && response.optInt("owner")==owner) {
                        CueDiscoveryActions.reconcile(context,response);
                        if(CueAlarmStore.pendingActions(context).length()==0) CueAlarmStore.sync(context,response.getJSONArray("alarms"));
                        else {
                            // Add newly approved alarms without overwriting queued local snoozes/dismissals.
                            JSONObject local=CueAlarmStore.read(context), rows=CueAlarmStore.records(local);
                            JSONArray incoming=response.getJSONArray("alarms");
                            for(int i=0;i<incoming.length();i++) {
                                JSONObject row=incoming.getJSONObject(i); String alarmId=String.valueOf(row.getInt("id"));
                                if(!rows.has(alarmId)) { row.put("state","waiting"); rows.put(alarmId,row); }
                            }
                            local.put("alarms",rows); CueAlarmStore.save(context,local);
                            for(int i=0;i<incoming.length();i++) {
                                JSONObject row=rows.getJSONObject(String.valueOf(incoming.getJSONObject(i).getInt("id")));
                                if(!row.optBoolean("armed") && "waiting".equals(row.optString("state"))) CueAlarmStore.schedule(context,row);
                            }
                            CueAlarmStore.save(context,local); CueAlarmSync.request(context);
                        }
                    }
                }
                remember(context,owner,id); context.getSystemService(NotificationManager.class).cancel(notice(id));
            } catch(Exception error) {
                new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> android.widget.Toast.makeText(context,
                    "Could not save this action. Check your connection and retry, or open Cue to sign in.",android.widget.Toast.LENGTH_LONG).show());
            } finally { pending.finish(); }
        },"Cue notification action").start();
    }
    static PendingIntent action(Context c,int owner,int id,String action) {
        Intent intent=new Intent(c,CueDiscoveryActions.class).setData(android.net.Uri.parse("cue-discovery://"+owner+"/"+id+"/"+action))
            .putExtra("owner",owner).putExtra("notification",id).putExtra("action",action);
        return PendingIntent.getBroadcast(c,0,intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
}

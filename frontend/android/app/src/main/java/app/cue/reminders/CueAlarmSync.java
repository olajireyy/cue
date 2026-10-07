package app.cue.reminders;

import android.content.Context;
import android.webkit.CookieManager;
import org.json.*;
import java.net.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

/** Short authenticated reconciliation after an action; never required for local ringing. */
public final class CueAlarmSync {
    private static final java.util.concurrent.ExecutorService executor=Executors.newSingleThreadExecutor();
    public static void request(Context context) { Context c=context.getApplicationContext(); if(CueDiscoveryActions.hasPending(c)) CueDiscoveryJob.schedule(c); executor.execute(() -> run(c)); }
    static synchronized void run(Context c) {
        try {
            JSONObject state=CueAlarmStore.read(c); int owner=state.optInt("owner");
            String origin=state.optString("origin"), csrf=state.optString("csrf");
            if(owner<=0 || !origin.startsWith("https://") || csrf.isEmpty()) return;
            String cookies=CookieManager.getInstance().getCookie(origin);
            if(cookies==null || cookies.isEmpty()) return;
            JSONArray actions=CueAlarmStore.pendingActions(c);
            for(int i=0;i<actions.length();i++) {
                if(CueAlarmStore.read(c).optInt("owner")!=owner) return;
                JSONObject action=actions.getJSONObject(i);
                exchange(origin+"/api/native/alarm-action/",cookies,csrf,action);
                synchronized(CueAlarmStore.class) {
                    if(CueAlarmStore.read(c).optInt("owner")!=owner) return;
                    CueAlarmStore.acknowledge(c,action.getString("uuid"));
                }
            }
            JSONObject response=exchange(origin+"/api/native/alarm-state/",cookies,csrf,null);
            CueDiscoveryActions.reconcile(c,response);
            CueSoundCache.prepare(c,response.getJSONArray("alarms"),response.optJSONObject("preferences"));
            synchronized(CueAlarmStore.class) {
                if(response.optInt("owner")!=owner || CueAlarmStore.read(c).optInt("owner")!=owner) return;
                if(CueAlarmStore.pendingActions(c).length()==0) CueAlarmStore.sync(c,response.getJSONArray("alarms"));
            }
        } catch(Exception e) { android.util.Log.d("CueAlarm","Sync deferred until connection/session is available"); }
    }
    static class HttpFailure extends IOException { final int status; HttpFailure(int status) { super("HTTP "+status); this.status=status; } }
    static JSONObject exchange(String url,String cookies,String csrf,JSONObject body) throws Exception {
        return exchange(url,cookies,csrf,body,10000);
    }
    static JSONObject exchange(String url,String cookies,String csrf,JSONObject body,int timeout) throws Exception {
        HttpURLConnection connection=(HttpURLConnection)new URL(url).openConnection();
        connection.setConnectTimeout(timeout); connection.setReadTimeout(timeout); connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("Cookie",cookies); connection.setRequestProperty("Accept","application/json");
        connection.setRequestProperty("X-CSRFToken",csrf); connection.setRequestProperty("Referer",url);
        try {
            if(body!=null) { connection.setRequestMethod("POST"); connection.setDoOutput(true); connection.setRequestProperty("Content-Type","application/json");
                try(OutputStream out=connection.getOutputStream()) { out.write(body.toString().getBytes(StandardCharsets.UTF_8)); }
            }
            if(connection.getResponseCode()!=200) throw new HttpFailure(connection.getResponseCode());
            try(InputStream in=connection.getInputStream(); ByteArrayOutputStream out=new ByteArrayOutputStream()) {
                byte[] buffer=new byte[4096]; int count;
                while((count=in.read(buffer))!=-1) { if(out.size()+count>262144) throw new IOException("Response too large"); out.write(buffer,0,count); }
                return new JSONObject(out.toString("UTF-8"));
            }
        } finally { connection.disconnect(); }
    }
}

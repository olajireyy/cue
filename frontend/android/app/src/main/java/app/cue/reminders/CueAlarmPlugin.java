package app.cue.reminders;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name="CueDeviceAlarms")
public class CueAlarmPlugin extends Plugin {
    @PluginMethod public void configure(PluginCall call) {
        try { synchronized(CueAlarmStore.class) {
            org.json.JSONObject state=CueAlarmStore.read(getContext());
            if(state.optInt("owner")!=call.getInt("owner",0)) throw new IllegalStateException("Account changed");
            String origin=call.getString("origin",""); java.net.URI uri=new java.net.URI(origin);
            if(!"https".equals(uri.getScheme()) || uri.getHost()==null || uri.getRawUserInfo()!=null || uri.getQuery()!=null || uri.getFragment()!=null || !(uri.getPath()==null || uri.getPath().isEmpty())) throw new IllegalArgumentException("Invalid origin");
            state.put("origin",origin).put("csrf",call.getString("csrf","")); CueAlarmStore.save(getContext(),state);
        } if(CueDiscoveryActions.hasPending(getContext())) CueDiscoveryJob.schedule(getContext()); call.resolve(); } catch(Exception e) { call.reject("Could not configure alarm sync",e); }
    }
    @PluginMethod public void setOwner(PluginCall call) {
        try { int owner=call.getInt("owner",0); if(owner<=0) throw new IllegalArgumentException("Invalid owner");
            CueAlarmStore.owner(getContext(),owner); call.resolve();
        } catch(Exception e) { call.reject("Could not prepare device alarms",e); }
    }
    @PluginMethod public void sync(PluginCall call) {
        new Thread(() -> {
            try {
                int owner=call.getInt("owner",0);
                if(CueAlarmStore.read(getContext()).optInt("owner")!=owner)throw new IllegalStateException("Account changed");
                CueSoundCache.prepare(getContext(),call.getArray("alarms"),call.getObject("preferences"));
                synchronized(CueAlarmStore.class) {
                    if(CueAlarmStore.read(getContext()).optInt("owner")!=owner)throw new IllegalStateException("Account changed");
                    CueAlarmStore.sync(getContext(),call.getArray("alarms"));
                }
                call.resolve();
            } catch(Exception e) {call.reject("Could not save device sounds and alarms. Reconnect and retry.",e);}
        },"cue-sound-prepare").start();
    }
    @PluginMethod public void clear(PluginCall call) {
        try { CueAlarmStore.clear(getContext()); call.resolve(); }
        catch(Exception e) { call.reject("Could not clear device alarms",e); }
    }
    @PluginMethod public void pendingActions(PluginCall call) {
        try { JSObject result=new JSObject(); result.put("actions",CueAlarmStore.pendingActions(getContext())); call.resolve(result); }
        catch(Exception e) { call.reject("Could not read pending alarm actions",e); }
    }
    @PluginMethod public void acknowledge(PluginCall call) {
        try { CueAlarmStore.acknowledge(getContext(),call.getString("uuid")); call.resolve(); }
        catch(Exception e) { call.reject("Could not acknowledge alarm action",e); }
    }
    @PluginMethod public void owns(PluginCall call) {
        try { org.json.JSONObject row=CueAlarmStore.get(getContext(),call.getInt("id",0));
            JSObject result=new JSObject(); result.put("owned",row!=null && (row.optBoolean("armed") || !"waiting".equals(row.optString("state")))); call.resolve(result); }
        catch(Exception e) { call.reject("Could not read device alarm",e); }
    }
}

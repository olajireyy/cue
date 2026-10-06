package app.cue.reminders;

import android.content.Context;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.*;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class CueAlarmStoreTest {
    Context context;
    long at;
    JSONObject row() throws Exception { return new JSONObject().put("id",123).put("at",at).put("title","Test").put("sound","silent").put("snooze",5); }
    @Before public void setup() throws Exception {
        context=InstrumentationRegistry.getInstrumentation().getTargetContext();
        CueAlarmStore.clear(context); CueAlarmStore.owner(context,9); at=System.currentTimeMillis()-1000;
    }
    @After public void cleanup() { CueAlarmStore.clear(context); }
    @Test public void staleAndRepeatedBroadcastsCannotRingTwice() throws Exception {
        CueAlarmStore.sync(context,new JSONArray().put(row())); CueAlarmStore.cancel(context,123);
        assertFalse(CueAlarmStore.claim(context,123,at-1));
        assertTrue(CueAlarmStore.claim(context,123,at));
        assertFalse(CueAlarmStore.claim(context,123,at));
    }
    @Test public void snoozeIsDurableAndDuplicateActionDoesNothing() throws Exception {
        CueAlarmStore.sync(context,new JSONArray().put(row())); CueAlarmStore.cancel(context,123); CueAlarmStore.claim(context,123,at);
        CueAlarmStore.act(context,123,at,true);
        assertTrue(CueAlarmStore.get(context,123).getLong("at")>System.currentTimeMillis());
        assertEquals(1,CueAlarmStore.pendingActions(context).length());
        CueAlarmStore.act(context,123,at,true);
        assertEquals(1,CueAlarmStore.pendingActions(context).length());
        CueAlarmStore.owner(context,10);
        assertNull(CueAlarmStore.get(context,123)); assertEquals(0,CueAlarmStore.pendingActions(context).length());
    }
    @Test public void synchronizationCannotOverwriteUnsentActions() throws Exception {
        CueAlarmStore.sync(context,new JSONArray().put(row())); CueAlarmStore.cancel(context,123); CueAlarmStore.claim(context,123,at);
        CueAlarmStore.act(context,123,at,false);
        try { CueAlarmStore.sync(context,new JSONArray()); fail("Expected pending action protection"); }
        catch(IllegalStateException expected) { }
        String uuid=CueAlarmStore.pendingActions(context).getJSONObject(0).getString("uuid");
        CueAlarmStore.acknowledge(context,uuid); CueAlarmStore.sync(context,new JSONArray());
        assertEquals("handled",CueAlarmStore.get(context,123).getString("state"));
    }
}

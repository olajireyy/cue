package app.cue.reminders;

import android.content.Context;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.io.FileInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.assertEquals;

@RunWith(AndroidJUnit4.class)
public class CueSoundCacheTest {
    private void assertDuration(String sound, int seconds) throws Exception {
        Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
        CueSoundCache.ensure(context,sound,seconds);
        File file=CueSoundCache.file(context,sound,seconds);
        byte[] wav=CueSoundCache.read(new FileInputStream(file));
        ByteBuffer header=ByteBuffer.wrap(wav).order(ByteOrder.LITTLE_ENDIAN);
        int rate=header.getInt(28), align=header.getShort(32)&0xffff, data=header.getInt(40);
        assertEquals(wav.length-44,data);
        assertEquals(seconds,Math.round((float)data/(rate*align)));
    }

    @Test public void longBuiltInClipUsesSelectedNotificationLength() throws Exception {
        assertDuration("cue",3);
    }

    @Test public void shortToneRepeatsToSelectedNotificationLength() throws Exception {
        assertDuration("pulse",10);
    }
}

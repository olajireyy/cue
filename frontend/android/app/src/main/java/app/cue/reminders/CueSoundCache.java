package app.cue.reminders;

import android.content.*;
import android.net.Uri;
import android.webkit.CookieManager;
import androidx.core.content.FileProvider;
import java.io.*;
import java.net.*;
import java.nio.*;
import org.json.*;

/** Immutable, bounded WAV files; cached before scheduling so alarms work offline. */
final class CueSoundCache {
    static int duration(JSONObject row) {return Math.max(0,Math.min(10,row.optInt("notification_duration",3)));}
    static File file(Context c,String sound,int seconds) {
        if(!sound.matches("(?:morning|crystal|cue|soft|urgent|radar|siren|pulse|custom_[a-fA-F0-9-]{36})")) throw new IllegalArgumentException("Unknown sound");
        File dir=new File(c.getFilesDir(),"cue-sounds");dir.mkdirs();
        return new File(dir,CueAlarmStore.read(c).optInt("owner")+"_"+sound+"_"+seconds+"_v2.wav");
    }
    static byte[] read(InputStream stream) throws IOException {
        try(InputStream in=stream;ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] buffer=new byte[8192];int count;
            while((count=in.read(buffer))!=-1){if(out.size()+count>2*1024*1024)throw new IOException("Audio too large");out.write(buffer,0,count);}return out.toByteArray();
        }
    }
    static Uri ensure(Context c,String sound,int seconds) throws Exception {
        if("silent".equals(sound)||seconds<=0)return null;
        seconds=Math.max(1,Math.min(120,seconds));File target=file(c,sound,seconds);
        if(!target.exists()) {
            byte[] bytes;
            if(sound.startsWith("custom_")) {
                JSONObject state=CueAlarmStore.read(c);String origin=state.optString("origin"),cookies=CookieManager.getInstance().getCookie(origin);
                if(!origin.startsWith("https://") || cookies==null)throw new IOException("Sign in to download your sound");
                HttpURLConnection connection=(HttpURLConnection)new URL(origin+"/api/sounds/audio/"+sound+"/10/").openConnection();
                connection.setConnectTimeout(10000);connection.setReadTimeout(10000);connection.setInstanceFollowRedirects(false);connection.setRequestProperty("Cookie",cookies);
                try {if(connection.getResponseCode()!=200)throw new IOException("Sound download failed");bytes=read(connection.getInputStream());}finally{connection.disconnect();}
            } else {
                int resource=c.getResources().getIdentifier("cue_"+sound,"raw",c.getPackageName());
                bytes=read(c.getResources().openRawResource(resource));
            }
            // Cue's generated and uploaded WAVs use the canonical 44-byte PCM header.
            if(bytes.length<44 || !new String(bytes,0,4,"US-ASCII").equals("RIFF") || !new String(bytes,36,4,"US-ASCII").equals("data"))throw new IOException("Invalid WAV");
            ByteBuffer header=ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
            int rate=header.getInt(28),align=header.getShort(32)&0xffff;
            if(rate<=0 || align<=0)throw new IOException("Invalid WAV rate");
            int sourceSize=Math.min(bytes.length-44,header.getInt(40));sourceSize-=sourceSize%align;
            if(sourceSize<=0)throw new IOException("Empty WAV");
            int requested=(int)Math.min((long)seconds*rate,2*1024*1024-44);requested-=requested%align;
            int size=Math.min(sourceSize,requested);size-=size%align;
            // A longer user selection must be audible even for a short tone.
            // Keep the default three-second notification as a single chime.
            if(seconds>3 && sourceSize<requested) {
                size=requested;
                byte[] repeated=new byte[44+size];System.arraycopy(bytes,0,repeated,0,44);
                for(int offset=0;offset<size;offset+=sourceSize)System.arraycopy(bytes,44,repeated,44+offset,Math.min(sourceSize,size-offset));
                bytes=repeated;header=ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
            }
            header.putInt(4,36+size);header.putInt(40,size);
            File temp=new File(target.getPath()+".tmp");
            synchronized(CueSoundCache.class) {try(FileOutputStream out=new FileOutputStream(temp)){out.write(bytes,0,44+size);}if(!temp.renameTo(target))throw new IOException("Sound cache failed");}
        }
        Uri uri=FileProvider.getUriForFile(c,c.getPackageName()+".fileprovider",target);
        c.grantUriPermission("com.android.systemui",uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
        c.grantUriPermission("android",uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
        return uri;
    }
    static Uri notification(Context c,String sound,int seconds) {
        try{return ensure(c,sound,seconds);}catch(Exception error){android.util.Log.w("CueSound","Selected sound unavailable; using a short fallback");try{return ensure(c,"cue",seconds);}catch(Exception ignored){return null;}}
    }
    static void prepare(Context c,JSONArray rows,JSONObject prefs) throws Exception {
        if(prefs!=null && prefs.optBoolean("sound_enabled",true))ensure(c,prefs.optString("notification_sound","cue"),prefs.optInt("notification_duration_seconds",3));
        for(int i=0;i<rows.length();i++){JSONObject row=rows.getJSONObject(i);ensure(c,row.optString("sound","morning"),"reminder".equals(row.optString("kind"))?duration(row):10);}
    }
}

package app.cue.reminders;
import android.content.Intent;
import android.net.Uri;
import com.getcapacitor.*;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name="CueBrowser")
public class CueBrowserPlugin extends Plugin {
    @PluginMethod public void openGoogleAuth(PluginCall call) {
        try {
            Uri uri=Uri.parse(call.getString("url",""));
            if(!"https".equals(uri.getScheme()) || !"accounts.google.com".equals(uri.getHost())) throw new IllegalArgumentException("Invalid authorization URL");
            getActivity().startActivity(new Intent(Intent.ACTION_VIEW,uri));
            call.resolve();
        } catch(Exception error) { call.reject("Could not open your browser for Google linking.",error); }
    }

    @PluginMethod public void openDownload(PluginCall call) {
        try {
            Uri uri=Uri.parse(call.getString("url",""));
            if(!"https".equals(uri.getScheme()) || uri.getHost()==null || uri.getUserInfo()!=null)
                throw new IllegalArgumentException("Invalid download URL");
            getActivity().startActivity(new Intent(Intent.ACTION_VIEW,uri));
            call.resolve();
        } catch(Exception error) { call.reject("Could not open the download in your browser.",error); }
    }
}

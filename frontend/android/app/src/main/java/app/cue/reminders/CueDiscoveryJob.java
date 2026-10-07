package app.cue.reminders;

import android.app.job.*;
import android.content.*;

/** Network-constrained, persisted retries survive app backgrounding and lost responses. */
public class CueDiscoveryJob extends JobService {
    private static final int ID=73021;
    static void schedule(Context c) {
        JobScheduler scheduler=c.getSystemService(JobScheduler.class);
        if(scheduler.getPendingJob(ID)!=null) return;
        scheduler.schedule(new JobInfo.Builder(ID,new ComponentName(c,CueDiscoveryJob.class))
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true)
            .setBackoffCriteria(30000,JobInfo.BACKOFF_POLICY_EXPONENTIAL).build());
    }
    @Override public boolean onStartJob(JobParameters params) {
        new Thread(() -> jobFinished(params,CueDiscoveryActions.drain(this)),"Cue approval sync").start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters params) { return true; }
}

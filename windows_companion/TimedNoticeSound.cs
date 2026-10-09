using System.Media;

namespace Cue.Companion;

internal sealed class TimedNoticeSound : IDisposable
{
    private readonly int duration;
    private readonly System.Windows.Forms.Timer timer = new();
    private SoundPlayer? player;
    private Stream? stream;

    public TimedNoticeSound(int seconds)
    {
        duration = Math.Clamp(seconds, 0, 10);
        timer.Tick += (_, _) => Stop();
    }

    public void Play(string sound, byte[]? custom = null)
    {
        if (duration == 0 || sound == "silent") return;
        byte[]? selected = custom ?? ReminderAudio.Embedded($"cue_{sound}.wav");
        if (selected is not null && TryPlay(selected)) return;
        byte[]? fallback = ReminderAudio.Embedded("cue_cue.wav");
        if (fallback is not null) TryPlay(fallback);
    }

    private bool TryPlay(byte[] source)
    {
        byte[]? clip = ReminderAudio.Fit(source, duration);
        if (clip is null) return false;
        try
        {
            stream = new MemoryStream(clip, false);
            player = new SoundPlayer(stream);
            player.Load();
            player.Play();
            timer.Interval = duration * 1000;
            timer.Start();
            return true;
        }
        catch (Exception error)
        {
            System.Diagnostics.Trace.WriteLine($"Cue notice audio unavailable: {error.GetType().Name}");
            Stop();
            return false;
        }
    }

    public void Stop()
    {
        timer.Stop();
        player?.Stop(); player?.Dispose(); player = null;
        stream?.Dispose(); stream = null;
    }

    public void Dispose()
    {
        Stop();
        timer.Dispose();
    }
}

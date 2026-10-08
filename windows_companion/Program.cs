namespace Cue.Companion;

static class Program
{
    /// <summary>
    ///  The main entry point for the application.
    /// </summary>
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        using var instance = new Mutex(true, @"Local\CueDesktop", out bool firstInstance);
        if (!firstInstance)
        {
            MessageBox.Show("Cue is already running. Open it from the notification area.", "Cue", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        try { Application.Run(new CompanionContext()); }
        catch (Exception)
        {
            MessageBox.Show("Cue could not start. Restart the app or reinstall it, then try again.", "Cue could not start", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }    
}

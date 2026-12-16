using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Vault Launcher")]
[assembly: AssemblyProduct("Vault Launcher")]

internal static class Launcher {
    [STAThread]
    static int Main(string[] args) {
        string runtime = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "runtime");
        bool test = Array.IndexOf(args, "--self-test") >= 0;
        string mode = test ? " --self-test" : Array.IndexOf(args, "--tray") >= 0 ? " --tray" : "";
        try {
            var info = new ProcessStartInfo(Path.Combine(runtime, "pythonw.exe"), "-B launcher.py" + mode);
            info.WorkingDirectory = runtime;
            info.UseShellExecute = false;
            using (var child = Process.Start(info)) {
                if (!test) return 0;
                child.WaitForExit();
                return child.ExitCode;
            }
        } catch (Exception e) {
            if (!test) MessageBox.Show(e.Message, "Vault Launcher", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

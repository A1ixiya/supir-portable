using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class Launcher
{
    [STAThread]
    static void Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string py = Path.Combine(root, @"runtime\python311\pythonw.exe");
        string gui = Path.Combine(root, @"app\gui.py");

        if (!File.Exists(py))
        {
            MessageBox.Show("Runtime not found:\n" + py + "\n\nPlease copy the WHOLE folder, do not move files out.",
                "Image Upscaler", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        if (!File.Exists(gui))
        {
            MessageBox.Show("GUI script not found:\n" + gui,
                "Image Upscaler", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

        try
        {
            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = py;
            psi.Arguments = "\"" + gui + "\"";
            psi.WorkingDirectory = root;
            psi.UseShellExecute = false;
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "Launch failed", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}

# Probe a visible main window in a disposable EWZ profile, then request normal close.
param([Parameter(Mandatory)][string]$Runtime)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class WizWindow {
    [StructLayout(LayoutKind.Sequential)]
    public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr window, out Rect bounds);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern int GetClassName(IntPtr window, System.Text.StringBuilder name, int capacity);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr FindWindow(string windowClass, string title);
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern bool PostMessage(IntPtr window, uint message, UIntPtr wparam, IntPtr lparam);
}
'@
$root = [System.IO.Path]::GetFullPath($Runtime) + '\'
$clock = [Diagnostics.Stopwatch]::StartNew()
while ($clock.Elapsed.TotalSeconds -lt 40) {
    foreach ($app in Get-Process) {
        $path = $app.Path
        if (!$path -or !$path.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { continue }
        $window = $app.MainWindowHandle
        if ($window -eq 0 -or ![WizWindow]::IsWindowVisible($window)) { continue }
        Start-Sleep -Milliseconds 1100
        $app.Refresh()
        if ($app.HasExited -or $app.MainWindowHandle -ne $window -or ![WizWindow]::IsWindowVisible($window)) { continue }
        $rect = [WizWindow+Rect]::new()
        if (![WizWindow]::GetWindowRect($window, [ref]$rect)) { continue }
        $width = $rect.Right - $rect.Left
        $height = $rect.Bottom - $rect.Top
        $class = [Text.StringBuilder]::new(256)
        $found = [WizWindow]::GetClassName($window, $class, $class.Capacity)
        # Keep a process handle so Get-Process can still read the exit code after close.
        $null = $app.Handle
        if (!$app.CloseMainWindow()) { throw 'App refused the close request' }
        # The pinned SearchWiz 0.4.4 hides its window on close when its tray icon is ready.
        if ([IO.Path]::GetFileName($path) -eq 'searchwiz.exe' -and !$app.WaitForExit(2500)) {
            if ([WizWindow]::IsWindowVisible($window)) { throw 'SearchWiz did not hide its window' }
            $expected = '38e4426856386e92e1f052e4c9f38ea57e3136474c0055f4e08dffe9bb3b3e74'
            if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) { throw 'Unknown SearchWiz version' }
            $resident = 'io.github.linkek.findwiz.resident'
            $tray = [WizWindow]::FindWindow($resident, $resident)
            [uint32]$owner = 0
            $thread = [WizWindow]::GetWindowThreadProcessId($tray, [ref]$owner)
            if (!$thread -or $owner -ne $app.Id -or $app.HasExited) { throw 'No tray window owned by the staged SearchWiz' }
            # WM_COMMAND / MENU_QUIT from SearchWiz v0.4.4, src/bin/searchwiz/tray.rs.
            if (![WizWindow]::PostMessage($tray, 0x0111, [UIntPtr]::new([uint32]3), [IntPtr]::Zero)) {
                throw 'Could not request Quit SearchWiz'
            }
        }
        if (!$app.WaitForExit(10000)) { throw 'App did not close normally' }
        if (!$found -or $class.ToString() -eq '#32770') { throw 'Expected an app window, got a dialog or unknown window class' }
        if ($app.ExitCode -ne 0) { throw "Desktop exited with code $($app.ExitCode)" }
        if ($width -lt 200 -or $height -lt 240) { throw 'App window too small' }
        ConvertTo-Json -Compress -InputObject @([IO.Path]::GetFileName($path), $width, $height)
        exit 0
    }
    Start-Sleep -Milliseconds 250
}
throw 'No visible main window from the staged app'

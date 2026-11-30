param([switch]$SmokeTest)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$root = $PSScriptRoot
$strings = Get-Content -LiteralPath (Join-Path $root 'strings.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$lang = [Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName
$idx = @('en','it','fr','de','es').IndexOf($lang)
if ($idx -lt 0) { $idx = 0 }
function T([string]$key) { if ($strings.$key) { return $strings.$key[$idx] }; return $key }
# The queue is populated on .NET threads, without invoking PowerShell on those threads.
Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Collections.Concurrent;
public class ConnectRunner {
    public ConcurrentQueue<string> Lines = new ConcurrentQueue<string>();
    public Process Process;
    private static string Quote(string s) { return "\"" + s.Replace("\"", "\\\"").TrimEnd('\\') + "\""; }
    public void Start(string python, string worker, string action, string folder) {
        Process = new Process();
        Process.StartInfo = new ProcessStartInfo(python, Quote(worker) + " " + action + " " + Quote(folder));
        Process.StartInfo.UseShellExecute = false;
        Process.StartInfo.CreateNoWindow = true;
        Process.StartInfo.RedirectStandardOutput = true;
        Process.StartInfo.RedirectStandardError = true;
        Process.StartInfo.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
        Process.StartInfo.EnvironmentVariables["PYTHONUTF8"] = "1";
        Process.OutputDataReceived += (s,e) => { if(e.Data != null) Lines.Enqueue(e.Data); };
        Process.ErrorDataReceived += (s,e) => { if(e.Data != null) Lines.Enqueue("!" + e.Data); };
        Process.Start(); Process.BeginOutputReadLine(); Process.BeginErrorReadLine();
    }
    public string Next() { string line; return Lines.TryDequeue(out line) ? line : null; }
    public void Stop() { if (Process != null && !Process.HasExited) { Process.Kill(); Process.WaitForExit(6000); } }
}
'@
$script:runner = $null
$script:webUrl = $null
$script:state = 'idle'
$script:folder = ''
$settingsDir = Join-Path $env:LOCALAPPDATA 'LlamaNest Connect'
$settingsFile = Join-Path $settingsDir 'settings.json'
if (Test-Path -LiteralPath $settingsFile) {
    try { $script:folder = (Get-Content -LiteralPath $settingsFile -Raw -Encoding UTF8 | ConvertFrom-Json).folder } catch {}
}
$form = New-Object Windows.Forms.Form
$form.Text = 'LlamaNest Connect - Beta'
$form.ClientSize = New-Object Drawing.Size(700, 535)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.Font = New-Object Drawing.Font('Segoe UI', 10)
function Label($text, $x, $y, $w, $h) {
    $c = New-Object Windows.Forms.Label
    $c.Text = $text; $c.SetBounds($x,$y,$w,$h); $form.Controls.Add($c); return $c
}
function Button($text, $x, $y, $w) {
    $c = New-Object Windows.Forms.Button
    $c.Text = $text; $c.SetBounds($x,$y,$w,38); $form.Controls.Add($c); return $c
}
$title = Label 'LlamaNest Connect   BETA' 24 20 650 35
$title.Font = New-Object Drawing.Font('Segoe UI', 20, [Drawing.FontStyle]::Bold)
$subtitle = Label 'Qwen3.6 35B A3B · Colibrì' 24 65 650 28
$choose = Button (T 'choose') 24 108 320
$download = Button (T 'download') 355 108 320
$pathLabel = Label $script:folder 24 155 650 46
$statusLabel = Label (T 'idle') 24 210 650 26
$statusLabel.Font = New-Object Drawing.Font('Segoe UI', 11, [Drawing.FontStyle]::Bold)
$progress = New-Object Windows.Forms.ProgressBar
$progress.SetBounds(24,242,650,12); $progress.Maximum = 1000; $form.Controls.Add($progress)
$detailLabel = Label '' 24 262 650 48
$start = Button (T 'start') 24 318 300
$stop = Button (T 'stop') 335 318 100
$open = Button (T 'open') 446 318 228
$stop.Enabled = $false; $open.Enabled = $false
$start.Enabled = -not [string]::IsNullOrWhiteSpace($script:folder)
$sessionLabel = Label (T 'sessionCode') 24 367 650 20
$codeBox = New-Object Windows.Forms.TextBox
$codeBox.SetBounds(24,392,500,28); $codeBox.ReadOnly = $true
$form.Controls.Add($codeBox)
$copyCode = Button (T 'copyCode') 535 389 139
$copyCode.Enabled = $false
$copyCode.Add_Click({ if ($codeBox.Text -match '^[a-f0-9]{64}(?::[1-9][0-9]{0,4})?$') { [Windows.Forms.Clipboard]::SetText($codeBox.Text) } })
$note = Label (T 'note') 24 440 650 80
$note.Font = New-Object Drawing.Font('Segoe UI', 9)
function SetBusy($busy) {
    $choose.Enabled = -not $busy; $download.Enabled = -not $busy
    $start.Enabled = (-not $busy) -and (-not [string]::IsNullOrWhiteSpace($script:folder))
    $stop.Enabled = $busy
}
function StartWorker($action) {
    try {
        $script:runner = New-Object ConnectRunner
        $codeBox.Text = ''; $copyCode.Enabled = $false
        $script:state = 'verifying'; $statusLabel.Text = T $script:state
        $detailLabel.Text = ''; $progress.Value = 0; $open.Enabled = $false; $script:webUrl = $null; $codeBox.Text = ''; $copyCode.Enabled = $false
        $script:runner.Start((Join-Path $root 'python/python.exe'), (Join-Path $root 'worker.py'), $action, $script:folder)
        SetBusy $true
    } catch { $statusLabel.Text = T 'error'; $detailLabel.Text = $_.Exception.Message; SetBusy $false }
}
function SelectModel($doDownload) {
    $dialog = New-Object Windows.Forms.FolderBrowserDialog
    $dialog.Description = T $(if ($doDownload) { 'destination' } else { 'choose' })
    $dialog.ShowNewFolderButton = $true
    if ($dialog.ShowDialog() -eq [Windows.Forms.DialogResult]::OK) {
        $dest = $dialog.SelectedPath
        if ($doDownload) {
            $dest = Join-Path $dest 'LlamaNest-models/qwen36-35b'
            if ([Windows.Forms.MessageBox]::Show((T 'confirm') + "`n`n" + $dest, 'LlamaNest Connect', 'OKCancel', 'Information') -ne 'OK') { $dialog.Dispose(); return }
        }
        $script:folder = $dest; $pathLabel.Text = $dest
        try {
            [IO.Directory]::CreateDirectory($settingsDir) | Out-Null
            @{folder=$dest} | ConvertTo-Json | Set-Content -LiteralPath $settingsFile -Encoding UTF8
            SetBusy $false
            if ($doDownload) { StartWorker 'download' }
        } catch { $statusLabel.Text = T 'error'; $detailLabel.Text = $_.Exception.Message }
    }
    $dialog.Dispose()
}
$choose.Add_Click({ SelectModel $false })
$download.Add_Click({ SelectModel $true })
$start.Add_Click({ StartWorker 'start' })
$stop.Add_Click({ if ($script:runner) { $script:runner.Stop() }; $codeBox.Text = ''; $copyCode.Enabled = $false; $script:state = 'stopped'; $statusLabel.Text = T 'stopped'; $open.Enabled = $false })
$open.Add_Click({ if ($script:webUrl) { Start-Process $script:webUrl } })
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 150
$timer.Add_Tick({
    if (!$script:runner) { return }
    while ($null -ne ($line = $script:runner.Next())) {
        if ($line.StartsWith('!')) { $detailLabel.Text = $line.Substring(1); continue }
        try {
            $event = $line | ConvertFrom-Json
            $script:state = $event.state
            $statusLabel.Text = T $event.state
            $detailLabel.Text = $event.detail
            if ($null -ne $event.progress) { $progress.Value = [Math]::Max(0,[Math]::Min(1000,[int]($event.progress * 1000))) }
            if ($event.state -eq 'ready' -and $event.url -match '^https://llamanest\.vercel\.app/colibri-web/#colibri-key=([a-f0-9]{64})(?:&colibri-port=([1-9][0-9]{0,4}))?$') {
                $sessionKey = $Matches[1]; $sessionPort = $Matches[2]
                if ($sessionPort -and [int]$sessionPort -gt 65535) { continue }
                $script:webUrl = $event.url; $open.Enabled = $true
                $codeBox.Text = $sessionKey + $(if ($sessionPort) { ':' + $sessionPort } else { '' }); $copyCode.Enabled = $true
                Start-Process $script:webUrl
            }
        } catch { $statusLabel.Text = T 'error'; $detailLabel.Text = $_.Exception.Message }
    }
    if ($script:runner.Process -and $script:runner.Process.HasExited) {
        SetBusy $false; $open.Enabled = $false; $script:webUrl = $null; $codeBox.Text = ''; $copyCode.Enabled = $false
        if ($script:state -notin @('downloaded','error','stopped')) { $statusLabel.Text = T 'stopped' }
        $script:runner = $null
    }
})
$form.Add_FormClosing({ if ($script:runner) { $script:runner.Stop() }; $timer.Stop() })
if ($SmokeTest) {
    if (!(Test-Path -LiteralPath (Join-Path $root 'python/python.exe'))) { throw 'Embedded Python missing' }
    if ($choose.Text.Length -lt 4 -or $form.Controls.Count -lt 10) { throw 'Invalid UI' }
    Write-Output 'Connect Windows UI smoke test passed'
    $form.Dispose(); exit 0
}
$timer.Start()
[void]$form.ShowDialog()
$form.Dispose()

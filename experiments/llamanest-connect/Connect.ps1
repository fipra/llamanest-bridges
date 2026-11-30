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
    public void Start(string python, string worker, string action, string folder, string model) {
        Process = new Process();
        Process.StartInfo = new ProcessStartInfo(python, Quote(worker) + " " + action + " " + Quote(folder) + " --model " + Quote(model));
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
$script:modelKey = 'qwen36'
$script:folders = @{}
$script:autoStart = $true
$settingsDir = Join-Path $env:LOCALAPPDATA 'LlamaNest Connect'
$settingsFile = Join-Path $settingsDir 'settings.json'
if (Test-Path -LiteralPath $settingsFile) {
    try {
        $saved = Get-Content -LiteralPath $settingsFile -Raw -Encoding UTF8 | ConvertFrom-Json
        $script:folder = $saved.folder
        if ($saved.modelKey -in @('qwen36','qwen-coder')) { $script:modelKey = $saved.modelKey }
        if ($saved.folders) { foreach ($entry in $saved.folders.PSObject.Properties) { if ($entry.Name -in @('qwen36','qwen-coder')) { $script:folders[$entry.Name] = [string]$entry.Value } } }
        $script:folders[$script:modelKey] = $script:folder
        if ($null -ne $saved.autoStart) { $script:autoStart = [bool]$saved.autoStart }
    } catch {}
}
$form = New-Object Windows.Forms.Form
$form.Text = 'LlamaNest Connect - Beta'
$form.ClientSize = New-Object Drawing.Size(700, 625)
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
$subtitle = Label (T 'modelChoice') 24 65 110 28
$modelSelect = New-Object Windows.Forms.ComboBox
$modelSelect.DropDownStyle = 'DropDownList'
$modelSelect.SetBounds(140,63,535,30)
[void]$modelSelect.Items.Add((T 'generalModel')); [void]$modelSelect.Items.Add((T 'codingModel'))
$modelSelect.SelectedIndex = $(if ($script:modelKey -eq 'qwen-coder') {1} else {0})
$form.Controls.Add($modelSelect)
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
$enginesButton = Button (T 'engines') 24 440 650
$autoStart = New-Object Windows.Forms.CheckBox
$autoStart.Text = T 'autoStart'; $autoStart.Checked=$script:autoStart
$autoStart.SetBounds(24,487,650,30); $form.Controls.Add($autoStart)
function SavePreferences {
    [IO.Directory]::CreateDirectory($settingsDir) | Out-Null
    @{folder=$script:folder;autoStart=$script:autoStart;modelKey=$script:modelKey;folders=$script:folders} | ConvertTo-Json | Set-Content -LiteralPath $settingsFile -Encoding UTF8
}
$autoStart.Add_CheckedChanged({
    $script:autoStart=$autoStart.Checked
    try { SavePreferences } catch { $statusLabel.Text=T 'error'; $detailLabel.Text=$_.Exception.Message }
})
$note = Label (T 'note') 24 530 650 80
$note.Font = New-Object Drawing.Font('Segoe UI', 9)
function SetBusy($busy) {
    $modelSelect.Enabled = -not $busy
    $choose.Enabled = -not $busy; $download.Enabled = -not $busy
    $start.Enabled = (-not $busy) -and (-not [string]::IsNullOrWhiteSpace($script:folder))
    $stop.Enabled = $busy
}

function InvokeEngineControl([string[]]$arguments) {
    $protected = @()
    if ($script:runner -and $script:runner.Process -and !$script:runner.Process.HasExited) {
        $protected = @('--protect', [string]$script:runner.Process.Id)
    }
    $python = Join-Path $root 'python/python.exe'
    $helper = Join-Path $root 'engine_control.py'
    $output = & $python $helper @arguments @protected
    $reply = ($output -join "`n") | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw $reply.error }
    return $reply
}
function ShowEngines([bool]$preflight) {
    $dialog = New-Object Windows.Forms.Form
    $dialog.Text = T 'engines'; $dialog.ClientSize = New-Object Drawing.Size(740,460)
    $dialog.StartPosition = 'CenterParent'; $dialog.MinimizeBox=$false; $dialog.MaximizeBox=$false
    $help = New-Object Windows.Forms.Label; $help.Text=(T 'engineHelp')+"`n"+(T 'engineMemory')
    $help.SetBounds(16,12,708,65); $dialog.Controls.Add($help)
    $list = New-Object Windows.Forms.ListView
    $list.View='Details'; $list.FullRowSelect=$true; $list.MultiSelect=$false
    $list.SetBounds(16,82,708,250)
    [void]$list.Columns.Add((T 'engines')+' / PID',220); [void]$list.Columns.Add('MB',70); [void]$list.Columns.Add((T 'enginePath'),400)
    $dialog.Controls.Add($list)
    $status = New-Object Windows.Forms.Label; $status.SetBounds(16,340,708,50); $dialog.Controls.Add($status)
    $refresh = New-Object Windows.Forms.Button; $refresh.Text=T 'engineRefresh'; $refresh.SetBounds(16,405,120,38); $dialog.Controls.Add($refresh)
    $close = New-Object Windows.Forms.Button; $close.Text=T 'engineClose'; $close.SetBounds(145,405,170,38); $dialog.Controls.Add($close)
    $cancel = New-Object Windows.Forms.Button; $cancel.Text=T 'cancel'; $cancel.SetBounds(325,405,130,38); $cancel.DialogResult='Cancel'; $dialog.Controls.Add($cancel)
    $proceed = New-Object Windows.Forms.Button; $proceed.Text=T $(if ($preflight) {'engineContinue'} else {'engineDone'})
    $proceed.SetBounds(465,405,259,38); $proceed.DialogResult='OK'; $dialog.Controls.Add($proceed)
    $dialog.CancelButton=$cancel
    $load = {
        $list.Items.Clear(); $status.Text=T 'engineChecking'; $close.Enabled=$false
        $dialog.Refresh()
        try {
            $reply = InvokeEngineControl @('list')
            foreach ($row in $reply.engines) {
                $label=$row.name+' / '+$row.pid
                if ($row.current) { $label+=' · '+(T 'engineCurrent') }
                $item=New-Object Windows.Forms.ListViewItem($label)
                [void]$item.SubItems.Add([string][int]$row.memory_mb); [void]$item.SubItems.Add($row.command)
                $item.Tag=$row; [void]$list.Items.Add($item)
            }
            $status.Text=if ($list.Items.Count -eq 0) { T 'engineEmpty' } else { '' }
        } catch { $status.Text=(T 'engineError')+"`n"+$_.Exception.Message }
    }
    $list.Add_SelectedIndexChanged({ $close.Enabled=($list.SelectedItems.Count -eq 1 -and !$list.SelectedItems[0].Tag.current) })
    $refresh.Add_Click($load)
    $close.Add_Click({
        if ($list.SelectedItems.Count -ne 1) { return }
        $row=$list.SelectedItems[0].Tag
        if ($row.current) { return }
        if ([Windows.Forms.MessageBox]::Show($dialog,(T 'engineConfirm')+"`n`n"+$row.name+' / '+$row.pid+"`n"+$row.command,(T 'engines'),'OKCancel','Warning') -ne 'OK') { return }
        try {
            $close.Enabled=$false
            [void](InvokeEngineControl @('stop','--pid',[string]$row.pid,'--identity',[string]$row.identity))
            & $load
        } catch { $status.Text=$_.Exception.Message }
    })
    & $load
    # A failed inventory remains visible and never silently means 'no engines'.
    if ($preflight -and $list.Items.Count -eq 0 -and $status.Text -eq (T 'engineEmpty')) { $dialog.Dispose(); return $true }
    if ($SmokeTest) {
        if ($list.Columns.Count -ne 3 -or $proceed.Text.Length -lt 3) { throw 'Invalid engine controls' }
        if ($status.Text.StartsWith((T 'engineError'))) { throw $status.Text }
        $dialog.Dispose(); return $true
    }
    $result=$dialog.ShowDialog($form)
    $dialog.Dispose()
    return ($result -eq [Windows.Forms.DialogResult]::OK)
}

function StartWorker($action) {
    try {
        $script:runner = New-Object ConnectRunner
        $codeBox.Text = ''; $copyCode.Enabled = $false
        $script:state = 'verifying'; $statusLabel.Text = T $script:state
        $detailLabel.Text = ''; $progress.Value = 0; $open.Enabled = $false; $script:webUrl = $null; $codeBox.Text = ''; $copyCode.Enabled = $false
        $script:runner.Start((Join-Path $root 'python/python.exe'), (Join-Path $root 'worker.py'), $action, $script:folder, $script:modelKey)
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
            $modelFolder = $(if ($script:modelKey -eq 'qwen-coder') {'qwen3-coder-30b'} else {'qwen36-35b'})
            $dest = Join-Path $dest ('LlamaNest-models/' + $modelFolder)
            if ([Windows.Forms.MessageBox]::Show($modelSelect.SelectedItem + "`n`n" + (T 'confirm') + "`n`n" + $dest, 'LlamaNest Connect', 'OKCancel', 'Information') -ne 'OK') { $dialog.Dispose(); return }
        }
        $script:folder = $dest; $script:folders[$script:modelKey] = $dest; $pathLabel.Text = $dest
        try {
            SavePreferences
            SetBusy $false
            if ($doDownload) { StartWorker 'download' }
        } catch { $statusLabel.Text = T 'error'; $detailLabel.Text = $_.Exception.Message }
    }
    $dialog.Dispose()
}
$modelSelect.Add_SelectedIndexChanged({
    $script:folders[$script:modelKey] = $script:folder
    $script:modelKey = $(if ($modelSelect.SelectedIndex -eq 1) {'qwen-coder'} else {'qwen36'})
    $script:folder = [string]$script:folders[$script:modelKey]
    $pathLabel.Text = $script:folder; $script:state = 'idle'; $statusLabel.Text = T 'idle'
    $detailLabel.Text = ''; $script:webUrl = $null; $open.Enabled = $false; $codeBox.Text = ''; $copyCode.Enabled = $false
    SavePreferences; SetBusy $false
})
$choose.Add_Click({ SelectModel $false })
$download.Add_Click({ SelectModel $true })
$start.Add_Click({ if (ShowEngines $true) { StartWorker 'start' } })
$enginesButton.Add_Click({ [void](ShowEngines $false) })
$stop.Add_Click({ if ($script:runner) { $script:runner.Stop() }; $codeBox.Text = ''; $copyCode.Enabled = $false; $script:state = 'stopped'; $statusLabel.Text = T 'stopped'; $open.Enabled = $false })
$open.Add_Click({ if ($script:webUrl) { Start-Process $script:webUrl } })
function SetReadySession($event) {
    $script:webUrl=$null; $open.Enabled=$false; $codeBox.Text=''; $copyCode.Enabled=$false
    $valid = [string]$event.url -match '^https://llamanest\.vercel\.app/colibri-web/#colibri-key=(?<key>[a-f0-9]{64})&colibri-port=(?<port>[1-9][0-9]{0,4})$'
    if ($event.state -ne 'ready' -or -not $valid) { throw (T 'invalidSession') }
    $sessionKey=$Matches['key']; $sessionPort=$Matches['port']
    if ([int]$event.port -ne [int]$sessionPort -or [int]$sessionPort -gt 65535) { throw (T 'invalidSession') }
    $script:webUrl=$event.url; $open.Enabled=$true
    $codeBox.Text=$sessionKey+':'+$sessionPort; $copyCode.Enabled=$true
    if (-not $SmokeTest) { Start-Process $script:webUrl }
}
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
            if ($event.state -eq 'ready') { SetReadySession $event }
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
    [void](ShowEngines $false)
    $key='b'*64
    $good=@{state='ready';port=48180;url=('https://llamanest.vercel.app/colibri-web/#colibri-key='+$key+'&colibri-port=48180')}
    SetReadySession $good
    if (!$open.Enabled -or !$script:webUrl -or $codeBox.Text -ne ($key+':48180')) { throw 'Ready event did not enable local chat' }
    $rejected=$false
    try { SetReadySession @{state='ready';port=48180;url='https://evil.example/'} } catch { $rejected=$true }
    if (!$rejected -or $open.Enabled -or $script:webUrl) { throw 'Invalid session was not rejected' }
    if ($modelSelect.Items.Count -ne 2 -or (T 'codingModel') -notmatch 'Coder') { throw 'Coding model selection missing' }
    $settingsDir = Join-Path $env:TEMP ('connect-model-test-' + [Guid]::NewGuid().ToString('N'))
    $settingsFile = Join-Path $settingsDir 'settings.json'
    $modelSelect.SelectedIndex = 0
    $script:modelKey = 'qwen36'; $script:folder = 'C:\models\general'
    $script:folders = @{'qwen36'=$script:folder}
    $modelSelect.SelectedIndex = 1
    if ($script:modelKey -ne 'qwen-coder' -or $script:folder) { throw 'Model switch reused the wrong folder' }
    $script:folder = 'D:\models\coder'
    $modelSelect.SelectedIndex = 0
    if ($script:folder -ne 'C:\models\general') { throw 'General model folder was not restored' }
    $persisted = Get-Content -LiteralPath $settingsFile -Raw | ConvertFrom-Json
    if ($persisted.modelKey -ne 'qwen36' -or $persisted.folders.'qwen-coder' -ne 'D:\models\coder') { throw 'Model preferences did not persist' }
    Remove-Item -LiteralPath $settingsFile
    Remove-Item -LiteralPath $settingsDir

    Write-Output 'Connect Windows UI, ready-event launch and engine inventory smoke test passed'
    $form.Dispose(); exit 0
}
$form.Add_Shown({
    if ($script:autoStart -and -not [string]::IsNullOrWhiteSpace($script:folder)) {
        if (ShowEngines $true) { StartWorker 'start' }
    }
})
$timer.Start()
[void]$form.ShowDialog()
$form.Dispose()

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 2) { throw 'Requires native Windows PowerShell 2.0 or later.' }
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$source = Join-Path $scriptDir 'HDHRProxy'
$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run install.cmd as administrator.' }
$python = 'C:\Program Files\Python38\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Install Python 3.8.10 x64 to C:\Program Files\Python38. No PATH change needed.' }
& $python -c 'import sys; sys.exit(0 if sys.version_info[:3] == (3,8,10) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Use official Python 3.8.10 for the Windows 7 branch.' }
$os = Get-WmiObject Win32_OperatingSystem
if ($os.Version -notlike '6.1.*' -or $os.ServicePackMajorVersion -lt 1 -or $os.ProductType -ne 1) { throw 'This installer targets Windows 7 SP1. Use the normal branch for other Windows versions.' }
if (-not (Test-Path -LiteralPath (Join-Path $env:windir 'ehome\ehshell.exe'))) { throw 'Enable native Windows Media Center first.' }
$net = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue
if (-not $net -or $net.Release -lt 528040) { throw 'Install .NET Framework 4.8 first.' }
$clientPaths = @($env:ProgramFiles,${env:ProgramFiles(x86)}) | Where-Object { $_ } | ForEach-Object { Join-Path $_ 'epg123\epg123Client.exe' }
$clientFiles = @($clientPaths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
if ($clientFiles.Count -lt 1) { throw 'Install EPG123 1.8.4.3 Client Only before starting this standalone installer.' }
$epgInfo = (Get-Item -LiteralPath $clientFiles[0]).VersionInfo
$epgProduct = [string]$epgInfo.ProductVersion
$epgFile = [string]$epgInfo.FileVersion
if ($epgProduct -notmatch '^1\.8\.4\.3(?:\.|$)' -and $epgFile -notmatch '^1\.8\.4\.3(?:\.|$)') {
    throw ('EPG123 must be version 1.8.4.3 Client Only. Detected: '+$epgProduct+' / '+$epgFile)
}
. (Join-Path $scriptDir 'win7_tasks.ps1')
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonw)) { throw 'pythonw.exe missing.' }
$root = Read-Host 'Installation path [C:\HDHRProxy]'
if (-not $root) { $root = 'C:\HDHRProxy' }
$root = [IO.Path]::GetFullPath($root).TrimEnd('\')
if ($root -eq [IO.Path]::GetPathRoot($root).TrimEnd('\')) { throw 'Choose a project folder, not a drive root.' }
if ($root -eq $source -or $root.StartsWith($source+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Extract installer to a separate directory; install to a different folder.' }
$name = 'TH67 HDHRProxy Unified Runtime'; $oldName = 'TH67 EPG Daily Update'
$tasks = @(Read-ProjectTasks | Where-Object { $_.TaskPath -eq '\' -and (@($name,$oldName) -contains $_.TaskName) })
if (@($tasks | Where-Object { (@('Running','Queued','Unknown') -contains $_.State) }).Count) { throw 'Project task still running. Use stop.cmd if available, wait until the EPG import completes; do not force-stop an import.' }
foreach ($t in $tasks) {
    if ($t.Native.Definition.Principal.LogonType -ne 3) { throw "Task $($t.TaskName) is not an interactive-token task; export and resolve it manually before migration." }
    $actions = ($t.Actions | ForEach-Object { $_.Execute + ' ' + $_.Arguments + ' ' + $_.WorkingDirectory }) -join ' '
    if ($actions.IndexOf($root,[StringComparison]::OrdinalIgnoreCase) -lt 0) { throw "Task belongs to another installation: $($t.TaskName). Inspect it before migrating." }
}
$other = @(Read-ProjectTasks | Where-Object { -not ($_.TaskPath -eq '\' -and (@($name,$oldName) -contains $_.TaskName)) -and $_.State -ne 'Disabled' -and @($_.Actions | Where-Object { ($_.Execute+' '+$_.Arguments+' '+$_.WorkingDirectory) -match '(?i)epg123(Client)?\.exe|loadmxf\.exe|scheduled_update\.py|auto_epg\.py|update_epg\.py|import_mce_v21\.py|prepare_mce_v20\.py|unified_runtime\.py|HDHRProxy.*(?:main\.py|start\.cmd|run_proxy)' }).Count -gt 0 })
if ($other.Count) { $other | Select-Object TaskPath,TaskName | Format-Table; throw 'Other possible conflicting tasks found. Inspect/disable only the conflicting tasks first.' }
function Check-Idle {
    $processes = @(Get-WmiObject Win32_Process | Where-Object { $_.Name -match '^(ehshell|epg123.*|loadmxf|HDHRProxy.*)\.exe$' -or ($_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match '(?i)main\.py|auto_epg\.py|update_epg\.py|prepare_mce_v20\.py|import_mce_v21\.py|unified_runtime\.py') })
    if ($processes.Count) { $processes | Select-Object Name,ProcessId | Format-Table; throw 'Close MCE and the old proxy; wait for any EPG job to finish. No forced termination.' }
}
Check-Idle
# Python 3.8 replaces PowerShell 3+ JSON and hashing cmdlets.
$cfgPath=Join-Path $root 'config.json'
$fresh=-not (Test-Path -LiteralPath $cfgPath)
$dataDir=Join-Path $env:TEMP ('HDHRProxy-Win7-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $dataDir -Force)
try {
$bridge=Join-Path $scriptDir 'win7_install_data.py'
if(!(Test-Path -LiteralPath $bridge)){throw 'Missing Windows 7 JSON bridge.'}
& $python $bridge --source $source --root $root --manifest (Join-Path $scriptDir 'manifest.json') --output $dataDir
if($LASTEXITCODE -ne 0){
    Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
    throw 'Package validation failed, no installation was performed.'
}
# Read explicitly as UTF-8 via .NET; ConvertFrom-Csv is available in PowerShell 2.0.
$manifestFiles=@([IO.File]::ReadAllLines((Join-Path $dataDir 'files.tsv'),[Text.Encoding]::UTF8) | ConvertFrom-Csv -Delimiter "`t")
if($manifestFiles.Count -lt 1){throw 'Manifest did not contain any files.'}
$port=[int][IO.File]::ReadAllText((Join-Path $dataDir 'port.txt'))
if(@([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object { $_.Port -eq $port }).Count){
    Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
    throw 'Port is occupied, stop old proxy before installing.'
}
function Get-Win7Sha256([string]$Path){
    $hash=[Security.Cryptography.SHA256]::Create()
    try{
        $stream=[IO.File]::OpenRead($Path)
        try{return ([BitConverter]::ToString($hash.ComputeHash($stream))).Replace('-','').ToLowerInvariant()}
        finally{$stream.Dispose()}
    }finally{$hash.Clear()}
}
# Test binaries on this actual Windows 7 machine before writing any install files.
$replaceFFmpeg = $true
$preflight = Join-Path $source 'win7_preflight.py'
if ((Test-Path -LiteralPath (Join-Path $root 'ffmpeg.exe')) -and (Test-Path -LiteralPath (Join-Path $root 'ffprobe.exe'))) {
    & $python $preflight (Join-Path $root 'ffmpeg.exe') (Join-Path $root 'ffprobe.exe')
    if ($LASTEXITCODE -eq 0) { $replaceFFmpeg = $false }
}
if ($replaceFFmpeg) {
    & $python $preflight (Join-Path $source 'ffmpeg.exe') (Join-Path $source 'ffprobe.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Supply a matching Windows 7-compatible FFmpeg/FFprobe pair and rebuild the package. No files or tasks changed.' }
}
Write-Host 'This will install one silent logon task, preserve existing config, channel layout, EPG state and local guide files, and back up overwritten code.'
Write-Host 'Confirm no recording is active or imminent.'
if ((Read-Host 'Type yes to install') -ne 'yes') { throw 'Cancelled.' }
New-Item -ItemType Directory -Path $root -Force | Out-Null
$backup = Join-Path $root ('backup_full_win7_' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
New-Item -ItemType Directory -Path $backup | Out-Null
$copied=@();$registered=$false;$cfgCreated=$false;$taskBackups=@()
try {
    foreach ($t in $tasks) {
        $xml = $t.Native.Xml
        $taskBackups += (New-Object PSObject -Property @{Name=$t.TaskName;Xml=$xml;Enabled=[bool]$t.Native.Enabled;LogonType=$t.Native.Definition.Principal.LogonType;UserId=$t.Native.Definition.Principal.UserId})
        $xml | Set-Content -LiteralPath (Join-Path $backup ($t.TaskName+'.xml')) -Encoding Unicode
        $t.Native.Enabled=$false
    }
    if (@(Read-ProjectTasks | Where-Object { $_.TaskPath -eq '\' -and (@($name,$oldName) -contains $_.TaskName) -and (@('Running','Queued','Unknown') -contains $_.State) }).Count) { throw 'Task started during migration.' }
    Check-Idle
    foreach ($entry in $manifestFiles) {
        $dest=Join-Path $root $entry.path; $src=Join-Path $source $entry.path
        if ((@('ffmpeg.exe','ffprobe.exe') -contains $entry.path)) { if (-not $replaceFFmpeg) { continue } }
        elseif ($entry.preserve_existing -eq 'true' -and (Test-Path -LiteralPath $dest)) { continue }
        if (Test-Path -LiteralPath $dest) {
            $saved=Join-Path $backup $entry.path; New-Item -ItemType Directory -Force -Path (Split-Path $saved) | Out-Null
            Copy-Item -LiteralPath $dest -Destination $saved
        }
        $copied += $entry.path
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        Copy-Item -LiteralPath $src -Destination $dest -Force
        if ((Get-Win7Sha256 $dest) -ne $entry.sha256) { throw "Copy verification failed: $($entry.path)" }
    }
    if ($fresh) { $cfgCreated=$true; Copy-Item -LiteralPath (Join-Path $dataDir 'config.new.json') -Destination $cfgPath -Force }
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    Register-ProjectTask -Name $name -Pythonw $pythonw -Root $root -User $user
    $registered=$true
} catch {
    if ($registered) { $script:taskRoot.DeleteTask($name,0) }
    foreach ($p in $copied) {
        $saved=Join-Path $backup $p; $dest=Join-Path $root $p
        if (Test-Path -LiteralPath $saved) { Copy-Item -LiteralPath $saved -Destination $dest -Force } else { Remove-Item -LiteralPath $dest -ErrorAction SilentlyContinue }
    }
    if ($cfgCreated) { Remove-Item -LiteralPath $cfgPath -ErrorAction SilentlyContinue }
    foreach ($t in $taskBackups) {
        Restore-ProjectTask -Backup $t
    }
    Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
    throw
}
Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "SUCCESS: Windows 7 compatibility build installed. Backup: $backup"
[void]$script:taskRoot.GetTask($name).Run($null)
Write-Host 'Start requested. Verify unified_runtime.log and live lineup. First-time EPG setup still requires manual approval.'

} finally {
    # Staged configuration may contain a private subscription; remove it on every exit.
    Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
}

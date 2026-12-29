$ErrorActionPreference='Stop'
$service=New-Object -ComObject 'Schedule.Service'
$service.Connect()
try { $task=$service.GetFolder('\').GetTask('TH67 HDHRProxy Unified Runtime') }
catch { throw 'Run the Windows 7 full installer. Do not register a separate EPG task.' }
if (-not $task.Enabled) { throw 'The unified task is disabled. Use Task Scheduler to inspect it.' }
Write-Host 'Unified task already registered.'

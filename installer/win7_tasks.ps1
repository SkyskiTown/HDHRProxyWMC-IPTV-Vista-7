# Task Scheduler 2.0 COM backend (native Windows 7 PowerShell 2.0).
# No ScheduledTasks or NetTCPIP module is required.
$script:taskService = New-Object -ComObject 'Schedule.Service'
$script:taskService.Connect()
$script:taskRoot = $script:taskService.GetFolder('\')

function Read-ProjectTasks {
    param($Folder = $script:taskRoot)
    foreach ($task in $Folder.GetTasks(1)) {
        $actions = @()
        foreach ($action in $task.Definition.Actions) {
            if ($action.Type -eq 0) {
                $actions += (New-Object -TypeName PSObject -Property @{Execute=$action.Path;Arguments=$action.Arguments;WorkingDirectory=$action.WorkingDirectory})
            }
        }
        $state = @('Unknown','Disabled','Queued','Ready','Running')[[int]$task.State]
        New-Object PSObject -Property @{
            TaskName=$task.Name; TaskPath=($Folder.Path.TrimEnd('\')+'\')
            State=$state; Actions=$actions; Native=$task
        }
    }
    foreach ($subfolder in $Folder.GetFolders(0)) { Read-ProjectTasks -Folder $subfolder }
}

function Register-ProjectTask {
    param([string]$Name,[string]$Pythonw,[string]$Root,[string]$User)
    $definition=$script:taskService.NewTask(0)
    $definition.RegistrationInfo.Description='HDHRProxy unified silent runtime and EPG schedule'
    $definition.Principal.UserId=$User
    $definition.Principal.LogonType=3 # TASK_LOGON_INTERACTIVE_TOKEN
    $definition.Principal.RunLevel=1 # TASK_RUNLEVEL_HIGHEST
    $trigger=$definition.Triggers.Create(9) # TASK_TRIGGER_LOGON
    $trigger.UserId=$User
    $trigger.Enabled=$true
    $action=$definition.Actions.Create(0)
    $action.Path=$Pythonw
    $action.Arguments='"'+(Join-Path $Root 'unified_runtime.py')+'"'
    $action.WorkingDirectory=$Root
    $settings=$definition.Settings
    $settings.Compatibility=3 # TASK_COMPATIBILITY_V2_1 (Windows 7)
    $settings.Enabled=$true
    $settings.StartWhenAvailable=$true
    $settings.AllowDemandStart=$true
    $settings.MultipleInstances=2 # TASK_INSTANCES_IGNORE_NEW
    $settings.ExecutionTimeLimit='PT0S'
    $settings.DisallowStartIfOnBatteries=$false
    $settings.StopIfGoingOnBatteries=$false
    $settings.RunOnlyIfIdle=$false
    $settings.RunOnlyIfNetworkAvailable=$false
    $settings.WakeToRun=$false
    $settings.RestartInterval='PT1M'
    $settings.RestartCount=3
    # CREATE_OR_UPDATE | IGNORE_REGISTRATION_TRIGGERS.
    [void]$script:taskRoot.RegisterTaskDefinition($Name,$definition,38,$User,$null,3,$null)
}

function Restore-ProjectTask {
    param($Backup)
    # Password-backed tasks cannot be restored without their password.
    if ($Backup.LogonType -ne 3) { throw 'Unsupported task rollback credential type.' }
    $task=$script:taskRoot.RegisterTask($Backup.Name,$Backup.Xml,38,$Backup.UserId,$null,3,$null)
    $task.Enabled=$Backup.Enabled
}

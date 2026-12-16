# Manage only this folder's daily collection. No elevation, stored password, or system-wide login hook.
param(
    [ValidateSet('Install','Status','Pause','Resume','Run','Remove')]
    [string]$Action = 'Status',
    [ValidatePattern('^([01][0-9]|2[0-3]):[0-5][0-9]$')]
    [string]$At = '18:30'
)
$ErrorActionPreference = 'Stop'
$entry = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'daily.py')).Path
$sha = [System.Security.Cryptography.SHA256]::Create()
$hash = $sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($entry.ToLowerInvariant()))
$sha.Dispose()
$name = 'AsharePolicyRadar-' + [BitConverter]::ToString($hash,0,5).Replace('-','')
$job = Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
if ($job -and ($job.Actions.Count -ne 1 -or $job.Actions[0].Arguments -ne ('-B "' + $entry + '"'))) {
    throw "The task name is already in use for a different action."
}
if ($Action -eq 'Install') {
    $python = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $python = (Get-Command python.exe).Source
    }
    & $python -B -c 'import lxml.html, sys; assert sys.version_info >= (3,10)'
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10+ with lxml is required.' }
    $pythonw = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
    if (-not (Test-Path -LiteralPath $pythonw)) { throw 'Cannot locate pythonw.exe.' }
    $owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $start = [DateTime]::Today.Add([TimeSpan]::Parse($At))
    $trigger = New-ScheduledTaskTrigger -Daily -At $start
    $taskAction = New-ScheduledTaskAction -Execute $pythonw -Argument ('-B "' + $entry + '"') -WorkingDirectory $PSScriptRoot
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 15)
    $definition = New-ScheduledTask -Action $taskAction -Trigger $trigger -Settings $settings -Principal $principal -Description 'Collect public A-share policy sources, analyze sector impact and refresh local research reports.'
    Register-ScheduledTask -TaskName $name -TaskPath '\' -InputObject $definition -Force | Out-Null
} elseif (-not $job) {
    Write-Output "No scheduled collection registered for this folder ($name)."
    return
} elseif ($Action -eq 'Run') {
    Start-ScheduledTask -InputObject $job
} elseif ($Action -eq 'Pause') {
    Disable-ScheduledTask -InputObject $job | Out-Null
} elseif ($Action -eq 'Resume') {
    Enable-ScheduledTask -InputObject $job | Out-Null
} elseif ($Action -eq 'Remove') {
    Unregister-ScheduledTask -InputObject $job -Confirm:$false
    Write-Output "Removed $name."
    return
}
$job = Get-ScheduledTask -TaskName $name -TaskPath '\'
$info = $job | Get-ScheduledTaskInfo
[pscustomobject]@{
    Name=$job.TaskName; State=$job.State; Next=$info.NextRunTime; Last=$info.LastRunTime
    Result=$info.LastTaskResult; Program=$job.Actions[0].Execute; Arguments=$job.Actions[0].Arguments
}

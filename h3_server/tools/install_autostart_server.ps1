# h3_server をログオン時に自動起動するタスクを登録する（Windows）。
#   powershell -ExecutionPolicy Bypass -File h3_server/tools/install_autostart_server.ps1
# 旧「SYNBAI H3 Video Bridge」（Discord bot）が登録されていれば無効化する（アプリに一本化）。
# 注意: 画像 bridge（SYNBAI Image Bridge）とは GPU を共有する。両方を自動起動するのは
#       gpu_broker（Phase 4）が入ってから。それまでは片方だけにする。
$ErrorActionPreference = 'Stop'
$root = if ($env:SYNBAI_H3_ROOT) { $env:SYNBAI_H3_ROOT } else { 'C:\synbai_h3' }
$py = Join-Path $root 'venv\Scripts\python.exe'
$wd = Join-Path $root 'server'
$name = 'SYNBAI H3 Server'

if (-not (Test-Path $py)) { throw "python が無い: $py" }
if (-not (Test-Path (Join-Path $wd 'h3_server\server.py'))) { throw "配備されていない: $wd（deploy_h3_server.py を先に）" }

$old = Get-ScheduledTask -TaskName 'SYNBAI H3 Video Bridge' -ErrorAction SilentlyContinue
if ($old) { Disable-ScheduledTask -TaskName 'SYNBAI H3 Video Bridge' | Out-Null; Write-Host "旧 Discord bot のタスクを無効化しました" }

$action = New-ScheduledTaskAction -Execute $py -Argument '-X utf8 -m h3_server.server' -WorkingDirectory $wd
$trigger = New-ScheduledTaskTrigger -AtLogOn
$trigger.Delay = 'PT1M'   # ログオン直後はネットワーク未準備のことがある
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2)
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing) { Unregister-ScheduledTask -TaskName $name -Confirm:$false }
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings | Out-Null
Write-Host "登録しました: $name  ($py -m h3_server.server @ $wd)"
Write-Host "今すぐ起動: Start-ScheduledTask -TaskName '$name'"

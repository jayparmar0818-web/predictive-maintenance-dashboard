$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $projectRoot
Get-ChildItem -LiteralPath .run -Filter *.pid -ErrorAction SilentlyContinue | ForEach-Object {
    $servicePid = [int](Get-Content -LiteralPath $_.FullName)
    $details = Get-CimInstance Win32_Process -Filter "ProcessId = $servicePid" -ErrorAction SilentlyContinue
    if ($details -and ($details.CommandLine -like "*$projectRoot*" -or $details.CommandLine -match 'backend.app.main:app|ml.model_server:app|webhook_receiver.main:app')) {
        Stop-Process -Id $servicePid -ErrorAction SilentlyContinue
        Write-Host "Stopped $($_.BaseName) ($servicePid)"
    }
    Remove-Item -LiteralPath $_.FullName
}

param([switch]$NoFrontend)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $projectRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run scripts\setup.ps1 first.' }
if (-not (Test-Path 'ml\artifacts\model.joblib')) { & $python -m ml.train_model; if ($LASTEXITCODE -ne 0) { throw 'Training failed' } }
New-Item -ItemType Directory -Force .run,logs | Out-Null
$services = @(
    @{Name='model';Module='ml.model_server:app';Port=8001},
    @{Name='webhook';Module='webhook_receiver.main:app';Port=8002},
    @{Name='backend';Module='backend.app.main:app';Port=8000}
)
function Wait-ProjectService([string]$Url) {
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        try { Invoke-RestMethod -Uri $Url -TimeoutSec 2 | Out-Null; return } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "Service did not become ready: $Url. Inspect logs/."
}
foreach ($service in $services) {
    $pidFile = ".run\$($service.Name).pid"
    if (Test-Path $pidFile) {
        $previous = Get-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue
        if ($previous) {
            Write-Host "$($service.Name) already running ($($previous.Id))"
            $healthPath = if ($service.Name -eq 'model') { '/readiness' } elseif ($service.Name -eq 'backend') { '/api/readiness' } else { '/health' }
            Wait-ProjectService "http://127.0.0.1:$($service.Port)$healthPath"
            continue
        }
    }
    $process = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn',$service.Module,'--host','127.0.0.1','--port',$service.Port) -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput "logs\$($service.Name).out.log" -RedirectStandardError "logs\$($service.Name).err.log" -PassThru
    $process.Id | Set-Content $pidFile
    $healthPath = if ($service.Name -eq 'model') { '/readiness' } elseif ($service.Name -eq 'backend') { '/api/readiness' } else { '/health' }
    Wait-ProjectService "http://127.0.0.1:$($service.Port)$healthPath"
}
if (-not $NoFrontend) {
    $vite = Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'
    if (-not (Test-Path $vite)) { throw 'Run npm ci in frontend first.' }
    $existing = if (Test-Path .run\frontend.pid) { Get-Process -Id (Get-Content .run\frontend.pid) -ErrorAction SilentlyContinue }
    if (-not $existing) {
        $process = Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList @($vite,'--host','127.0.0.1','--port','3000','--strictPort') -WorkingDirectory "$projectRoot\frontend" -WindowStyle Hidden -RedirectStandardOutput "$projectRoot\logs\frontend.out.log" -RedirectStandardError "$projectRoot\logs\frontend.err.log" -PassThru
        $process.Id | Set-Content .run\frontend.pid
    }
}
Write-Host 'Frontend http://127.0.0.1:3000 | API http://127.0.0.1:8000 | Swagger http://127.0.0.1:8000/docs'

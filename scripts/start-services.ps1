<#
.SYNOPSIS
Запускает все сервисы Planner: MongoDB и приложение uvicorn.

.DESCRIPTION
Скрипт поднимает mongod с каталогом данных planner\.data\mongo и приложение
на свободном порту. Идентификаторы процессов сохраняются в каталоге .run,
журналы пишутся в .run\logs. Повторный запуск не создаёт дубликатов.

.PARAMETER Port
Порт приложения. Без параметра берётся 8080, а если он занят, то следующий
свободный порт в диапазоне 8081-8099. Фактический порт печатается в итоге.

.PARAMETER MongoPort
Порт MongoDB. По умолчанию 27017.

.EXAMPLE
.\scripts\start-services.ps1

.EXAMPLE
.\scripts\start-services.ps1 -Port 8090

.NOTES
Остановка: .\scripts\stop-services.ps1
#>
[CmdletBinding()]
param(
    [int]$Port = 0,
    [int]$MongoPort = 27017
)

$ErrorActionPreference = 'Stop'
$started = Get-Date

$repoRoot = Split-Path -Parent $PSScriptRoot
$plannerDir = Join-Path $repoRoot 'planner'
$runDir = Join-Path $repoRoot '.run'
$logDir = Join-Path $runDir 'logs'
$dataDir = Join-Path $plannerDir '.data\mongo'
$pythonExe = Join-Path $repoRoot 'venv\Scripts\python.exe'

function Test-PortOpen {
    param(
        [int]$PortNumber,
        [string]$ComputerName = '127.0.0.1'
    )

    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($ComputerName, $PortNumber, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(200, $false)) {
            return $false
        }
        $client.EndConnect($async)
        return $true
    }
    catch {
        return $false
    }
    finally {
        $client.Close()
    }
}

function Wait-Port {
    param(
        [int]$PortNumber,
        [string]$Title,
        [int]$TimeoutSeconds = 20,
        $Process = $null,
        [string]$LogPath = ''
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortOpen -PortNumber $PortNumber) {
            return
        }
        if ($Process -and $Process.HasExited) {
            $tail = ''
            if ($LogPath -and (Test-Path $LogPath)) {
                $tail = (Get-Content $LogPath -Tail 3) -join ' '
            }
            throw "$Title завершился при старте, код $($Process.ExitCode). $tail"
        }
        Start-Sleep -Milliseconds 100
    }
    throw "$Title не открыл порт $PortNumber за $TimeoutSeconds с"
}

function Find-FreePort {
    param(
        [int]$StartPort = 8081,
        [int]$EndPort = 8099
    )

    for ($candidate = $StartPort; $candidate -le $EndPort; $candidate++) {
        if (-not (Test-PortOpen -PortNumber $candidate)) {
            return $candidate
        }
    }
    throw "Не найден свободный порт в диапазоне $StartPort-$EndPort"
}

function Get-MongodPath {
    $command = Get-Command mongod -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }
    $installed = Get-ChildItem 'C:\Program Files\MongoDB\Server\*\bin\mongod.exe' -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending |
        Select-Object -First 1
    if ($installed) {
        return $installed.FullName
    }
    return $null
}

New-Item -ItemType Directory -Force -Path $runDir, $logDir, $dataDir | Out-Null

Write-Host '=== Запуск MongoDB ===' -ForegroundColor Cyan
if (Test-PortOpen -PortNumber $MongoPort) {
    Write-Host "  MongoDB уже слушает 127.0.0.1:$MongoPort, запуск пропущен"
}
else {
    $mongod = Get-MongodPath
    if (-not $mongod) {
        throw 'Не найден mongod.exe. Установите MongoDB или добавьте каталог bin в PATH.'
    }

    $mongoLog = Join-Path $logDir 'mongod.log'
    $mongoArgs = "--dbpath `"$dataDir`" --port $MongoPort --bind_ip 127.0.0.1 --logpath `"$mongoLog`" --logappend"
    $mongoProcess = Start-Process -FilePath $mongod -ArgumentList $mongoArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'mongod.out.log') -RedirectStandardError (Join-Path $logDir 'mongod.err.log')
    Set-Content -Path (Join-Path $runDir 'mongod.pid') -Value $mongoProcess.Id
    try {
        Wait-Port -PortNumber $MongoPort -Title 'MongoDB' -Process $mongoProcess -LogPath $mongoLog
    }
    catch {
        Remove-Item (Join-Path $runDir 'mongod.pid') -ErrorAction SilentlyContinue
        throw
    }
    Write-Host "  mongod запущен, pid $($mongoProcess.Id), данные в planner\.data\mongo"
}

Write-Host '=== Запуск приложения ===' -ForegroundColor Cyan
if (-not (Test-Path $pythonExe)) {
    throw "Не найдено окружение $pythonExe. Создайте его: python -m venv venv; .\venv\Scripts\python.exe -m pip install -r planner\requirements.txt"
}

$envFile = Join-Path $plannerDir '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $plannerDir '.env.example') $envFile
    Write-Host '  Создан planner\.env из planner\.env.example'
}

$appPidPath = Join-Path $runDir 'planner.pid'
if (Test-Path $appPidPath) {
    $previousId = (Get-Content $appPidPath -Raw).Trim()
    $previous = Get-Process -Id $previousId -ErrorAction SilentlyContinue
    if ($previous) {
        throw "Приложение уже запущено (pid $previousId). Сначала выполните .\scripts\stop-services.ps1"
    }
    Remove-Item $appPidPath
}

if ($Port -gt 0) {
    if (Test-PortOpen -PortNumber $Port) {
        throw "Порт $Port занят. Выберите другой: .\scripts\start-services.ps1 -Port 8090"
    }
}
elseif (-not (Test-PortOpen -PortNumber 8080)) {
    $Port = 8080
}
else {
    $Port = Find-FreePort -StartPort 8081 -EndPort 8099
    Write-Host "  Порт 8080 занят, выбран $Port"
}

$appOutLog = Join-Path $logDir 'planner.out.log'
$appErrLog = Join-Path $logDir 'planner.err.log'
$appArgs = @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', "$Port")
$appProcess = Start-Process -FilePath $pythonExe -ArgumentList $appArgs -WorkingDirectory $plannerDir -WindowStyle Hidden -PassThru -RedirectStandardOutput $appOutLog -RedirectStandardError $appErrLog
Set-Content -Path $appPidPath -Value $appProcess.Id
Set-Content -Path (Join-Path $runDir 'planner.port') -Value $Port

$healthUrl = "http://127.0.0.1:$Port/health"
$deadline = (Get-Date).AddSeconds(30)
$ready = $false
try {
    while ((Get-Date) -lt $deadline) {
        if ($appProcess.HasExited) {
            throw "Приложение завершилось при старте, код $($appProcess.ExitCode). Журнал: $appErrLog"
        }
        try {
            $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) {
                $ready = $true
                break
            }
        }
        catch {
            Start-Sleep -Milliseconds 100
        }
    }
    if (-not $ready) {
        throw "Приложение не ответило на $healthUrl за 30 с. Журнал: $appErrLog"
    }
}
catch {
    & taskkill.exe /PID $appProcess.Id /T /F 2>$null | Out-Null
    Remove-Item $appPidPath -ErrorAction SilentlyContinue
    Remove-Item (Join-Path $runDir 'planner.port') -ErrorAction SilentlyContinue
    throw
}

$elapsed = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)

Write-Host ''
Write-Host "Сервисы запущены за $elapsed с" -ForegroundColor Green
Write-Host ("  HTML-интерфейс  http://127.0.0.1:{0}/ui" -f $Port)
Write-Host ("  Swagger UI      http://127.0.0.1:{0}/docs" -f $Port)
Write-Host ("  ReDoc           http://127.0.0.1:{0}/redoc" -f $Port)
Write-Host ("  Состояние       http://127.0.0.1:{0}/health" -f $Port)
Write-Host ("  REST API        http://127.0.0.1:{0}/event/" -f $Port)
Write-Host ("  MongoDB         mongodb://127.0.0.1:{0}/planner" -f $MongoPort)
Write-Host ''
Write-Host 'Остановка: .\scripts\stop-services.ps1'

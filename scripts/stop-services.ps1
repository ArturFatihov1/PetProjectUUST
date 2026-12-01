<#
.SYNOPSIS
Останавливает сервисы Planner, запущенные скриптом start-services.ps1.

.DESCRIPTION
Скрипт читает идентификаторы процессов из каталога .run и завершает сначала
приложение, затем MongoDB. Чужие процессы, занявшие порты, не затрагиваются.

.PARAMETER KeepDatabase
Оставляет MongoDB работать и останавливает только приложение.

.EXAMPLE
.\scripts\stop-services.ps1

.EXAMPLE
.\scripts\stop-services.ps1 -KeepDatabase
#>
[CmdletBinding()]
param(
    [switch]$KeepDatabase
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $repoRoot '.run'

function Test-PortOpen {
    param(
        [int]$PortNumber,
        [string]$ComputerName = '127.0.0.1'
    )

    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($ComputerName, $PortNumber, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(150, $false)) {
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

function Wait-PortClosed {
    param(
        [int]$PortNumber,
        [int]$TimeoutSeconds = 10
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-PortOpen -PortNumber $PortNumber)) {
            return $true
        }
        Start-Sleep -Milliseconds 100
    }
    return $false
}

function Stop-ServiceByPidFile {
    param(
        [string]$PidFile,
        [string]$Title,
        [string[]]$AllowedNames
    )

    if (-not (Test-Path $PidFile)) {
        Write-Host "  $Title не запускался этим скриптом"
        return
    }

    $raw = (Get-Content $PidFile -Raw).Trim()
    $processId = 0
    if (-not [int]::TryParse($raw, [ref]$processId)) {
        Remove-Item $PidFile
        Write-Host "  ${Title}: файл с pid повреждён, удалён"
        return
    }

    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if (-not $process) {
        Remove-Item $PidFile
        Write-Host "  $Title уже остановлен (pid $processId)"
        return
    }

    if ($AllowedNames -and ($AllowedNames -notcontains $process.ProcessName)) {
        Remove-Item $PidFile
        Write-Host "  ${Title}: процесс $processId ($($process.ProcessName)) не относится к сервису, пропущен"
        return
    }

    & taskkill.exe /PID $processId /T /F 2>$null | Out-Null
    $deadline = (Get-Date).AddSeconds(10)
    while ((Get-Date) -lt $deadline) {
        if (-not (Get-Process -Id $processId -ErrorAction SilentlyContinue)) {
            break
        }
        Start-Sleep -Milliseconds 100
    }
    Remove-Item $PidFile
    Write-Host "  $Title остановлен (pid $processId)"
}

Write-Host '=== Остановка приложения ===' -ForegroundColor Cyan
Stop-ServiceByPidFile -PidFile (Join-Path $runDir 'planner.pid') -Title 'Planner' -AllowedNames @('python', 'pythonw')

$portFile = Join-Path $runDir 'planner.port'
if (Test-Path $portFile) {
    $appPort = 0
    if ([int]::TryParse((Get-Content $portFile -Raw).Trim(), [ref]$appPort)) {
        if (Wait-PortClosed -PortNumber $appPort) {
            Write-Host "  Порт $appPort освобождён"
        }
        else {
            Write-Host "  Порт $appPort всё ещё занят другим процессом" -ForegroundColor Yellow
        }
    }
    Remove-Item $portFile
}

if (-not $KeepDatabase) {
    Write-Host '=== Остановка MongoDB ===' -ForegroundColor Cyan
    Stop-ServiceByPidFile -PidFile (Join-Path $runDir 'mongod.pid') -Title 'MongoDB' -AllowedNames @('mongod')
    if (Wait-PortClosed -PortNumber 27017) {
        Write-Host '  Порт 27017 освобождён'
    }
    else {
        Write-Host '  Порт 27017 всё ещё занят: возможно, MongoDB запущена отдельно' -ForegroundColor Yellow
    }
}
else {
    Write-Host 'MongoDB оставлена работать (-KeepDatabase)' -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'Сервисы остановлены' -ForegroundColor Green

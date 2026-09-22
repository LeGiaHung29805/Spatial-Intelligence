[CmdletBinding()]
param(
    [int]$Port = 5000
)

$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = 'E:\NCKH\GuardBaXat\Spatial-Intelligence\.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw 'Khong tim thay moi truong dung chung. Hay chay .\scripts\setup-venv.ps1 de kiem tra.'
}

Set-Location -LiteralPath $projectRoot
& $venvPython -m uvicorn src.api_clients.module3_api.routing_nearest:app --host 0.0.0.0 --port $Port

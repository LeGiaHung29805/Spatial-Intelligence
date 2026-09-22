$ErrorActionPreference = 'Stop'

$venvPython = 'E:\NCKH\GuardBaXat\Spatial-Intelligence\.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Khong tim thay moi truong dung chung tai $venvPython."
}

& $venvPython -c "import geopandas, rasterio, torch, tensorflow, osmnx, fastapi, flask; print('SHARED_VENV_READY')"
if ($LASTEXITCODE -ne 0) {
    throw "Moi truong dung chung khong dap ung day du thu vien (ma loi: $LASTEXITCODE)."
}

Write-Host "Dang dung moi truong chung: $venvPython"
Write-Host 'Khong tai them hoac tao ban sao thu vien.'

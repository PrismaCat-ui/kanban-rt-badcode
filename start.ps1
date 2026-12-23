$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (-not $env:PORT) { $env:PORT = "5000" }
$url = "http://127.0.0.1:$($env:PORT)"

if (-not (Test-Path "venv\Scripts\python.exe")) {
    Write-Host "[1/3] Создание виртуального окружения..."
    python -m venv venv
    if ($LASTEXITCODE -ne 0) { throw "Не удалось создать venv. Установлен ли Python 3.10+?" }
}
Write-Host "[2/3] Проверка зависимостей..."
& "venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Не удалось установить зависимости." }

Write-Host "[3/3] Запуск Kanban RT 2007: $url"
Start-Job -ScriptBlock {
    param($target)
    Start-Sleep -Seconds 2
    Start-Process $target
} -ArgumentList $url | Out-Null

& "venv\Scripts\python.exe" app.py

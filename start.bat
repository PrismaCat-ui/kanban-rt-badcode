@echo off
chcp 65001 >nul
cd /d "%~dp0"
if "%PORT%"=="" set PORT=5000
set "URL=http://127.0.0.1:%PORT%"

if not exist "venv\Scripts\python.exe" (
    echo [1/3] Создание виртуального окружения...
    python -m venv venv || goto :err
)
echo [2/3] Проверка зависимостей...
"venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :err

echo [3/3] Запуск Kanban RT 2007: %URL%
start "" cmd /c "timeout /t 2 /nobreak >nul & start "" %URL%"
"venv\Scripts\python.exe" app.py
if errorlevel 1 pause
goto :eof

:err
echo.
echo Не удалось подготовить окружение. Проверьте, что установлен Python 3.10+ и добавлен в PATH.
pause

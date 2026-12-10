@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo          LabManager - راه‌اندازی
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo در حال ساخت محیط اجرای برنامه...
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto failed
)

echo در حال نصب کتابخانه‌های موردنیاز، فقط در اجرای اول...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
echo برنامه در http://127.0.0.1:5000 باز می‌شود.
echo برای بستن برنامه، در همین پنجره Ctrl+C را بزن.
start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" app.py
goto end

:failed
echo.
echo راه‌اندازی ناموفق بود. اتصال اینترنت و نصب بودن Python را بررسی کن.
echo اگر خطا باقی ماند، از همین پنجره عکس بفرست.
pause

:end
endlocal

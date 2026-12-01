@echo off
rem Автозапуск бота «Ритм» на Windows.
rem Положите ярлык на этот файл в папку автозапуска: Win+R -> shell:startup
rem После правки .env перезапустите процесс (закройте окно или завершите python).

cd /d "%~dp0.."
if not exist logs mkdir logs

:loop
echo [%DATE% %TIME%] Запуск бота >> logs\autostart.log 2>&1
python bot.py >> logs\autostart.log 2>&1
echo [%DATE% %TIME%] Бот остановился, повтор через 5 сек >> logs\autostart.log 2>&1
timeout /t 5 /nobreak >nul
goto loop

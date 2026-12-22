@echo off
cd /d "%~dp0"
call engine.cmd || exit /b 1
docker compose up -d wallet && docker compose exec -T wallet python -Bs start.py link
pause

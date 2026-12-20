@echo off
cd /d "%~dp0"
docker compose up -d node && docker compose logs -f node
pause

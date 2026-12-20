@echo off
cd /d "%~dp0"
docker compose up -d wallet && docker compose exec -T wallet python -Bs start.py link
pause

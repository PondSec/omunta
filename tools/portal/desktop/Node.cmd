@echo off
cd /d "%~dp0"
call engine.cmd || goto failed
docker compose up -d node || goto failed
docker compose ps node
echo Node started in the background. Enable Docker Desktop at sign-in.
exit /b 0
:failed
echo Check Docker Desktop and Docker Compose.
pause
exit /b 1

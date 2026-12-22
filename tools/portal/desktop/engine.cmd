@echo off
setlocal
docker compose version >nul || exit /b 1
if defined DOCKER_HOST (
  echo Select a local Docker Desktop context first.
  exit /b 1
)
docker context inspect --format "{{.Endpoints.docker.Host}}" | findstr /b "npipe://" >nul || exit /b 1
docker info >nul 2>nul && exit /b 0
if not exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" exit /b 1
start "" /min "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
for /l %%i in (1,1,60) do (
  docker info >nul 2>nul && exit /b 0
  timeout /t 2 /nobreak >nul
)
exit /b 1

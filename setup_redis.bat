@echo off
echo 🚀 Setting up Redis for FIX Pilot local testing...

REM Check if Docker is installed
docker --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed. Please install Docker Desktop first.
    echo Download from: https://www.docker.com/products/docker-desktop
    pause
    exit /b 1
)

REM Check if Docker is running
docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not running. Please start Docker Desktop.
    pause
    exit /b 1
)

echo [INFO] Starting Redis container...
docker run -d --name fix-pilot-redis -p 6379:6379 redis:7-alpine

if errorlevel 1 (
    echo [WARNING] Redis container already exists, starting it...
    docker start fix-pilot-redis
)

echo [INFO] Waiting for Redis to start...
timeout /t 3 /nobreak >nul

echo [INFO] Testing Redis connection...
docker exec fix-pilot-redis redis-cli ping

if errorlevel 1 (
    echo [ERROR] Redis failed to start properly
    pause
    exit /b 1
)

echo.
echo ✅ Redis is now running on localhost:6379
echo.
echo 🎯 Next steps:
echo 1. Run: python app.py
echo 2. Open: http://localhost:5000
echo 3. Test real-time features!
echo.
echo To stop Redis later, run: docker stop fix-pilot-redis
echo To remove Redis container, run: docker rm fix-pilot-redis
echo.
pause 
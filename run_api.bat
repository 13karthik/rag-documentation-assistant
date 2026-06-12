@echo off
title RAG Assistant - API Server
color 0B

echo.
echo  ============================================================
echo    RAG Assistant - FastAPI Backend
echo    http://localhost:8000
echo    Swagger UI: http://localhost:8000/docs
echo  ============================================================
echo.

if not exist .venv (
    echo  ERROR: Virtual environment not found. Run setup.bat first.
    pause
    exit /b 1
)

:: Activate venv and run
call .venv\Scripts\activate.bat
echo  Starting FastAPI server...
echo  (First run: embedding model will download ~90MB)
echo.
:: Kill any existing process on port 8000 first
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 >nul

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause

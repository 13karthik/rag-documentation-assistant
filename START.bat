@echo off
title RAG Assistant - Starting...
color 0A

echo.
echo  ============================================================
echo    RAG Technical Documentation Assistant
echo  ============================================================
echo.

cd /d "%~dp0"

if not exist .venv (
    echo  ERROR: Run setup.bat first!
    pause
    exit /b 1
)

echo  [1/3] Stopping any old processes...
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8502 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
timeout /t 2 >nul

echo  [2/3] Starting FastAPI backend on port 8000...
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
start "RAG API Server" /min .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000
timeout /t 8 >nul

echo  [3/3] Starting Streamlit UI on port 8502...
start "RAG Streamlit UI" /min .venv\Scripts\streamlit.exe run streamlit_app.py --server.port 8502 --server.headless true --server.address 0.0.0.0
timeout /t 8 >nul

echo.
echo  ============================================================
echo    BOTH SERVERS ARE RUNNING!
echo.
echo    Streamlit UI  : http://localhost:8502
echo    FastAPI Docs  : http://localhost:8000/docs
echo    Health Check  : http://localhost:8000/health
echo  ============================================================
echo.
echo  Opening browser...
start http://localhost:8502

echo.
echo  Press any key to STOP both servers.
pause >nul

echo  Stopping servers...
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8502 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
echo  Done.

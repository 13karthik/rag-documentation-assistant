@echo off
title RAG Assistant - Streamlit UI
color 0D

echo.
echo  ============================================================
echo    RAG Assistant - Streamlit UI
echo    http://localhost:8502
echo  ============================================================
echo.

if not exist .venv (
    echo  ERROR: Virtual environment not found. Run setup.bat first.
    pause
    exit /b 1
)

:: Kill anything on 8502 first
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8502 " 2^>nul') do (
    taskkill /PID %%a /F >nul 2>&1
)

call .venv\Scripts\activate.bat
echo  Starting Streamlit on port 8502...
echo.
streamlit run streamlit_app.py --server.port 8502 --server.headless false

pause

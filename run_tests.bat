@echo off
title RAG Assistant - Tests
color 0E

echo.
echo  ============================================================
echo    RAG Assistant - Running Tests
echo  ============================================================
echo.

if not exist .venv (
    echo  ERROR: Virtual environment not found. Run setup.bat first.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
pytest tests/ -v -m unit --tb=short

echo.
echo  Tests complete.
pause

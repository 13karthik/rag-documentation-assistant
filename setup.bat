@echo off
title RAG Assistant - Setup
color 0A

echo.
echo  ============================================================
echo    RAG Technical Documentation Assistant - Setup
echo  ============================================================
echo.

:: ── Step 1: Python check ──────────────────────────────────────
echo [1/5] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found. Install Python 3.11 from python.org
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version') do echo  Found: %%i
echo.

:: ── Step 2: Create virtual environment ───────────────────────
echo [2/5] Creating virtual environment (.venv)...
if exist .venv (
    echo  Virtual environment already exists, skipping.
) else (
    python -m venv .venv
    if errorlevel 1 (
        echo  ERROR: Failed to create venv.
        pause
        exit /b 1
    )
    echo  Created .venv successfully.
)
echo.

:: ── Step 3: Upgrade pip ───────────────────────────────────────
echo [3/5] Upgrading pip...
call .venv\Scripts\python.exe -m pip install --upgrade pip --quiet
echo  pip upgraded.
echo.

:: ── Step 4: Install requirements ─────────────────────────────
echo [4/5] Installing packages (this may take 3-5 minutes)...
echo  Installing PyTorch CPU first...
call .venv\Scripts\pip.exe install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu --quiet
echo  Installing remaining packages...
call .venv\Scripts\pip.exe install -r requirements.txt --ignore-installed websockets --quiet
if errorlevel 1 (
    echo.
    echo  WARNING: Some packages may have warnings. Trying again with --no-deps for websockets...
    call .venv\Scripts\pip.exe install -r requirements.txt --quiet 2>&1
)
echo  Packages installed.
echo.

:: ── Step 5: Check .env ───────────────────────────────────────
echo [5/5] Checking .env configuration...
if not exist .env (
    copy .env.example .env >nul
    echo  Created .env from template.
) else (
    echo  .env already exists.
)

findstr /C:"your_gemini_api_key_here" .env >nul
if not errorlevel 1 (
    echo.
    echo  ============================================================
    echo   ACTION REQUIRED: Add your API key to .env
    echo  ============================================================
    echo.
    echo   Option A - Gemini (free at https://aistudio.google.com):
    echo     Set GEMINI_API_KEY=your_actual_key
    echo     Set LLM_PROVIDER=gemini
    echo.
    echo   Option B - Groq (free at https://console.groq.com):
    echo     Set GROQ_API_KEY=your_actual_key
    echo     Set LLM_PROVIDER=groq
    echo.
    echo   Opening .env in Notepad...
    start notepad .env
)
echo.

:: ── Done ─────────────────────────────────────────────────────
echo  ============================================================
echo    Setup complete!
echo  ============================================================
echo.
echo   Next steps:
echo     1. Add your API key in .env (Notepad should be open)
echo     2. Double-click  run_api.bat    to start the backend
echo     3. Double-click  run_ui.bat     to start the Streamlit UI
echo     4. Open browser: http://localhost:8502
echo.
pause

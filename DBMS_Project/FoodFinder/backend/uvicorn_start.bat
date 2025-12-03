@echo off
REM Activate venv if you are using one (uncomment if needed)
REM call venv\Scripts\activate

echo Starting FastAPI server...
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause

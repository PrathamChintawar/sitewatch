@echo off
setlocal
cd /d "%~dp0.."
uv run python -m app.workers.email_worker %*
exit /b %errorlevel%

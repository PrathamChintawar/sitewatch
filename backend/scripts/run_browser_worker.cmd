@echo off
setlocal
cd /d "%~dp0.."
uv run python -m app.workers.browser_worker %*
exit /b %errorlevel%

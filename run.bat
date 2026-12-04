@echo off
setlocal
set PYTHONPATH=%~dp0src
python -m twentyyears.cli %*
exit /b %ERRORLEVEL%

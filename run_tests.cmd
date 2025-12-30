@echo off
python run_tests %*
if %errorlevel% neq 0 exit /b %errorlevel%

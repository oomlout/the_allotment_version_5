@echo off
call "%~dp0action_make_all.bat" %*
exit /b %errorlevel%

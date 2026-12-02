@echo off
setlocal
pushd "%~dp0" || exit /b 1

set "allotment_python=python"
if exist ".venv\Scripts\python.exe" set "allotment_python=.venv\Scripts\python.exe"
"%allotment_python%" -m allotment build the_allotment oomlout_main
set "build_status=%errorlevel%"
if not "%build_status%"=="0" (
  popd
  exit /b %build_status%
)

start "" explorer.exe "%CD%\website_static"
popd

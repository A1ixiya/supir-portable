@echo off
chcp 65001 >nul
setlocal
set ROOT=%~dp0
set PY=%ROOT%runtime\python311\python.exe
set MAIN=%ROOT%SUPIR\upscale.py

if "%~1"=="" (
  echo.
  echo   Drag an IMAGE or a FOLDER onto this file.
  echo   It will upscale 2x with the best-quality preset.
  echo.
  pause
  exit /b 1
)

echo.
echo   Input : %~1
echo   Scale : 2x   Preset : quality
echo.
set "CAP="
set /p "CAP=  English caption (optional, press Enter to skip): "

if "%CAP%"=="" (
  "%PY%" "%MAIN%" -i "%~1" -s 2 -p quality --min_size 0
) else (
  "%PY%" "%MAIN%" -i "%~1" -s 2 -p quality --min_size 0 -c "%CAP%"
)

echo.
if exist "%~dp1supir_out" (
  explorer "%~dp1supir_out"
) else if exist "%~1\supir_out" (
  explorer "%~1\supir_out"
)
echo   Finished. Check the supir_out folder.
pause

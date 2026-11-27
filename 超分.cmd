@echo off
setlocal
set ROOT=%~dp0
set PY=%ROOT%runtime\python311\python.exe
set MAIN=%ROOT%SUPIR\upscale.py
if "%~1"=="" (
  echo Usage: chaofen.cmd INPUT [SCALE] [PRESET] [CAPTION]
  echo   INPUT  : image file or folder
  echo   SCALE  : 1-4  default 2
  echo   PRESET : quality ^| balanced ^| faithful  default quality
  echo   CAPTION: english description of the photo, improves detail a lot
  echo Example:
  echo   chaofen.cmd D:\pics\a.jpg 4 quality "an old man portrait, detailed skin"
  exit /b 1
)
set IN=%~1
set SCALE=%~2
if "%SCALE%"=="" set SCALE=2
set PRESET=%~3
if "%PRESET%"=="" set PRESET=quality
set CAP=%~4
if "%CAP%"=="" (
  "%PY%" "%MAIN%" -i "%IN%" -s %SCALE% -p %PRESET%
) else (
  "%PY%" "%MAIN%" -i "%IN%" -s %SCALE% -p %PRESET% -c "%CAP%"
)

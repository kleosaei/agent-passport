@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>nul
cd /d "%~dp0"
set "PYEXE="
set "PYARGS="

rem 1) Python already on PATH
for %%X in (python.exe) do if not defined PYEXE if exist "%%~$PATH:X" set "PYEXE=%%~$PATH:X"

rem 2) Windows py launcher
if not defined PYEXE (
  where py >nul 2>nul && (set "PYEXE=py" & set "PYARGS=-3")
)

rem 3) Bundled runtime used on machines without a system Python
if not defined PYEXE (
  for /d %%D in ("%LOCALAPPDATA%\Doubao\User Data\sandbox_runtime\bases\*") do (
    if not defined PYEXE if exist "%%~fD\python\python.exe" set "PYEXE=%%~fD\python\python.exe"
  )
)

rem 4) Common per-user / system install locations
if not defined PYEXE (
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
    if not defined PYEXE if exist "%%~fD\python.exe" set "PYEXE=%%~fD\python.exe"
  )
)
if not defined PYEXE (
  for /d %%D in ("C:\Python3*") do (
    if not defined PYEXE if exist "%%~fD\python.exe" set "PYEXE=%%~fD\python.exe"
  )
)

if not defined PYEXE (
  echo Python 3.9+ was not found.
  echo Install it from https://www.python.org/downloads/ and run this file again.
  pause
  exit /b 1
)

rem Prefer the windowless interpreter so no console window lingers behind the app
set "PYW="
if /i "%PYEXE%"=="py" (
  where pyw >nul 2>nul && set "PYW=pyw"
) else (
  for %%F in ("%PYEXE%") do if exist "%%~dpFpythonw.exe" set "PYW=%%~dpFpythonw.exe"
)

if defined PYW (
  start "" "%PYW%" %PYARGS% -m agent_passport gui %*
  exit /b 0
)

if /i "%PYEXE%"=="py" (
  py -3 -m agent_passport gui %*
) else (
  "%PYEXE%" -m agent_passport gui %*
)
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%

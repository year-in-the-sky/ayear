@echo off
rem CSPICE (PC_Windows_VisualC_64bit) mit den VS Build Tools bauen (x64).
rem Aufruf: build_cspice_msvc.bat [SPICE_HOME]
rem SPICE_HOME enthaelt toolkit\cspice (entpacktes cspice.zip); Standard: Ordner dieses Skripts.
setlocal
set SPICE_HOME=%~1
if "%SPICE_HOME%"=="" set SPICE_HOME=%~dp0
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set VSDIR=%%i
if not defined VSDIR (echo VS Build Tools nicht gefunden & exit /b 1)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
cl 2>&1 | findstr /i "Version"
cd /d "%SPICE_HOME%\toolkit\cspice" || exit /b 1
call makeall.bat
echo.
echo === Ergebnis ===
dir /b lib
dir /b exe

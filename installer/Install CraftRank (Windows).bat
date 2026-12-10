@echo off
rem CraftRank installer for Windows. It only starts Install-CraftRank.ps1 (same folder), which you can read in any text editor.
rem -ExecutionPolicy Bypass applies to this one run only; nothing about your PC settings is changed.
setlocal
set "HERE=%~dp0"
if not exist "%HERE%Install-CraftRank.ps1" (
    echo Cannot find Install-CraftRank.ps1 next to this file.
    echo Extract the whole zip first ^(right-click, Extract All^), then run this again.
    echo.
    pause
    exit /b 1
)
where powershell.exe >nul 2>&1
if errorlevel 1 (
    echo Windows PowerShell was not found. Copy the CraftRank folder into
    echo World of Warcraft\_forever_\Interface\AddOns by hand instead ^(see INSTALL.txt^).
    echo.
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%HERE%Install-CraftRank.ps1" %*
exit /b %errorlevel%

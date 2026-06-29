@echo off
chcp 65001 >nul
title Setup - Atende Rapido

cd /d "%~dp0"

if not exist "icons\icon.ico" call restore_icons.bat
if not exist "icons\icon.png" call restore_icons.bat

echo ===============================================
echo Instalador - Atende Rapido v0.7.0
echo ===============================================
echo.

set "ISCC="

REM 1) Se o ISCC estiver no PATH
where ISCC.exe >nul 2>nul
if not errorlevel 1 (
    for /f "delims=" %%i in ('where ISCC.exe') do (
        set "ISCC=%%i"
        goto :found_iscc
    )
)

REM 2) Inno instalado somente para o usuario atual
REM Exemplo: C:\Users\Gabriel - Gertel\AppData\Local\Programs\Inno Setup 6\ISCC.exe
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
    goto :found_iscc
)

if exist "%USERPROFILE%\AppData\Local\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC=%USERPROFILE%\AppData\Local\Programs\Inno Setup 6\ISCC.exe"
    goto :found_iscc
)

REM 3) Inno instalado para todos os usuarios
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    goto :found_iscc
)

if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
    set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
    goto :found_iscc
)

REM 4) Tentativa via registro do Windows, caso esteja em outro local
for /f "tokens=2,*" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1" /v InstallLocation 2^>nul ^| find /i "InstallLocation"') do (
    if exist "%%b\ISCC.exe" (
        set "ISCC=%%b\ISCC.exe"
        goto :found_iscc
    )
)

for /f "tokens=2,*" %%a in ('reg query "HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1" /v InstallLocation 2^>nul ^| find /i "InstallLocation"') do (
    if exist "%%b\ISCC.exe" (
        set "ISCC=%%b\ISCC.exe"
        goto :found_iscc
    )
)

for /f "tokens=2,*" %%a in ('reg query "HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1" /v InstallLocation 2^>nul ^| find /i "InstallLocation"') do (
    if exist "%%b\ISCC.exe" (
        set "ISCC=%%b\ISCC.exe"
        goto :found_iscc
    )
)

echo ERRO: Inno Setup nao encontrado.
echo.
echo Locais verificados:
echo - PATH do Windows
echo - %LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
echo - %USERPROFILE%\AppData\Local\Programs\Inno Setup 6\ISCC.exe
echo - %ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
echo - %ProgramFiles%\Inno Setup 6\ISCC.exe
echo - Registro HKCU/HKLM do Windows
echo.
echo Instale o Inno Setup 6 e execute este arquivo novamente.
echo Link: https://jrsoftware.org/isinfo.php
echo.
pause
exit /b 1

:found_iscc
echo Inno Setup encontrado:
echo %ISCC%
echo.

if not exist "dist\AtendeRapido.exe" (
    echo Executavel nao encontrado. Rodando build_windows.bat primeiro...
    call build_windows.bat nopause
    if errorlevel 1 (
        echo.
        echo ERRO: Build falhou. Instalador nao sera gerado.
        pause
        exit /b 1
    )
)

if not exist "dist\AtendeRapido.exe" (
    echo ERRO: dist\AtendeRapido.exe nao encontrado.
    pause
    exit /b 1
)

if not exist "installer_output" mkdir "installer_output"

echo Gerando instalador com Inno Setup...
"%ISCC%" "installer\AtendeRapido.iss"

if errorlevel 1 (
    echo.
    echo ERRO: Falha ao gerar instalador.
    pause
    exit /b 1
)

echo.
echo ===============================================
echo Instalador gerado com sucesso.
echo Arquivo: installer_output\AtendeRapido_Setup_v0.7.0.exe
echo ===============================================
echo.
pause

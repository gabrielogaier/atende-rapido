@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "icons" mkdir "icons"

where certutil >nul 2>nul
if errorlevel 1 (
    echo ERRO: certutil nao encontrado no Windows.
    pause
    exit /b 1
)

if not exist "icons\icon.ico" (
    if exist "icons\icon.ico.b64" (
        certutil -decode "icons\icon.ico.b64" "icons\icon.ico" >nul
    )
)

if not exist "icons\icon.png" (
    if exist "icons\icon.png.b64" (
        certutil -decode "icons\icon.png.b64" "icons\icon.png" >nul
    )
)

if exist "icons\icon.ico" if exist "icons\icon.png" (
    echo Icones restaurados com sucesso.
    exit /b 0
)

echo ERRO: Nao foi possivel restaurar os icones.
pause
exit /b 1

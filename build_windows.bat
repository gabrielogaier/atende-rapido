@echo off
chcp 65001 >nul
title Build - Atende Rapido

cd /d "%~dp0"
set "NOPAUSE="
if /I "%~1"=="nopause" set "NOPAUSE=1"

echo ===============================================
echo Build - Atende Rapido v0.7.0
echo ===============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo ERRO: Python nao encontrado pelo comando "py".
    echo Instale o Python 3.11 ou superior e marque a opcao "Add Python to PATH".
    if not defined NOPAUSE pause
    exit /b 1
)

if not exist ".venv" (
    echo Criando ambiente virtual...
    py -3 -m venv .venv
    if errorlevel 1 (
        echo ERRO: Nao foi possivel criar o ambiente virtual.
        if not defined NOPAUSE pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERRO: Nao foi possivel ativar o ambiente virtual.
    if not defined NOPAUSE pause
    exit /b 1
)

echo Atualizando pip...
python -m pip install --upgrade pip

echo Instalando dependencias do app...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERRO: Falha ao instalar dependencias do app.
    if not defined NOPAUSE pause
    exit /b 1
)

echo Instalando dependencias de build...
pip install -r requirements-build.txt
if errorlevel 1 (
    echo ERRO: Falha ao instalar dependencias de build.
    if not defined NOPAUSE pause
    exit /b 1
)


if not exist "icons\icon.ico" call restore_icons.bat
if not exist "icons\icon.png" call restore_icons.bat

if not exist "icons\icon.ico" (
    echo ERRO: icons\icon.ico nao encontrado.
    if not defined NOPAUSE pause
    exit /b 1
)

if not exist "icons\icon.png" (
    echo ERRO: icons\icon.png nao encontrado.
    if not defined NOPAUSE pause
    exit /b 1
)

echo Limpando builds anteriores...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "AtendeRapido.spec" del /q "AtendeRapido.spec"

echo Gerando executavel...
pyinstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onefile ^
  --name "AtendeRapido" ^
  --icon "icons\icon.ico" ^
  --add-data "config.json;." ^
  --add-data "icons\icon.ico;icons" ^
  --add-data "icons\icon.png;icons" ^
  --hidden-import pystray._win32 ^
  --hidden-import pywinauto ^
  --hidden-import pywinauto.controls.uiawrapper ^
  --hidden-import comtypes ^
  main.py

if errorlevel 1 (
    echo.
    echo ERRO: Falha ao gerar o executavel.
    if not defined NOPAUSE pause
    exit /b 1
)

if not exist "dist\AtendeRapido.exe" (
    echo.
    echo ERRO: Executavel nao encontrado em dist\AtendeRapido.exe.
    if not defined NOPAUSE pause
    exit /b 1
)

echo.
echo ===============================================
echo Build concluido com sucesso.
echo Executavel: dist\AtendeRapido.exe
echo ===============================================
echo.
if not defined NOPAUSE pause

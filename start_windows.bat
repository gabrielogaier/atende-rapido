@echo off
chcp 65001 >nul
title Atende Rapido - Teste

cd /d "%~dp0"

echo ===============================================
echo Atende Rapido - Ambiente de Teste
echo ===============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo ERRO: Python nao encontrado pelo comando "py".
    echo Instale o Python 3.11 ou superior e marque a opcao "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo Criando ambiente virtual...
    py -3 -m venv .venv
    if errorlevel 1 (
        echo ERRO: Nao foi possivel criar o ambiente virtual.
        pause
        exit /b 1
    )
)

echo Ativando ambiente virtual...
call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERRO: Nao foi possivel ativar o ambiente virtual.
    pause
    exit /b 1
)

echo Instalando dependencias...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo ERRO: Falha ao instalar dependencias.
    pause
    exit /b 1
)

echo.
echo ===============================================
echo Iniciando Atende Rapido...
echo ===============================================
echo.

python main.py

pause

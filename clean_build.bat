@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo Limpando arquivos de build...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "installer_output" rmdir /s /q "installer_output"
if exist "AtendeRapido.spec" del /q "AtendeRapido.spec"

echo Limpeza concluida.
pause

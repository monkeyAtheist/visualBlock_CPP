@echo off
rem Compile Filaire avec MSVC. A lancer depuis "x64 Native Tools Command Prompt for VS"
rem (cl.exe doit etre disponible). Produit filaire.exe dans ce dossier.
setlocal
cd /d "%~dp0"

where cl >nul 2>nul
if errorlevel 1 (
  echo cl.exe est introuvable.
  echo Ouvrez "x64 Native Tools Command Prompt for VS" ^(menu Demarrer^) et relancez ce script depuis cette console.
  exit /b 1
)

if not exist out\obj mkdir out\obj
cl /nologo /std:c++17 /EHsc /utf-8 /O2 /W3 /D_CRT_SECURE_NO_WARNINGS /Foout\obj\ /Fefilaire.exe src\*.cpp ws2_32.lib shell32.lib
if errorlevel 1 (
  echo.
  echo Echec de la compilation.
  exit /b 1
)

echo.
echo OK : filaire.exe
endlocal

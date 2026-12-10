@echo off
rem Compile Filaire avec MSVC. A lancer depuis "x64 Native Tools Command Prompt for VS"
rem (cl.exe doit etre disponible). Produit filaire.exe (l'application, sans console) et
rem filaire-console.exe (avec une console, et pour la ligne de commande) dans ce dossier.
setlocal
cd /d "%~dp0"

where cl >nul 2>nul
if errorlevel 1 (
  echo cl.exe est introuvable.
  echo Ouvrez "x64 Native Tools Command Prompt for VS" ^(menu Demarrer^) et relancez ce script depuis cette console.
  exit /b 1
)

if not exist out\obj mkdir out\obj
cl /nologo /std:c++17 /EHsc /utf-8 /O2 /W3 /D_CRT_SECURE_NO_WARNINGS /c /Foout\obj\ src\*.cpp
if errorlevel 1 (
  echo.
  echo Echec de la compilation.
  exit /b 1
)
set "LIBS=ws2_32.lib shell32.lib user32.lib advapi32.lib"
link /nologo /OUT:filaire-console.exe out\obj\*.obj %LIBS%
if errorlevel 1 (
  echo.
  echo Echec de l'edition de liens de filaire-console.exe.
  exit /b 1
)
rem L'application fenetree garde main() comme point d'entree.
link /nologo /OUT:filaire.exe /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup out\obj\*.obj %LIBS%
if errorlevel 1 (
  echo.
  echo Echec de l'edition de liens de filaire.exe.
  exit /b 1
)

echo.
echo OK : filaire.exe et filaire-console.exe
endlocal

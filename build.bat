@echo off
rem Compile Filaire avec MinGW-w64 : g++ (version 10 ou plus) doit etre dans le PATH.
rem Produit deux executables dans ce dossier, faits des memes objets :
rem   filaire.exe          l'application : l'editeur dans sa fenetre, sans console ;
rem   filaire-console.exe  la meme chose avec une console, et la ligne de commande (check, build, run...).
rem Messages sans accents : la console peut etre en page de code OEM.
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "GXX="
for /f "delims=" %%I in ('where g++ 2^>nul') do if not defined GXX set "GXX=%%I"
if not defined GXX (
  echo g++ est introuvable dans le PATH.
  echo Installez MinGW-w64 ^(WinLibs, MSYS2 ou w64devkit^) dans un dossier sans espace, par exemple C:\mingw64,
  echo ajoutez son dossier bin au PATH, puis relancez. Avec Visual Studio, utilisez plutot build_msvc.bat.
  exit /b 1
)

rem GCC installe dans un dossier dont le chemin contient une espace (par exemple "C:\Program Files") :
rem son edition de liens echoue avec "ld.exe: cannot find C:/Program" (bogue GCC driver/98175).
rem Parade : appeler g++ par son nom court 8.3, sans espace, et lui interdire de recalculer son
rem propre chemin (-no-canonical-prefixes) ; tous ses chemins internes decoulent alors du nom court.
rem Seul le dossier est abrege : le nom g++.exe n'a pas de forme 8.3 lisible.
set "GXX_OPTS="
if not "!GXX!"=="!GXX: =!" (
  for %%I in ("!GXX!") do set "GXX_SHORT=%%~dpsI%%~nxI"
  if "!GXX_SHORT!"=="!GXX_SHORT: =!" (
    echo g++ est installe dans un chemin qui contient une espace : appel par son nom court.
    set "GXX=!GXX_SHORT!"
    set "GXX_OPTS=-no-canonical-prefixes"
  ) else (
    echo ATTENTION : g++ est installe dans un dossier dont le chemin contient une espace :
    echo   !GXX!
    echo Si l'edition de liens echoue ^("cannot find C:/Program"^), deplacez MinGW dans un dossier
    echo sans espace, par exemple C:\mingw64, puis mettez le PATH a jour.
    echo.
  )
)

if not exist out\obj mkdir out\obj

echo Compilation de Filaire avec !GXX!
echo ^(cinq minutes environ, davantage sur une machine lente^)...
set "OBJECTS="
for %%F in (src\*.cpp) do (
  echo   %%~nxF
  "!GXX!" !GXX_OPTS! -std=c++17 -O2 -c "%%F" -o "out\obj\%%~nF.o"
  if errorlevel 1 (
    echo.
    echo Echec de la compilation de %%~nxF.
    exit /b 1
  )
  set "OBJECTS=!OBJECTS! out\obj\%%~nF.o"
)

rem La meme application, liee deux fois : avec une console, puis en application fenetree (-mwindows).
"!GXX!" !GXX_OPTS! -o filaire-console.exe !OBJECTS! -static -lws2_32
if errorlevel 1 (
  echo.
  echo Echec de l'edition de liens de filaire-console.exe.
  exit /b 1
)
"!GXX!" !GXX_OPTS! -mwindows -o filaire.exe !OBJECTS! -static -lws2_32
if errorlevel 1 (
  echo.
  echo Echec de l'edition de liens de filaire.exe.
  exit /b 1
)

echo.
echo OK : filaire.exe et filaire-console.exe
echo Lancez filaire.exe ^(double-clic^) : l'editeur s'ouvre dans sa fenetre, sans console, et Filaire
echo s'arrete quand on la ferme. filaire-console.exe garde sa console et ouvre l'editeur dans le
echo navigateur ; c'est aussi lui qui sert en ligne de commande ^(filaire-console check, build, run...^).
endlocal

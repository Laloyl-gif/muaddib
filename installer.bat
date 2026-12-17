@echo off
rem A lancer UNE fois sur chaque ordinateur, depuis le dossier de Muad'Dib (celui qui contient main.py).
rem Cree le raccourci "Muad'Dib" sur le bureau et dans le menu Demarrer : il met Muad'Dib a jour puis l'ouvre.
cd /d "%~dp0"
if not exist "main.py" (
  echo Ce fichier doit etre dans le dossier de Muad'Dib, a cote de main.py.
  echo Dossier actuel : %CD%
  pause
  exit /b 1
)
where git >nul 2>nul || (
  echo Git n'est pas installe. Installation...
  winget install --id Git.Git -e --source winget || (echo Installez Git : https://git-scm.com/download/win & pause & exit /b 1)
)
set PY=python
where py >nul 2>nul && set PY=py -3
%PY% --version >nul 2>nul || (
  echo Python n'est pas installe. Installation...
  winget install --id Python.Python.3.12 -e --source winget || (echo Installez Python : https://www.python.org/downloads/ & pause & exit /b 1)
)
if not exist donnees mkdir donnees
echo Creation du raccourci...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0outils\raccourci.ps1"
if errorlevel 1 goto echec
echo.
echo C'est fait : le raccourci "Muad'Dib" est sur le bureau et dans le menu Demarrer.
echo (S'il n'apparait pas tout de suite : clic droit sur le bureau, Actualiser.)
pause
exit /b 0
:echec
echo.
echo Le raccourci n'a pas pu etre cree (message ci-dessus).
echo Tu peux lancer Muad'Dib en double-cliquant lancer.bat, puis : Reglages, Donnees, "Creer le raccourci du bureau".
pause
exit /b 1

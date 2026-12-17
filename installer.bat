@echo off
rem A lancer UNE fois sur chaque ordinateur, depuis le dossier de Muad'Dib (un clone git du depot).
rem Cree le raccourci « Muad'Dib » sur le bureau : il met Muad'Dib a jour puis l'ouvre dans le navigateur.
chcp 65001 >nul
cd /d "%~dp0"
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
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0outils\raccourci.ps1"
if errorlevel 1 (
  echo.
  echo Le raccourci n'a pas pu etre cree. Tu peux lancer Muad'Dib en double-cliquant lancer.bat,
  echo puis dans Muad'Dib : Reglages, Avance, « Creer le raccourci ».
) else (
  echo.
  echo Le raccourci « Muad'Dib » est sur le bureau et dans le menu Demarrer.
)
pause

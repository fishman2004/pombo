@echo off
rem Instala o Pombo nesta pasta. Nao precisa de administrador.
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0.."
echo.
echo  Instalando o Pombo...
echo.

set "PY="
py -3.13 --version >nul 2>nul
if not errorlevel 1 set "PY=py -3.13"
if not defined PY (
  py -3.12 --version >nul 2>nul
  if not errorlevel 1 set "PY=py -3.12"
)
if not defined PY (
  set "PYVER="
  for /f "tokens=2" %%V in ('python --version 2^>^&1') do set "PYVER=%%V"
  if "!PYVER:~0,4!"=="3.12" set "PY=python"
  if "!PYVER:~0,4!"=="3.13" set "PY=python"
)
if not defined PY (
  echo  Nao encontrei um Python compativel.
  echo  Instale o Python 3.13 em https://www.python.org/downloads/
  echo  e marque "Add python.exe to PATH" durante a instalacao.
  pause
  exit /b 1
)

echo  Python selecionado:
%PY% --version
echo.

%PY% -m venv --clear .venv
if errorlevel 1 (
  echo  Falha ao criar o ambiente. Veja o README.md.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo  Falha ao instalar as dependencias. Verifique a internet e tente de novo.
  pause
  exit /b 1
)

rem se o Pombo ja abria com o Windows, aponta para o lugar novo
if exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Pombo.cmd" ".venv\Scripts\python.exe" -c "from pathlib import Path; from pombo.winsys import set_start_with_windows; set_start_with_windows(True, Path(r'%CD%'))"

rem versoes antigas deixavam os .bat na pasta principal; agora eles ficam em scripts
for %%F in (iniciar.bat instalar.bat demo.bat desinstalar.bat) do if exist "%%F" del /f /q "%%F"

rem atalho na Area de Trabalho (se falhar, o Pombo.exe continua valendo)
".venv\Scripts\python.exe" -m pombo.atalho criar

echo.
echo  Pronto! Agora de dois cliques no atalho Pombo da Area de Trabalho (ou no Pombo.exe)
echo.
pause

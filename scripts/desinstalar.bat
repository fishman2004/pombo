@echo off
rem Desinstala o Pombo deste PC (par do instalar.bat). Nao precisa de administrador.
rem Fecha o Pombo, tira do "abrir com o Windows", cuida dos dados (manter, copiar ou apagar)
rem e apaga os arquivos do programa desta pasta.
setlocal
cd /d "%~dp0.."
set "POMBODIR=%CD%\"
echo.
echo  ==========================================
echo   Desinstalar o Pombo
echo  ==========================================
echo.
echo  Isto vai:
echo    - fechar o Pombo (e o de demonstracao), se estiver aberto;
echo    - tirar o Pombo do "abrir junto com o Windows";
echo    - apagar os arquivos do programa desta pasta:
echo      "%POMBODIR%"
echo  Antes, voce escolhe o que fazer com os dados (envios, contatos, historico).
echo.
choice /c SN /m "  Quer continuar"
if errorlevel 2 goto cancelado

rem --- qual Python usar (so para os dados; o do proprio Pombo, se existir) ---
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"

rem --- 1. fechar o Pombo: o processo nas portas 8765/8766 que roda "-m pombo" e o que estiver rodando desta pasta ---
echo.
echo  Fechando o Pombo...
powershell -NoProfile -Command "$d = $env:POMBODIR + '.venv\'; $ids = @(); try { $own = (Get-NetTCPConnection -LocalPort 8765,8766 -State Listen -ErrorAction Stop).OwningProcess; $ids += (Get-CimInstance Win32_Process | Where-Object { ($own -contains $_.ProcessId) -and ($_.CommandLine -like '*-m pombo*') }).ProcessId } catch {}; $ids += (Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($d, [StringComparison]::OrdinalIgnoreCase) }).ProcessId; $ids | Where-Object { $_ } | Sort-Object -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
timeout /t 2 /nobreak >nul

rem --- 2. dados ---
echo.
if not defined PY (
  echo  Nao encontrei o Python, entao os dados ficam como estao, em %LOCALAPPDATA%\Pombo
  goto programa
)
%PY% -m pombo.desinstalar info
echo.
echo  O que fazer com os dados do Pombo?
echo    1 - Manter os dados neste PC (recomendado: se instalar de novo, volta tudo como estava)
echo    2 - Guardar uma copia na Area de Trabalho e depois apagar os dados
echo    3 - Apagar os dados sem copia (nao tem volta)
echo.
choice /c 123 /n /m "  Digite 1, 2 ou 3: "
if errorlevel 3 goto apagar_sem_copia
if errorlevel 2 goto copia_e_apagar
echo  Os dados foram mantidos.
goto programa

:copia_e_apagar
echo.
echo  Guardando a copia...
%PY% -m pombo.desinstalar copia
if errorlevel 1 (
  echo  A copia falhou, entao NAO apaguei os dados.
  goto programa
)
%PY% -m pombo.desinstalar apagar-dados
goto programa

:apagar_sem_copia
echo.
set "CONF="
set /p "CONF=  Para apagar os dados sem copia, digite APAGAR e Enter (outra coisa mantem os dados): "
if /i not "%CONF%"=="APAGAR" (
  echo  Os dados foram mantidos.
  goto programa
)
%PY% -m pombo.desinstalar apagar-dados

rem --- 3. abrir com o Windows, demonstracao e arquivos do programa ---
:programa
echo.
echo  Tirando do "abrir junto com o Windows"...
del /f /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Pombo.cmd" >nul 2>nul

rem a pasta da demonstracao so tem dados ficticios
if exist "%LOCALAPPDATA%\Pombo-demo\" rmdir /s /q "%LOCALAPPDATA%\Pombo-demo"

rem o atalho da Area de Trabalho
if defined PY %PY% -m pombo.atalho remover

echo  Apagando os arquivos do programa...
for %%D in (.venv pombo tests tools docs exemplos .pytest_cache __pycache__) do if exist "%%D\" rmdir /s /q "%%D"
for %%F in (Pombo.exe Instalar.exe Demo.exe Desinstalar.exe iniciar.bat instalar.bat demo.bat desinstalar.bat scripts\iniciar.bat scripts\instalar.bat scripts\demo.bat README.md LICENSE pyproject.toml requirements.txt requirements-dev.txt .gitattributes .gitignore) do if exist "%%F" del /f /q "%%F"
if exist ".venv\" echo  Nao consegui apagar a pasta .venv, algo ainda esta usando. Reinicie o PC e apague esta pasta a mao.

echo.
echo  Pronto! O Pombo foi desinstalado.
echo.
pause
rem por ultimo, o proprio desinstalar.bat e a pasta (so se ficou vazia; nada que nao seja do Pombo e apagado)
cd /d "%TEMP%"
(goto) 2>nul & del /f /q "%POMBODIR%scripts\desinstalar.bat" & rmdir "%POMBODIR%scripts" 2>nul & rmdir "%POMBODIR:~0,-1%" 2>nul

:cancelado
echo  Nada foi alterado.
pause
exit /b 0

@echo off
rem Abre o Pombo em modo demonstracao: envios, contatos e historico ficticios, nada e enviado de verdade.
rem Usa outra pasta de dados (%LOCALAPPDATA%\Pombo-demo) e outra porta (8766): nao mexe no Pombo de verdade.
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
  echo  O Pombo ainda nao foi instalado. Abra o Instalar.exe primeiro.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import anthropic" >nul 2>nul
if errorlevel 1 (
  echo  Instalando a biblioteca da API de IA...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
set "POMBO_DADOS=%LOCALAPPDATA%\Pombo-demo"
set "POMBO_PORTA=8766"
set "POMBO_DEMO=1"
if not exist "%POMBO_DADOS%\cadastro.json" (
  echo  Preparando os dados ficticios da demonstracao...
  ".venv\Scripts\python.exe" -m tools.seed_demo
)
start "" ".venv\Scripts\pythonw.exe" -m pombo
echo.
echo  Demonstracao abrindo em http://127.0.0.1:8766
echo  Entre como Analista Demo, senha 1234.
echo  O envio "Acompanhamento da Pasta (demonstracao)" mostra a analise feita com a Chave API IA:
echo  abra em Envios e clique em "Pre-visualizar o e-mail".
echo  A Chave API IA fica em Configuracoes (vale so para a demonstracao).
echo  Para comecar do zero: feche o Pombo da demonstracao e apague a pasta Pombo-demo.
echo.
timeout /t 10 >nul

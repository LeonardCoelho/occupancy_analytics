@echo off
REM Inicia o painel na porta 8524 e reinicia se ele cair.
REM Se o painel ja estiver no ar, sai sem fazer nada (seguro rodar varias vezes).
REM Usado pela tarefa "Painel Ocupacao" do Agendador de Tarefas do Windows.
REM
REM Funciona em qualquer PC que use esta pasta pelo OneDrive:
REM - usa o ambiente local C:\venvs\occupancy se existir (PCs configurados com scripts\configurar_pc.ps1);
REM - senao usa o .venv da pasta do projeto (PC da operacao original).
REM - cada PC grava o proprio log (logs\painel_<nome-do-pc>.log), para o OneDrive nao gerar conflito.

cd /d "%~dp0.."
if not exist logs mkdir logs
set LOG=logs\painel_%COMPUTERNAME%.log

set PY=C:\venvs\occupancy\Scripts\python.exe
if not exist "%PY%" set PY=.venv\Scripts\python.exe

netstat -ano | findstr /R /C:":8524 .*LISTENING" /C:":8524 .*ESCUTANDO" >nul
if %errorlevel%==0 exit /b 0

:loop
echo [%date% %time%] Iniciando painel na porta 8524 com %PY% >> "%LOG%"
"%PY%" -m streamlit run app.py >> "%LOG%" 2>&1
echo [%date% %time%] Painel parou. Reiniciando em 15 segundos >> "%LOG%"
ping -n 16 127.0.0.1 >nul
goto loop

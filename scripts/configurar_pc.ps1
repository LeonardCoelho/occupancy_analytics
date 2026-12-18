# Prepara um PC para rodar o painel a partir desta pasta do OneDrive e deixa-lo sempre no ar.
# Pode rodar quantas vezes quiser (nao refaz o que ja esta pronto).
#
#   powershell -ExecutionPolicy Bypass -File scripts\configurar_pc.ps1
#
# O que faz:
#   1. Instala o Python 3.14 (so para o usuario) se ainda nao tiver.
#   2. Cria o ambiente C:\venvs\occupancy (FORA do OneDrive) e instala o requirements.txt.
#      O .venv da pasta do projeto NAO e usado nem alterado: ele pertence ao PC da operacao.
#   3. Registra a tarefa "Painel Ocupacao" (ao entrar no Windows e a cada 30 min, sem janela).
#   4. Desliga suspensao e hibernacao quando o PC esta na tomada.
#   5. Sobe o painel e confere se respondeu.

$ErrorActionPreference = 'Stop'
$projeto = Split-Path -Parent $PSScriptRoot
$venv = 'C:\venvs\occupancy'
$pyBase = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'

Write-Host "Projeto: $projeto"

# 1. Python
if (-not (Test-Path $pyBase)) {
    Write-Host 'Instalando Python 3.14...'
    winget install --id Python.Python.3.14 -e --scope user --silent --accept-package-agreements --accept-source-agreements
    if (-not (Test-Path $pyBase)) { throw "Python nao encontrado em $pyBase depois da instalacao." }
}
Write-Host "Python: $pyBase"

# 2. Ambiente local
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    Write-Host "Criando ambiente $venv..."
    New-Item -ItemType Directory -Force (Split-Path $venv) | Out-Null
    & $pyBase -m venv $venv
}
Write-Host 'Instalando dependencias...'
& "$venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r (Join-Path $projeto 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falha no pip install.' }

# Dados sempre baixados neste PC (o OneDrive pode deixar so na nuvem)
attrib +P -U (Join-Path $projeto 'data\*') /S /D | Out-Null

# 3. Tarefa agendada
$bat = Join-Path $projeto 'scripts\iniciar_painel.bat'
$action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless cmd.exe /c `"$bat`""
$t1 = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$t2 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 30)
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable
Register-ScheduledTask -TaskName 'Painel Ocupacao' -Action $action -Trigger $t1, $t2 -Settings $set -Description 'Mantem o painel de ocupacao no ar (porta 8524)' -Force | Out-Null
Write-Host 'Tarefa "Painel Ocupacao" registrada.'

# 4. Energia
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0

# 5. Subir e conferir
Start-ScheduledTask -TaskName 'Painel Ocupacao'
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    try { if ((Invoke-WebRequest http://localhost:8524/_stcore/health -UseBasicParsing -TimeoutSec 5).Content -eq 'ok') { $ok = $true; break } } catch {}
    Start-Sleep 3
}
if ($ok) { Write-Host "Painel no ar: http://localhost:8524  (rede: http://$($env:COMPUTERNAME):8524)" }
else { Write-Host "Painel nao respondeu. Veja logs\painel_$($env:COMPUTERNAME).log" }

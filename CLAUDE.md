# Occupancy Analytics — instruções para o Claude

Painel Streamlit (`app.py`, porta 8524) + pipeline Excel → Parquet. Visão geral, regras de cálculo e
arquitetura estão no `README.md`.

## Este projeto roda em vários PCs

A pasta do projeto fica no **OneDrive** e é aberta em mais de um PC (todos com o mesmo usuário do Windows):

- **PC da operação**: o PC original. Mantém o painel sempre no ar para o time e usa o `.venv` da pasta do projeto.
- **Outros PCs**: usam o ambiente local `C:\venvs\occupancy`, **fora do OneDrive**,
  configurado por `scripts\configurar_pc.ps1`.

Antes de mexer em ambiente, scripts ou na tarefa agendada, confira em qual PC você está (`$env:COMPUTERNAME`
e se existe `C:\venvs\occupancy`).

### Regras para não quebrar os outros PCs

1. **Nunca apague, recrie nem rode `pip install` no `.venv` da pasta do projeto** a partir de um PC que não
   seja o da operação. O OneDrive sincroniza a pasta e o painel da operação para de funcionar. Nos outros PCs o
   `.venv` aparece "só na nuvem" (cerca de 13 mil arquivos) e é lento demais para usar.
2. **Python e dependências**: use `C:\venvs\occupancy\Scripts\python.exe` nos outros PCs. Se você mudar o
   `requirements.txt`, rode `pip install -r requirements.txt` no ambiente de **cada** PC. No da operação isso
   precisa ser feito lá.
3. **Nada que seja de um PC só pode ficar gravado na pasta do projeto**: nada de caminhos absolutos de um PC
   no código e nada de ambiente virtual. Os logs ficam separados por PC em `logs\painel_<nome-do-pc>.log`.
   O código usa caminhos relativos (`src/config.py`).
4. **Mesma versão do Python (3.14) em todos os PCs.** O `__pycache__` é sincronizado, e uma versão diferente
   só gera arquivos extras, sem quebrar nada.
5. **Painel sempre no ar**: tarefa **Painel Ocupacao** do Agendador de Tarefas, criada em cada PC. Ela roda
   `scripts\iniciar_painel.bat` escondida, ao entrar no Windows e a cada 30 minutos. O `.bat` escolhe sozinho
   o Python (`C:\venvs\occupancy` se existir, senão o `.venv`) e reinicia o painel se ele cair. Não
   precisa do VS Code aberto.
6. **Quem consegue abrir**: só o PC da operação, ligado direto na rede da empresa, serve o painel para o time.
   O notebook normalmente está no Wi-Fi de casa + VPN. Nessa situação o Firewall do Windows bloqueia o
   `python.exe` na rede pública, e a VPN não deixa outros PCs chegarem até ele. Lá o painel é só para uso local
   (`http://localhost:8524`). Liberar a porta exige administrador/TI. Não tente contornar.
7. **Atualizar as bases** (`python src/atualizar_bases.py`) em **um PC só**. Os Parquets em `data/processed`
   chegam aos outros pelo OneDrive, e o painel percebe a mudança sozinho. Rodar em dois PCs ao mesmo tempo gera
   cópias com conflito no OneDrive.
8. Os PCs **não têm git instalado** (exceto se alguém instalar). Não suponha que `git` funciona.

### Configurar um PC novo

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configurar_pc.ps1
```

O script instala o Python 3.14 se faltar, cria `C:\venvs\occupancy`, instala as dependências, deixa `data\`
sempre baixado, registra a tarefa, desliga a suspensão na tomada e sobe o painel. Pode rodar de novo sem
problema.

### Rodar manualmente / testar

```powershell
# outros PCs
C:\venvs\occupancy\Scripts\python.exe -m streamlit run app.py
C:\venvs\occupancy\Scripts\python.exe tests\test_calculos.py

# PC da operação
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Se o painel já estiver no ar pela tarefa agendada, a porta 8524 estará ocupada. Para testar sem derrubá-lo,
use outra porta: `--server.port 8525`.

Saúde do painel: `http://localhost:8524/_stcore/health` responde `ok`.

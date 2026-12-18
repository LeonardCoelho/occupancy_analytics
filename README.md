
# Occupancy Analytics

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-painel-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-gr%C3%A1ficos-3F4F75?logo=plotly&logoColor=white)
![Parquet](https://img.shields.io/badge/Parquet-pipeline-50ABF1)
![Testes](https://img.shields.io/badge/testes-pytest-0A9EDC?logo=pytest&logoColor=white)

Dashboard interativo e pipeline de dados para análise da ocupação logística por cliente.

A solução utiliza Python, pandas, Streamlit e Plotly para transformar dados operacionais em indicadores, filtros e visualizações que apoiam a identificação de clientes com alto volume carregado e ocupação abaixo da meta.

> O painel está em uso na operação, mas nenhum dado real está neste repositório. Para rodar e avaliar o projeto,
> use os **dados sintéticos**: um comando gera clientes, CDs e cargas fictícios no mesmo formato dos arquivos de origem.

**Em 1 minuto:** a ocupação é calculada de forma ponderada (Σ m³ carregado ÷ Σ m³ padrão), comparada com o ano
anterior e quebrada em motivos que **somam exatamente** a distância para a meta: cargas abaixo do mínimo do
veículo, fechamento do mês, mudança entre paletizado e estivado e restrições de cada cliente. As regras ficam
em funções puras, separadas do Streamlit e cobertas por testes.

| Clientes que mais tiram da meta | Fechamento do mês | Paletizado × Estivado |
|---|---|---|
| ![Clientes](docs/img/clientes.png) | ![Cargas e fechamento](docs/img/cargas.png) | ![Paletizado × Estivado](docs/img/paletizado_estivado.png) |

*Imagens geradas com os dados sintéticos.*

## Rodar com dados sintéticos

```bash
git clone https://github.com/LeonardCoelho/occupancy_analytics.git
cd occupancy_analytics
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/gerar_dados_sinteticos.py --pipeline  # gera os Excel em data/raw e roda extract + transform
python -m streamlit run app.py
```

Os dados sintéticos têm padrões propositais para o painel encontrar: carga paletizada ocupa menos que a
estivada e cresce contra o ano anterior, cargas depois do dia 20 saem mais vazias, clientes com restrição de
veículo ou sem carga compartilhada ocupam menos e uma transportadora lança parte das cargas paletizadas como
estivado (o pipeline corrige). Quando a base é sintética, o painel mostra um aviso na barra lateral.

Para uma demo hospedada (por exemplo, Streamlit Community Cloud), defina a variável de ambiente
`OCUPACAO_DEMO=1`: sem base, o painel gera os dados sintéticos sozinho. Sem essa variável ele nunca gera dados
fictícios por conta própria; só oferece um botão.

## Objetivo

O projeto foi desenvolvido para analisar a ocupação logística em diferentes níveis de cliente:

```text
Cliente-pai
    ↓
Cliente/unidade
    ↓
Código-filho
```

A análise começa em uma visão macro por cliente-pai, permitindo identificar os grupos com maior volume e ocupação abaixo da meta.

Depois, o usuário pode abrir o detalhamento por unidade e código-filho para investigar quais operações estão influenciando o resultado.

## Problema de negócio

Uma média simples dos percentuais de ocupação pode gerar resultados incorretos, pois considera operações pequenas e grandes com o mesmo peso.

Por esse motivo, a ocupação é calculada com base nos volumes totais:

```text
Ocupação = soma do m³ carregado ÷ soma do m³ padrão
```

Exemplo:

```text
Operação A: 1 m³ carregado ÷ 2 m³ padrão = 50%
Operação B: 80 m³ carregados ÷ 100 m³ padrão = 80%
```

A média simples seria:

```text
(50% + 80%) ÷ 2 = 65%
```

O cálculo correto é:

```text
(1 + 80) ÷ (2 + 100)
81 ÷ 102 = 79,41%
```

No dashboard, o indicador é recalculado após cada filtro utilizando os volumes do conjunto selecionado.

## Funcionalidades

- Pipeline Excel → Parquet com validação de totais (m³ carregado, m³ padrão e frete)
- Comparação Real × ano anterior (AA) no mesmo período (acumulado ou mês)
- Meta automática = ocupação AA do recorte + 0,50 p.p. (ou manual)
- Mapa clicável: o estado escolhido filtra todo o painel
- Bridge da meta ao Real com os motivos que afastaram da meta
- Impacto de cada estado e de cada cliente na meta (somam exatamente a distância para a meta)
- Causa principal por cliente, restrições operacionais (particularidades) e ação sugerida
- Ocupação dia a dia e efeito do fechamento do mês (cargas após o dia 20)
- Cargas abaixo da ocupação mínima do veículo
- Paletizado × Estivado: efeito da composição e clientes que mudaram
- Evolução mensal total e por CD

## Painel

Os filtros da barra lateral (período, CD, filtros adicionais e meta) valem para todas as páginas
e são aplicados igualmente à base analítica e à base por OC.

Fluxo: **estado → resultado → clientes que mais tiram da meta → códigos-filhos → cargas**.

| Página | Conteúdo |
|---|---|
| Resultado | Indicadores, mapa clicável, estados que mais tiram da meta, bridge meta → Real, evolução mensal (total ou por CD) |
| Clientes | Clientes prioritários (volume × ocupação e volume × impacto na meta), restrições que derrubam a ocupação, causa e ação por cliente; clique no cliente → códigos-filhos → particularidades → cargas abaixo do mínimo |
| Cargas e fechamento | Ocupação dia a dia (acumulada no mês e de cada dia), OCs abaixo do mínimo: cliente → código-filho → OCs |
| Paletizado × Estivado | Efeito da composição, ocupação de cada um e clientes que passaram a paletizar ou estivar mais |

## Regras de cálculo

Todas as regras estão em `src/calculos.py` (sem Streamlit) e cobertas por testes em `tests/`.

**Ocupação** = Σ m³ carregado ÷ Σ m³ padrão (nunca média de percentuais). Segue o indicador oficial:
linhas sem m³ padrão entram com o m³ carregado e capacidade zero.

**Meta** = ocupação do ano anterior no mesmo recorte + 0,50 p.p.

**Impacto na meta** de um cliente, código ou OC = `(m³ carregado − meta × m³ padrão) ÷ m³ padrão total do painel`.
A soma de todos é exatamente `Real − meta`.

**Impacto por estado** = contribuição do estado na variação contra o AA − peso do estado × 0,50 p.p.
Cada estado é comparado com o próprio ano anterior e a soma é exatamente `Real − meta`.

**Paletizado × Estivado** = `Σ ocupação_Real,tipo × (representatividade_Real,tipo − representatividade_AA,tipo)`:
quanto a ocupação mudou só porque a proporção entre os dois mudou contra o AA.

**Cargas abaixo do mínimo**: a ocupação da OC usa a carga inteira (Σ carregado ÷ Σ padrão da OC), então uma
OC compartilhada não vira crítica só porque a parte de cada cliente é pequena. Perda = (mínimo do veículo ×
m³ padrão − m³ carregado) ÷ m³ padrão total.

**Fechamento do mês** = `(carregado_após − ocupação_até_dia_20 × padrão_após) ÷ m³ padrão total`.

**Bridge** (meta → Real): cada barra é quanto a ocupação seria maior se o problema não tivesse acontecido —
*Paletizado × Estivado*, *fechamento do mês* (todas as cargas após o dia 20) e *cargas abaixo do mínimo*
(cargas até o dia 20). Os grupos de OCs não se sobrepõem e motivos que ajudaram não aparecem. O restante
(outros efeitos) é informado abaixo do gráfico.

**Causa principal do cliente** (`diagnostico_clientes`): o impacto na meta é separado em *perfil de carga*
(Paletizado × Estivado e veículo, avaliados pela ocupação dos outros clientes com o mesmo perfil), *cargas
abaixo do mínimo*, *fechamento do mês* e *carregamento abaixo do padrão*. As parcelas somam exatamente o
impacto; a mais negativa vira a causa.

**Correção do tipo de carregamento** (`transform.corrigir_tipo_carregamento`, aplicada em toda atualização):
uma carga lançada como *Estivado* vira *Paletizado* quando o código recebe paletizado pelo cadastro, é pedido regular
(sem ordem FO nem produto sazonal), a transportadora está em `data/config/correcao_tipo_carregamento.csv` (onde o erro de
lançamento foi confirmado) e o código é ao menos 80% paletizado na prática naquele ano. Clientes que são estivados de
verdade não são alterados. As cargas suspeitas que sobram podem ser listadas com `calculos.cargas_para_validar`.

**Restrições** vêm da planilha de particularidades: não aceita carga compartilhada, veículo limitado, não aceita
sobreposição e paletização especial. A comparação com × sem restrição usa só cargas paletizadas.

## Arquitetura

```text
data/raw/*.xlsx
      ↓  src/extract.py       (remove ordens ST e junta o cadastro de clientes)
df_ocupacao.parquet
      ↓  src/transform.py     (gera as bases e confere os totais)
ocupacao_analitica.parquet   ocupacao_cargas.parquet   particularidades_clientes.parquet
      ↓
app.py  →  filtros + contexto  →  app_pages/*.py
             src/calculos.py (regras)   src/graficos.py (gráficos e formatação)
```

## Estrutura do projeto

```text
occupancy_analytics/
├── app.py                    # entrada: dados, filtros, navegação
├── app_pages/                # resultado, clientes, cargas, paletizado_estivado
├── src/
│   ├── atualizar_bases.py    # extract + transform em um comando
│   ├── extract.py            # Excel -> df_ocupacao.parquet
│   ├── transform.py          # bases do painel + validação de totais
│   ├── calculos.py           # regras de negócio
│   ├── graficos.py           # gráficos e formatação
│   └── config.py             # pastas do projeto
├── tests/test_calculos.py
├── scripts/
│   ├── gerar_dados_sinteticos.py  # dados fictícios no formato de origem
│   └── iniciar_painel.bat
├── .streamlit/config.toml    # porta 8524, acesso pela rede, tema
└── data/                     # não versionado (inclui data/config com limites e nomes dos CDs)
```

## Tecnologias utilizadas

Python, pandas, NumPy, Streamlit, Plotly, OpenPyXL, PyArrow (Parquet), Git e GitHub.

## Qualidade dos dados

- O pipeline mostra registros recebidos, divisão Real × AA e linhas com m³ padrão vazio, zero ou negativo.
- A transformação **interrompe** se o total de m³ carregado, m³ padrão ou frete mudar entre a base original e as bases geradas.
- A extração mostra quantas linhas ficaram sem cadastro de cliente.
- Perfis de veículo sem cadastro aparecem como aviso na página de cargas.

## Como executar o projeto

### Pré-requisitos

- Python 3.11 ou superior
- Git
- Ambiente virtual Python

Passo a passo para a operação, com os arquivos reais em `data/raw/`.

### 1. Clonar o repositório

```bash
git clone https://github.com/LeonardCoelho/occupancy_analytics.git
cd occupancy_analytics
```

### 2. Criar o ambiente virtual

No Windows PowerShell:

```powershell
python -m venv .venv
```

### 3. Ativar o ambiente virtual

```powershell
.\.venv\Scripts\Activate.ps1
```

Se a execução de scripts estiver bloqueada no PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

### 4. Instalar as dependências

```powershell
python -m pip install -r requirements.txt
```

### 5. Preparar os dados

Os arquivos de origem devem ser colocados em:

```text
data/raw/
```

> Os arquivos originais não são disponibilizados neste repositório por conterem dados corporativos.

### 6. Atualizar as bases

```powershell
python src/atualizar_bases.py
```

Roda a extração e a transformação em sequência. O painel percebe sozinho que os Parquets mudaram (não precisa limpar cache).

### 7. Executar o dashboard

```powershell
python -m streamlit run app.py
```

A porta e o acesso pela rede ficam em `.streamlit/config.toml` (porta 8524). Para manter rodando e reiniciar se cair, use `scripts/iniciar_painel.bat`.

### 8. Rodar os testes

```powershell
python -m pytest tests     # ou: python tests/test_calculos.py
```

## Operação

### Nomes dos CDs

Os nomes dos CDs ficam em `data/config/cds.csv` (não vai para o GitHub), no formato `codigo;nome`.
Códigos com o mesmo nome são somados como um CD só. CD sem nome cadastrado aparece como `CD <código>`.

### Deixar o painel sempre no ar

- Link para o time: `http://<nome-do-pc>:8524` (o nome do PC não muda quando o IP muda).
- A tarefa **Painel Ocupacao** do Agendador de Tarefas roda `scripts/iniciar_painel.bat` escondido ao entrar no Windows
  e a cada 30 minutos. Se o painel já estiver no ar, ela não faz nada; se o painel cair, o próprio script reinicia.
- Registro do que acontece: `logs/painel_<nome-do-pc>.log` (um arquivo por PC).
- Suspensão e hibernação do PC desligadas quando na tomada.
- Depois de um reinício do Windows, o painel volta quando o usuário entra no Windows (a tarefa roda no usuário, sem permissão de administrador).
- Atualização mensal: trocar os Excel em `data/raw` e rodar `python src/atualizar_bases.py` (em um PC só). Não precisa reiniciar o painel.

### Vários PCs com a mesma pasta (OneDrive)

A pasta pode ser usada em mais de um PC pelo OneDrive. O PC da operação usa o `.venv` do projeto; qualquer outro PC
usa um ambiente local em `C:\venvs\occupancy`, fora do OneDrive, para não alterar o `.venv` sincronizado. Para
preparar um PC novo (Python, ambiente, dependências, tarefa agendada e energia) em um comando:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configurar_pc.ps1
```

As regras completas para trabalhar em vários PCs estão no `CLAUDE.md`.

## Segurança e privacidade

Este projeto foi desenvolvido a partir de uma necessidade real de análise logística, mas os dados corporativos não fazem parte do repositório.

Não são versionados:

- arquivos Excel de origem;
- arquivos CSV;
- arquivos Parquet;
- relatórios gerados;
- nomes e códigos reais de clientes;
- dados operacionais;
- custos de frete;
- credenciais;
- variáveis de ambiente.

A versão pública roda só com dados sintéticos e nomes fictícios (`scripts/gerar_dados_sinteticos.py`).

## Roadmap

- [X] Pipeline Excel → Parquet com validações
- [X] Dashboard em Streamlit com filtros
- [X] Comparação Real × AA e meta automática
- [X] Evolução mensal da ocupação
- [X] Base no nível da OC
- [X] Bridge meta → Real
- [X] Impacto na meta por estado e por cliente
- [X] Paletizado × Estivado por cliente
- [X] Restrições dos clientes (particularidades)
- [X] Testes automatizados das regras
- [X] Dashboard separado em módulos e páginas
- [ ] Motivo das cargas abaixo do mínimo (troca de veículo, urgência, falta de transporte)
- [ ] Peso (kg) por OC para separar carga vazia de carga limitada por peso
- [ ] Hospedagem em servidor interno com login
- [X] Dados sintéticos para versão pública
- [ ] Demo hospedada
- [ ] Explicação automática dos indicadores com IA (o código calcula, a IA só explica)

## Aprendizados do projeto

O desenvolvimento deste projeto envolveu conceitos de:

- ETL;
- qualidade de dados;
- granularidade;
- enriquecimento cadastral;
- métricas ponderadas;
- medidas não aditivas;
- modelagem analítica;
- persistência em Parquet;
- criação de aplicações de dados;
- filtros interativos;
- visualização de dados;
- versionamento com Git.

## Autor

**Leonardo Coelho**

Projeto desenvolvido como parte dos estudos e da evolução profissional em Python, Engenharia de Dados e Analytics Engineering.

"""Gera dados sinteticos no mesmo formato dos arquivos de origem.

Cria em data/raw os tres Excel que o pipeline le (ocupacao, cadastro de clientes
e particularidades) e, em data/config, os nomes dos CDs e a lista de correcao
do tipo de carregamento. Clientes, cidades, CDs e numeros sao ficticios.

Os dados nao sao aleatorios "puros": carregam padroes que o painel deve
encontrar, para a demonstracao ter historia:
- carga paletizada ocupa menos que estivada (o palete ocupa espaco), e a
  proporcao de paletizado cresce contra o AA;
- cargas depois do dia 20 (fechamento do mes) saem mais vazias;
- clientes com restricao de veiculo ou sem carga compartilhada ocupam menos;
- uma transportadora lanca parte das cargas paletizadas como estivado;
- alguns clientes pioram no ano atual, outros melhoram.

Executar:
    python scripts/gerar_dados_sinteticos.py            # gera e para
    python scripts/gerar_dados_sinteticos.py --pipeline # gera e roda extract + transform
    python scripts/gerar_dados_sinteticos.py --forcar   # sobrescreve data/raw existente
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / 'src'))

from config import CONFIG_DIR, PROCESSED_DIR, RAW_DIR  # noqa: E402

ANO_REAL = 2026
ANO_AA = ANO_REAL - 1
ULTIMO_MES_REAL = 10
ARQUIVO_MARCADOR_DEMO = PROCESSED_DIR / 'DADOS_SINTETICOS'

CDS = {101: 'CD Sudeste', 102: 'CD Sul', 103: 'CD Nordeste'}
CIDADES = {
    101: [('São Paulo', 'SP'), ('Campinas', 'SP'), ('Rio de Janeiro', 'RJ'), ('Belo Horizonte', 'MG'), ('Vitória', 'ES')],
    102: [('Curitiba', 'PR'), ('Porto Alegre', 'RS'), ('Florianópolis', 'SC'), ('Campo Grande', 'MS')],
    103: [('Recife', 'PE'), ('Salvador', 'BA'), ('Fortaleza', 'CE'), ('Natal', 'RN'), ('São Luís', 'MA')],
}
REGIAO = {'SP': 'Sudeste', 'RJ': 'Sudeste', 'MG': 'Sudeste', 'ES': 'Sudeste', 'PR': 'Sul', 'RS': 'Sul',
          'SC': 'Sul', 'MS': 'Centro-Oeste', 'PE': 'Nordeste', 'BA': 'Nordeste', 'CE': 'Nordeste',
          'RN': 'Nordeste', 'MA': 'Nordeste'}
CANAIS = ['Varejo', 'Atacado', 'Distribuidor', 'Farma']
PAIS = ['Rede Alfa', 'Atacado Beta', 'Grupo Gama', 'Mercados Delta', 'Distribuidora Épsilon', 'Rede Zeta',
        'Farma Eta', 'Atacarejo Teta', 'Grupo Iota', 'Rede Kappa', 'Comercial Lambda', 'Mercados Sigma']
# perfil na base operacional -> capacidade em m3 (igual a calculos.CAPACIDADES_PADRAO)
VEICULOS = {'VAN SECO': 7.0, 'VUC SECO': 12.0, '3/4 SECO': 18.0, 'TOCO SECO': 25.0,
            'TRUCK SECO': 42.0, 'CARRETA SECA': 82.0}
VEICULO_POR_PORTE = {'pequeno': ['VAN SECO', 'VUC SECO', '3/4 SECO'],
                     'medio': ['3/4 SECO', 'TOCO SECO', 'TRUCK SECO'],
                     'grande': ['TRUCK SECO', 'CARRETA SECA']}
TRANSPORTADORAS = [11, 12, 13, 14]
TRANSPORTADORA_COM_ERRO = 13
FRETE_POR_M3 = 95.0


def gerar_clientes(rng):
    linhas = []
    codigo = 50000
    for i, pai in enumerate(PAIS):
        cod_pai = 9000 + i
        cd = list(CDS)[i % len(CDS)]
        canal = CANAIS[i % len(CANAIS)]
        porte = ['grande', 'medio', 'pequeno'][i % 3]
        for _ in range(rng.integers(2, 6)):
            codigo += rng.integers(7, 40)
            cidade, uf = CIDADES[cd][rng.integers(len(CIDADES[cd]))]
            linhas.append({
                'Cod cliente': int(codigo), 'Cliente': f'{pai} - {cidade} {codigo % 1000:03d}',
                'Cliente curto': f'{pai.split()[-1]} {cidade} {codigo % 1000:03d}',
                'Pai curto - cod': f'{pai} - {cod_pai}', 'cod_pai': cod_pai,
                'cd': cd, 'cidade': cidade, 'uf': uf, 'canal': canal, 'porte': porte,
                'paletizado': rng.random() < 0.65,
                'nao_compartilha': rng.random() < 0.25,
                'veiculo_limitado': porte != 'pequeno' and rng.random() < 0.25,
                'nao_sobrepoe': rng.random() < 0.2,
                # tendencia do cliente no ano atual (pp de ocupacao)
                'tendencia': rng.normal(0, 0.04),
            })
    return pd.DataFrame(linhas)


def _ocupacao_alvo(rng, cliente, tipo, dia, visao, veiculo):
    base = 0.62 if tipo == 'Paletizado' else 0.74  # palete ocupa espaco
    if cliente['nao_compartilha']:
        base -= 0.08
    if cliente['veiculo_limitado']:
        base -= 0.06
    if cliente['nao_sobrepoe']:
        base -= 0.03
    if dia > 20:
        base -= 0.07
    if visao == 'Real':
        base += cliente['tendencia']
    if veiculo in ('VAN SECO', 'VUC SECO'):
        base += 0.04
    ocupacao = rng.normal(base, 0.10)
    # cauda de cargas muito vazias (urgencia, troca de veiculo)
    if rng.random() < 0.06:
        ocupacao = rng.uniform(0.15, 0.48)
    return float(np.clip(ocupacao, 0.08, 1.0))


def gerar_ocupacao(rng, clientes):
    linhas = []
    oc = 7_000_000
    por_cd = {cd: grupo for cd, grupo in clientes.groupby('cd')}
    for visao, ano, ultimo_mes in (('AA', ANO_AA, 12), ('Real', ANO_REAL, ULTIMO_MES_REAL)):
        for mes in range(1, ultimo_mes + 1):
            dias = pd.Timestamp(ano, mes, 1).days_in_month
            for cd, grupo in por_cd.items():
                for _ in range(int(rng.integers(55, 80))):
                    oc += 1
                    # fechamento do mes concentra cargas
                    dia = int(rng.integers(21, dias + 1)) if rng.random() < 0.35 else int(rng.integers(1, 21))
                    principal = grupo.iloc[rng.integers(len(grupo))]
                    veiculo = (VEICULO_POR_PORTE['pequeno'][:2] if principal['veiculo_limitado']
                               else VEICULO_POR_PORTE[principal['porte']])
                    veiculo = veiculo[rng.integers(len(veiculo))]
                    capacidade = VEICULOS[veiculo]
                    # carga compartilhada com outros clientes do mesmo CD
                    membros = [principal]
                    if not principal['nao_compartilha'] and rng.random() < 0.4:
                        extras = grupo.loc[~grupo['nao_compartilha'] & grupo['Cod cliente'].ne(principal['Cod cliente'])]
                        if len(extras):
                            membros += [extras.iloc[i] for i in rng.choice(len(extras), min(len(extras), rng.integers(1, 3)), replace=False)]
                    p_estivado = 0.25 if principal['paletizado'] else 0.7
                    if visao == 'Real':
                        p_estivado -= 0.07
                    tipo = 'Estivado' if rng.random() < p_estivado else 'Paletizado'
                    sazonal = rng.random() < (0.12 if mes in (2, 3, 10, 11) else 0.03)
                    tipo_produto = 'Sazonal' if sazonal else 'Regular'
                    tipo_ordem = 'FO' if sazonal else ('ST' if rng.random() < 0.02 else 'SO')
                    transportadora = TRANSPORTADORAS[rng.integers(len(TRANSPORTADORAS))]
                    tipo_lancado = tipo
                    if (tipo == 'Paletizado' and transportadora == TRANSPORTADORA_COM_ERRO
                            and not sazonal and rng.random() < 0.15):
                        tipo_lancado = 'Estivado'  # erro de lancamento que o pipeline corrige
                    ocupacao = _ocupacao_alvo(rng, principal, tipo, dia, visao, veiculo)
                    carregado_total = ocupacao * capacidade
                    pesos = rng.dirichlet(np.ones(len(membros)) * 2)
                    padrao_ausente = rng.random() < 0.005
                    for membro, peso in zip(membros, pesos):
                        carregado = round(carregado_total * peso, 3)
                        linhas.append({
                            'OC': oc, 'Data OC': pd.Timestamp(ano, mes, dia), 'Cod cliente': int(membro['Cod cliente']),
                            'Visão': visao, 'Filial/Fábrica': cd, 'Região': REGIAO[membro['uf']],
                            'Território': f"{REGIAO[membro['uf']]} {membro['uf']}", 'Canal': membro['canal'],
                            'Cidade': membro['cidade'], 'UF': membro['uf'], 'Perfil veículo': veiculo,
                            'Tipo carregto': tipo_lancado, 'Tipo produto': tipo_produto, 'Tp. Or.': tipo_ordem,
                            'Cod Transportadora': transportadora, 'm³ carregado': carregado,
                            # m3 padrao da OC rateado pelas linhas (como na base de origem)
                            'm³ padrão': np.nan if padrao_ausente else round(capacidade * peso, 3),
                            'R$ frete': round(capacidade * peso * FRETE_POR_M3 * rng.uniform(0.85, 1.15), 2),
                        })
    return pd.DataFrame(linhas)


def gerar_particularidades(clientes):
    colunas = {
        3: 'status', 4: 'pai', 5: 'filho', 6: 'cliente', 7: 'uf', 8: 'cidade', 10: 'canal', 12: 'palete',
        15: 'sobreposicao', 16: 'veiculo', 21: 'compartilha', 22: 'negocios', 23: 'obs', 49: 'veiculo_2',
        50: 'compartilha_2', 63: 'regra',
    }
    tabela = pd.DataFrame('', index=range(len(clientes)), columns=range(70), dtype=object)
    valores = {
        'status': 'ATIVO', 'pai': clientes['cod_pai'], 'filho': clientes['Cod cliente'],
        'cliente': clientes['Cliente'], 'uf': clientes['uf'], 'cidade': clientes['cidade'],
        'canal': clientes['canal'],
        'palete': np.where(clientes['paletizado'], 'SIM', 'NÃO'),
        'sobreposicao': np.where(clientes['nao_sobrepoe'], 'NÃO', 'SIM'),
        'veiculo': np.where(clientes['veiculo_limitado'], 'ATÉ VUC', 'SEM RESTRIÇÃO'),
        'compartilha': np.where(clientes['nao_compartilha'], 'NÃO', 'SIM'),
        'negocios': 'SIM', 'obs': np.where(clientes['veiculo_limitado'], 'Rua estreita, doca pequena', ''),
        'veiculo_2': '', 'compartilha_2': '', 'regra': '',
    }
    for posicao, nome in colunas.items():
        tabela[posicao] = valores[nome]
    tabela.columns = [f'Coluna {i}' for i in range(70)]
    return tabela


def _gravar_excel(df, caminho, linhas_titulo, aba='Planilha1'):
    with pd.ExcelWriter(caminho, engine='openpyxl') as escritor:
        df.to_excel(escritor, sheet_name=aba, index=False, startrow=linhas_titulo)
        escritor.sheets[aba].cell(row=1, column=1, value='Dados sintéticos - occupancy_analytics')


def gerar(semente=42, forcar=False):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    existentes = list(RAW_DIR.glob('*.xlsx'))
    if existentes and not forcar:
        raise SystemExit(f'data/raw já tem arquivos ({len(existentes)}). Use --forcar para sobrescrever.')
    rng = np.random.default_rng(semente)
    clientes = gerar_clientes(rng)
    ocupacao = gerar_ocupacao(rng, clientes)

    _gravar_excel(ocupacao, RAW_DIR / 'dados_ocupacao.xlsx', 2)
    _gravar_excel(clientes[['Cod cliente', 'Cliente', 'Cliente curto', 'Pai curto - cod']],
                  RAW_DIR / 'dados_clientes.xlsx', 2)
    _gravar_excel(gerar_particularidades(clientes), RAW_DIR / 'particularidade_clientes.xlsx', 3, aba='Hoja1')

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({'codigo': list(CDS), 'nome': list(CDS.values())}).to_csv(
        CONFIG_DIR / 'cds.csv', sep=';', index=False)
    pd.DataFrame({'cod_transportadora': [TRANSPORTADORA_COM_ERRO]}).to_csv(
        CONFIG_DIR / 'correcao_tipo_carregamento.csv', sep=';', index=False)

    print(f'Clientes: {len(clientes)} códigos em {clientes["Pai curto - cod"].nunique()} clientes-pai')
    print(f'Linhas de ocupação: {len(ocupacao):,} ({ocupacao["OC"].nunique():,} OCs)')


def rodar_pipeline():
    import extract
    import transform
    extract.main()
    transform.main()
    ARQUIVO_MARCADOR_DEMO.write_text('Bases geradas a partir de dados sintéticos.\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--semente', type=int, default=42)
    parser.add_argument('--forcar', action='store_true', help='sobrescreve os Excel de data/raw')
    parser.add_argument('--pipeline', action='store_true', help='roda extract + transform em seguida')
    args = parser.parse_args()
    gerar(args.semente, args.forcar)
    if args.pipeline:
        rodar_pipeline()


if __name__ == '__main__':
    main()

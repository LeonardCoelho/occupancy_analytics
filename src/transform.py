"""Transformacao: df_ocupacao.parquet -> bases usadas pelo painel.

Gera em data/processed:
- ocupacao_analitica.parquet: agregada por mes e dimensoes (indicadores e filtros);
- ocupacao_cargas.parquet: uma linha por OC x cliente x dimensoes (cargas abaixo
  do minimo, fechamento do mes e listas de OCs);
- particularidades_clientes.parquet: restricoes operacionais por codigo-filho,
  so com as colunas operacionais (sem contatos, e-mails ou dados sensiveis).

Interrompe o processamento se os totais de m3 carregado, m3 padrao ou frete
mudarem entre a base original e as bases geradas.

Executar: python src/transform.py   (ou python src/atualizar_bases.py)
"""

import numpy as np
import pandas as pd

import calculos
from config import CONFIG_DIR, PROCESSED_DIR, RAW_DIR

ARQUIVO_ENTRADA = PROCESSED_DIR / 'df_ocupacao.parquet'
ARQUIVO_ANALITICO = PROCESSED_DIR / 'ocupacao_analitica.parquet'
ARQUIVO_CARGAS = PROCESSED_DIR / 'ocupacao_cargas.parquet'
ARQUIVO_PARTICULARIDADES_ORIGEM = RAW_DIR / 'particularidade_clientes.xlsx'
ARQUIVO_PARTICULARIDADES = PROCESSED_DIR / 'particularidades_clientes.parquet'
# Transportadoras com lancamento sistematico de 'Estivado' em carga paletizada (uma por linha).
ARQUIVO_CORRECAO_TIPO = CONFIG_DIR / 'correcao_tipo_carregamento.csv'
# So corrige se o codigo e predominantemente paletizado na pratica (protege mudancas reais).
LIMITE_PREDOMINANCIA_PALETIZADO = 0.80

MESES = {
    1: 'Janeiro', 2: 'Fevereiro', 3: 'Março', 4: 'Abril', 5: 'Maio', 6: 'Junho',
    7: 'Julho', 8: 'Agosto', 9: 'Setembro', 10: 'Outubro', 11: 'Novembro', 12: 'Dezembro',
}

RENOMEAR = {
    'OC': 'oc', 'Data OC': 'data_oc', 'Cliente curto': 'cliente_unidade', 'Cod cliente': 'cod_cliente',
    'Pai curto - cod': 'cliente_pai', 'Visão': 'visao', 'Filial/Fábrica': 'cd_origem', 'Região': 'regiao',
    'Território': 'territorio', 'Canal': 'canal', 'Cidade': 'cidade', 'UF': 'uf',
    'Perfil veículo': 'perfil_veiculo', 'Tipo carregto': 'tipo_carregamento', 'Tipo produto': 'tipo_produto',
    'Tp. Or.': 'tipo_ordem', 'Cod Transportadora': 'cod_transportadora',
}

DIMENSOES = [
    'Cliente curto', 'Cod cliente', 'Pai curto - cod', 'Visão', 'Filial/Fábrica', 'Região', 'Território',
    'Canal', 'Cidade', 'UF', 'Perfil veículo', 'Tipo carregto', 'Tipo produto', 'Tp. Or.', 'Cod Transportadora',
]

# Colunas da planilha de particularidades (por posicao) que entram na base.
# Contatos, e-mails, telefones e demais campos sensiveis ficam de fora.
COLUNAS_PARTICULARIDADES = {
    3: 'status_cliente', 4: 'cod_cliente_pai', 5: 'cod_cliente_filho',
    6: 'cliente_particularidade', 7: 'uf_particularidade', 8: 'cidade_particularidade',
    10: 'canal_particularidade', 11: 'territorio_particularidade', 12: 'paletizado_especial',
    13: 'itens_por_palete', 14: 'altura_maxima', 15: 'aceita_sobreposicao',
    16: 'restricao_veiculo_cadastro', 17: 'janela_entrega', 21: 'aceita_carga_compartilhada_cadastro',
    22: 'aceita_negocios_juntos', 23: 'observacoes_operacionais', 24: 'cd_faturamento',
    30: 'agendado', 31: 'tipo_agendamento', 35: 'particularidade_agendamento', 39: 'aceita_backorder',
    40: 'pedido_expira', 41: 'prazo_expiracao_dias', 42: 'informacoes_extras', 43: 'qtd_ajudantes',
    44: 'horario_recebimento', 45: 'paga_gnre', 46: 'shelf_life', 47: 'laudo_tecnico',
    49: 'restricao_veiculo', 50: 'carga_compartilhada', 63: 'regra_de_ouro',
    66: 'data_atualizacao', 69: 'informacoes_operacoes',
}


def _soma_com_vazio(coluna):
    """Soma que devolve vazio quando todos os valores sao vazios (m3 padrao ausente)."""
    return coluna.sum(min_count=1)


def _ocupacao(carregado, padrao):
    return np.where(padrao.notna() & padrao.gt(0), carregado / padrao, np.nan)


def _normalizar_codigo(valor):
    if pd.isna(valor):
        return pd.NA
    texto = str(valor).strip().replace("'", '')
    if texto.endswith('.0'):
        texto = texto[:-2]
    digitos = ''.join(c for c in texto if c.isdigit())
    return digitos or pd.NA


def resumo_entrada(df):
    padrao = df['m³ padrão']
    print(f'Registros recebidos: {len(df):,}')
    print('Por visão:', df['Visão'].value_counts(dropna=False).to_dict())
    print(f'm³ padrão vazio: {padrao.isna().sum():,} | zero: {padrao.eq(0).sum():,} | negativo: {padrao.lt(0).sum():,}')


def base_analitica(df):
    analitica = (
        df.groupby(DIMENSOES[:4] + ['mes_numero', 'mes_nome'] + DIMENSOES[4:], dropna=False)
        .agg(
            metro_carregado=('m³ carregado', 'sum'),
            metro_padrao=('m³ padrão', _soma_com_vazio),
            qtd_ocs=('OC', 'nunique'),
            qtd_codigos_cliente=('Cod cliente', 'nunique'),
            frete_total=('R$ frete', 'sum'),
            qtd_metro_padrao_nulo=('m³ padrão', lambda coluna: coluna.isna().sum()),
        )
        .reset_index()
    )
    analitica['ocupacao'] = _ocupacao(analitica['metro_carregado'], analitica['metro_padrao'])
    analitica = analitica.rename(columns=RENOMEAR)
    colunas = [
        'cliente_unidade', 'cod_cliente', 'cliente_pai', 'visao', 'mes_numero', 'mes_nome', 'cd_origem',
        'regiao', 'territorio', 'canal', 'cidade', 'uf', 'perfil_veiculo', 'tipo_carregamento', 'tipo_produto',
        'tipo_ordem', 'cod_transportadora', 'metro_carregado', 'metro_padrao', 'ocupacao', 'qtd_ocs',
        'qtd_codigos_cliente', 'frete_total', 'qtd_metro_padrao_nulo',
    ]
    return analitica[colunas].sort_values(['mes_numero', 'cliente_unidade', 'visao']).reset_index(drop=True)


def base_cargas(df):
    dimensoes = ['OC', 'Data OC', 'Cliente curto', 'Cod cliente', 'Pai curto - cod'] + DIMENSOES[3:]
    agregacoes = dict(
        metro_carregado=('m³ carregado', 'sum'),
        metro_padrao=('m³ padrão', _soma_com_vazio),
        frete_total=('R$ frete', 'sum'),
    )
    if 'Tipo corrigido' in df:
        agregacoes['tipo_corrigido'] = ('Tipo corrigido', 'max')
    cargas = (
        df.groupby(dimensoes, dropna=False)
        .agg(**agregacoes)
        .reset_index()
    )
    cargas['ocupacao'] = _ocupacao(cargas['metro_carregado'], cargas['metro_padrao'])
    cargas['mes_numero'] = cargas['Data OC'].dt.month
    cargas['mes_nome'] = cargas['mes_numero'].map(MESES)
    return cargas.rename(columns=RENOMEAR)


def base_particularidades(origem=ARQUIVO_PARTICULARIDADES_ORIGEM):
    if not origem.exists():
        print(f'Aviso: particularidades não encontradas em {origem}')
        return None
    bruto = pd.read_excel(origem, sheet_name='Hoja1', header=3)
    mapa = {i: nome for i, nome in COLUNAS_PARTICULARIDADES.items() if i < bruto.shape[1]}
    particularidades = bruto.iloc[:, list(mapa)].copy()
    particularidades.columns = list(mapa.values())
    for coluna in ('cod_cliente_pai', 'cod_cliente_filho'):
        particularidades[coluna] = particularidades[coluna].map(_normalizar_codigo)
    particularidades = (
        particularidades.loc[particularidades['cod_cliente_filho'].notna()]
        .drop_duplicates('cod_cliente_filho', keep='last')
        .reset_index(drop=True)
    )
    # A planilha mistura texto e numeros em algumas colunas: tudo como texto.
    for coluna in particularidades.select_dtypes(include='object').columns:
        particularidades[coluna] = particularidades[coluna].astype('string')
    return particularidades


def corrigir_tipo_carregamento(df, codigos_recebem_paletizado, transportadoras,
                               limite=LIMITE_PREDOMINANCIA_PALETIZADO):
    """Corrige 'Estivado' lancado em carga que e paletizada (erro sistematico de lancamento).

    Uma linha vira 'Paletizado' quando, ao mesmo tempo:
    - o codigo do cliente recebe paletizado pelo cadastro de particularidades;
    - e pedido regular (produto Regular e ordem diferente de FO);
    - esta como 'Estivado' e a transportadora esta na lista de correcao;
    - o codigo e predominantemente paletizado na pratica naquele ano (>= limite do
      volume, sem contar as linhas candidatas). Assim clientes que sao estivados de
      verdade, mesmo com cadastro desatualizado, nao sao alterados.
    Devolve o df corrigido com a coluna 'Tipo corrigido' (True nas linhas alteradas).
    """
    df = df.copy()
    codigo = df['Cod cliente'].map(calculos.normalizar_codigo)
    candidata = (
        codigo.isin(codigos_recebem_paletizado)
        & df['Tipo produto'].eq('Regular') & df['Tp. Or.'].ne('FO')
        & df['Tipo carregto'].eq('Estivado') & df['Cod Transportadora'].isin(transportadoras)
    )
    paletizado = df['m³ carregado'].where(df['Tipo carregto'].eq('Paletizado'), 0.0)
    estivado = df['m³ carregado'].where(df['Tipo carregto'].eq('Estivado') & ~candidata, 0.0)
    chave = [df['Visão'], codigo]
    total_pal = paletizado.groupby(chave).transform('sum')
    total_est = estivado.groupby(chave).transform('sum')
    predominante = (total_pal / (total_pal + total_est)).fillna(0) >= limite
    corrigir = candidata & predominante
    df.loc[corrigir, 'Tipo carregto'] = 'Paletizado'
    df['Tipo corrigido'] = corrigir
    return df


def carregar_transportadoras_correcao(arquivo=ARQUIVO_CORRECAO_TIPO):
    if not arquivo.exists():
        print(f'Aviso: sem correção de tipo de carregamento ({arquivo.name} não encontrado).')
        return []
    return pd.read_csv(arquivo, sep=';', dtype=str)['cod_transportadora'].str.strip().astype(int).tolist()


def validar_totais(original, **bases):
    """Interrompe se m3 carregado, m3 padrao ou frete mudarem em alguma base."""
    pares = {'m³ carregado': 'metro_carregado', 'm³ padrão': 'metro_padrao', 'R$ frete': 'frete_total'}
    for nome_base, base in bases.items():
        for coluna_original, coluna_base in pares.items():
            esperado, obtido = original[coluna_original].sum(), base[coluna_base].sum()
            if not np.isclose(esperado, obtido):
                raise ValueError(f'{nome_base}: total de {coluna_original} mudou ({esperado:,.4f} -> {obtido:,.4f}).')
    print('Totais de m³ carregado, m³ padrão e frete conferidos.')


def main():
    df = pd.read_parquet(ARQUIVO_ENTRADA)
    resumo_entrada(df)
    df['mes_numero'] = df['Data OC'].dt.month
    df['mes_nome'] = df['mes_numero'].map(MESES)

    particularidades = base_particularidades()
    if particularidades is not None:
        particularidades.to_parquet(ARQUIVO_PARTICULARIDADES, index=False)
        print(f'Particularidades: {len(particularidades):,} códigos -> {ARQUIVO_PARTICULARIDADES.name}')
        restricoes = calculos.restricoes_por_codigo(particularidades)
        recebem_paletizado = set(restricoes.loc[restricoes['palete_especial'], 'cod_cliente'])
        df = corrigir_tipo_carregamento(df, recebem_paletizado, carregar_transportadoras_correcao())
        corrigidas = df.loc[df['Tipo corrigido']].groupby('Visão')['OC'].nunique().to_dict()
        print(f'Tipo de carregamento corrigido para Paletizado (OCs por visão): {corrigidas or "nenhuma"}')

    analitica = base_analitica(df)
    cargas = base_cargas(df)
    validar_totais(df, analitica=analitica, cargas=cargas)

    analitica.to_parquet(ARQUIVO_ANALITICO, index=False)
    cargas.to_parquet(ARQUIVO_CARGAS, index=False)
    print(f'Base analítica: {len(analitica):,} linhas -> {ARQUIVO_ANALITICO.name}')
    print(f'Base por OC: {len(cargas):,} linhas, {cargas["oc"].nunique():,} OCs -> {ARQUIVO_CARGAS.name}')


if __name__ == '__main__':
    main()

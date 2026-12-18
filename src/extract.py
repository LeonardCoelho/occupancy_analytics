"""Extracao: Excel de origem -> df_ocupacao.parquet.

Le data/raw/dados_ocupacao.xlsx e data/raw/dados_clientes.xlsx, remove as ordens
fora do escopo (ST) e junta o cadastro de clientes.

Executar: python src/extract.py   (ou python src/atualizar_bases.py)
"""

import pandas as pd

from config import PROCESSED_DIR, RAW_DIR

TIPOS_ORDEM_EXCLUIDOS = ['ST']


def main():
    # Base real substitui a demo: tira o aviso de dados sinteticos.
    (PROCESSED_DIR / 'DADOS_SINTETICOS').unlink(missing_ok=True)
    ocupacao = pd.read_excel(RAW_DIR / 'dados_ocupacao.xlsx', header=2)
    clientes = pd.read_excel(RAW_DIR / 'dados_clientes.xlsx', header=2)

    ocupacao = ocupacao.loc[~ocupacao['Tp. Or.'].isin(TIPOS_ORDEM_EXCLUIDOS)].copy()
    ocupacao = ocupacao.merge(clientes, on='Cod cliente', how='left', validate='many_to_one')

    real = ocupacao.loc[ocupacao['Visão'].eq('Real')]
    sem_cadastro = ocupacao['Cliente'].isna()
    print(f'Registros: {len(ocupacao):,} (Real: {len(real):,})')
    print(f'Ocupação Real: {real["m³ carregado"].sum() / real["m³ padrão"].sum():.4%}')
    print(f'Linhas sem cadastro de cliente: {sem_cadastro.sum():,} '
          f'({ocupacao.loc[sem_cadastro, "Cod cliente"].nunique():,} códigos)')

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ocupacao.to_parquet(PROCESSED_DIR / 'df_ocupacao.parquet', index=False)
    print(f'Base exportada para {PROCESSED_DIR / "df_ocupacao.parquet"}')


if __name__ == '__main__':
    main()

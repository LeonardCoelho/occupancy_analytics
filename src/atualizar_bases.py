"""Atualiza todas as bases do painel em um unico comando.

    python src/atualizar_bases.py

Roda a extracao (Excel -> df_ocupacao.parquet) e a transformacao (bases do
painel). O painel percebe sozinho os Parquets novos; nao precisa reinicia-lo.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extract  # noqa: E402
import transform  # noqa: E402

for nome, etapa in (('Extração', extract.main), ('Transformação', transform.main)):
    inicio = time.perf_counter()
    print(f'\n=== {nome} ===')
    etapa()
    print(f'=== {nome} concluída em {time.perf_counter() - inicio:.1f}s ===')

print('\nBases atualizadas. Recarregue o painel no navegador.')

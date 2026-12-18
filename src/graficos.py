"""Gráficos Plotly e formatadores do painel (padrão brasileiro)."""

import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Paleta única do painel
COR_POSITIVO = '#2E9E5B'   # na meta / ajudou
COR_NEGATIVO = '#D64545'   # abaixo da meta / prejudicou
COR_ALERTA = '#E8893A'     # atenção (abaixo da meta, acima do mínimo)
COR_NEUTRO = '#8A95A5'     # volume, contexto
COR_PRINCIPAL = '#2F6DB5'  # Real
COR_AA = '#A9B6C8'         # ano anterior
COR_META = '#D4A017'       # meta

FONTE = {'family': 'Segoe UI, Arial, sans-serif', 'size': 13}


# ---------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------

def _br(texto):
    return texto.replace(',', 'X').replace('.', ',').replace('X', '.')


def fmt_num(valor, casas=0):
    if valor is None or pd.isna(valor):
        return '–'
    return _br(f'{valor:,.{casas}f}')


def fmt_pct(valor, casas=2):
    if valor is None or pd.isna(valor):
        return '–'
    return _br(f'{valor * 100:,.{casas}f}') + '%'


def fmt_pp(valor, casas=2, sinal=True):
    if valor is None or pd.isna(valor):
        return '–'
    prefixo = '+' if sinal and valor >= 0 else ''
    return prefixo + _br(f'{valor * 100:.{casas}f}') + ' p.p.'


def fmt_var(valor, casas=1):
    if valor is None or pd.isna(valor) or np.isinf(valor):
        return '–'
    return ('+' if valor >= 0 else '') + _br(f'{valor * 100:.{casas}f}') + '%'


def _fmt(series, formatador, **kwargs):
    return series.map(lambda v: formatador(v, **kwargs))


def _layout(figura, altura, **kwargs):
    base = dict(
        height=altura, font=FONTE, margin={'l': 10, 'r': 30, 't': 60, 'b': 30},
        separators=',.',  # decimal com virgula, milhar com ponto
        legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.04, 'x': 0, 'title': None},
        hoverlabel={'font_size': 13},
        uniformtext={'minsize': 10, 'mode': 'hide'},
    )
    base.update(kwargs)
    figura.update_layout(**base)
    return figura


# ---------------------------------------------------------------------------
# Bridge
# ---------------------------------------------------------------------------

def grafico_bridge(bridge):
    etapas = bridge['etapas']
    # Nomes em ate duas linhas, sem inclinar o eixo.
    quebras = {
        'Paletizado × Estivado': 'Paletizado ×<br>Estivado', 'Fechamento do mês': 'Fechamento<br>do mês',
        'Cargas abaixo do mínimo': 'Cargas abaixo<br>do mínimo',
        'Ocupação Real': 'Ocupação<br>Real',
    }
    nomes = [quebras.get(e[0], e[0]) for e in etapas]
    valores = [e[1] for e in etapas]
    medidas = [e[2] for e in etapas]
    textos = [fmt_pct(v) if m != 'relative' else fmt_pp(v) for _, v, m in etapas]

    acumulado, pontos = 0.0, []
    for valor, medida in zip(valores, medidas):
        acumulado = valor if medida in ('absolute', 'total') else acumulado + valor
        pontos.append(acumulado)

    figura = go.Figure(go.Waterfall(
        orientation='v', measure=medidas, x=nomes, y=valores, text=textos,
        textposition='outside', textfont={'size': 14}, cliponaxis=False,
        connector={'line': {'color': '#B8C0CC', 'width': 1}},
        increasing={'marker': {'color': COR_POSITIVO}},
        decreasing={'marker': {'color': COR_NEGATIVO}},
        totals={'marker': {'color': COR_PRINCIPAL}},
        hovertemplate='<b>%{x}</b><br>%{text}<extra></extra>',
    ))
    # O Real e desenhado no valor exato; o conector do ultimo motivo nao deve ligar nele.
    figura.update_traces(connector={'mode': 'between', 'line': {'color': '#B8C0CC', 'width': 1}})
    amplitude = max(pontos) - min(pontos)
    minimo, maximo = min(pontos) - max(0.004, amplitude * 0.6), max(pontos) + max(0.004, amplitude * 0.35)
    return _layout(
        figura, 460, showlegend=False, waterfallgap=0.3,
        margin={'l': 10, 'r': 20, 't': 30, 'b': 10},
        xaxis={'tickangle': 0, 'tickfont': {'size': 13}},
        yaxis={'tickformat': '.1%', 'range': [max(0, minimo), min(1, maximo)], 'title': None},
    )


# ---------------------------------------------------------------------------
# Evolução mensal
# ---------------------------------------------------------------------------

def grafico_evolucao(evolucao):
    figura = go.Figure()
    figura.add_trace(go.Scatter(
        x=evolucao['mes_nome'], y=evolucao['ocupacao_aa'], name='Ano anterior',
        mode='lines+markers', line={'color': COR_AA, 'width': 2},
        hovertemplate='%{x}<br>AA: %{y:.2%}<extra></extra>',
    ))
    figura.add_trace(go.Scatter(
        x=evolucao['mes_nome'], y=evolucao['meta'], name='Meta',
        mode='lines', line={'color': COR_META, 'dash': 'dash', 'width': 2},
        hovertemplate='%{x}<br>Meta: %{y:.2%}<extra></extra>',
    ))
    figura.add_trace(go.Scatter(
        x=evolucao['mes_nome'], y=evolucao['ocupacao_real'], name='Real',
        mode='lines+markers+text', line={'color': COR_PRINCIPAL, 'width': 3}, marker={'size': 8},
        text=_fmt(evolucao['ocupacao_real'], fmt_pct, casas=1), textfont={'size': 11, 'color': COR_PRINCIPAL},
        textposition=['top center' if r >= max(a if pd.notna(a) else 0, m if pd.notna(m) else 0) else 'bottom center'
                      for r, a, m in zip(evolucao['ocupacao_real'], evolucao['ocupacao_aa'], evolucao['meta'])],
        cliponaxis=False,
        hovertemplate='%{x}<br>Real: %{y:.2%}<extra></extra>',
    ))
    valores = pd.concat([evolucao['ocupacao_real'], evolucao['ocupacao_aa'], evolucao['meta']]).dropna()
    folga = max((valores.max() - valores.min()) * 0.15, 0.005) if not valores.empty else 0.01
    return _layout(
        figura, 380, hovermode='x unified',
        yaxis={'tickformat': '.0%', 'title': None,
               'range': [valores.min() - folga, valores.max() + folga] if not valores.empty else None},
    )


def grafico_evolucao_cd(tabela, totais_cd=None):
    """Um mini-grafico por CD (Real, ano anterior e meta), lado a lado.

    totais_cd: {cd: (ocupacao_real_acumulada, meta_acumulada)} para o titulo de cada CD.
    """
    from plotly.subplots import make_subplots
    volume = tabela.groupby('cd')['metro_carregado_real'].sum().sort_values(ascending=False)
    cds = [cd for cd in volume.index if volume[cd] > 0]
    colunas = 3
    linhas = max(1, -(-len(cds) // colunas))
    titulos = []
    for cd in cds:
        if totais_cd and cd in totais_cd:
            real, meta = totais_cd[cd]
            cor = COR_POSITIVO if pd.notna(real) and pd.notna(meta) and real >= meta else COR_NEGATIVO
            titulos.append(f"<b>{cd}</b>  <span style='color:{cor}'>{fmt_pct(real, 1)}</span>")
        else:
            titulos.append(f'<b>{cd}</b>')
    figura = make_subplots(rows=linhas, cols=colunas, subplot_titles=titulos, shared_xaxes=True,
                           vertical_spacing=0.16, horizontal_spacing=0.06)
    ordem_meses = tabela.sort_values('mes_numero')['mes_nome'].drop_duplicates().tolist()
    abreviado = {m: m[:3] for m in ordem_meses}
    for i, cd in enumerate(cds):
        linha, coluna = i // colunas + 1, i % colunas + 1
        parte = tabela.loc[tabela['cd'].eq(cd)].sort_values('mes_numero')
        x = parte['mes_nome'].map(abreviado)
        primeiro = i == 0
        figura.add_trace(go.Scatter(
            x=x, y=parte['meta'], name='Meta', legendgroup='meta', showlegend=primeiro, mode='lines',
            line={'color': COR_META, 'dash': 'dash', 'width': 1.5},
            hovertemplate=f'{cd} · %{{x}}<br>Meta: %{{y:.1%}}<extra></extra>',
        ), row=linha, col=coluna)
        figura.add_trace(go.Scatter(
            x=x, y=parte['ocupacao_aa'], name='Ano anterior', legendgroup='aa', showlegend=primeiro, mode='lines',
            line={'color': COR_AA, 'width': 2},
            hovertemplate=f'{cd} · %{{x}}<br>AA: %{{y:.1%}}<extra></extra>',
        ), row=linha, col=coluna)
        figura.add_trace(go.Scatter(
            x=x, y=parte['ocupacao_real'], name='Real', legendgroup='real', showlegend=primeiro, mode='lines+markers',
            line={'color': COR_PRINCIPAL, 'width': 3}, marker={'size': 5},
            customdata=_fmt(parte['metro_carregado_real'], fmt_num),
            hovertemplate=f'<b>{cd}</b> · %{{x}}<br>Real: %{{y:.1%}}<br>Volume: %{{customdata}} m³<extra></extra>',
        ), row=linha, col=coluna)
    figura.update_yaxes(tickformat='.0%', nticks=4)
    figura.update_xaxes(categoryorder='array', categoryarray=[abreviado[m] for m in ordem_meses], tickfont={'size': 10})
    figura.update_annotations(font={'size': 13})
    return _layout(figura, 280 * linhas + 80, hovermode='closest', margin={'l': 10, 'r': 10, 't': 50, 'b': 60},
                   legend={'orientation': 'h', 'yanchor': 'top', 'y': -0.06, 'x': 0.5, 'xanchor': 'center', 'title': None})


# ---------------------------------------------------------------------------
# Clientes prioritários: volume à esquerda, ocupação à direita
# ---------------------------------------------------------------------------

def grafico_prioridades(dados, coluna, meta):
    dados = dados.iloc[::-1].reset_index(drop=True)
    maior = dados['metro_carregado_real'].max()
    volume_relativo = dados['metro_carregado_real'] / maior if maior > 0 else 0

    hover_volume = pd.DataFrame({
        'real': _fmt(dados['metro_carregado_real'], fmt_num),
        'aa': _fmt(dados['metro_carregado_aa'], fmt_num),
        'var': _fmt(dados['variacao_volume_pct'], fmt_var),
        'part': _fmt(dados['participacao_volume_real'], fmt_pct),
    })
    hover_ocup = pd.DataFrame({
        'real': _fmt(dados['ocupacao_real'], fmt_pct),
        'aa': _fmt(dados['ocupacao_aa'], fmt_pct),
        'var': _fmt(dados['variacao_ocupacao_pp'], fmt_pp),
        'impacto': _fmt(dados['impacto_meta_pp'], fmt_pp),
        'causa': dados['causa'] if 'causa' in dados else '',
    })

    figura = go.Figure()
    figura.add_trace(go.Bar(
        x=volume_relativo, base=[-1.0] * len(dados), y=dados[coluna], orientation='h',
        name='Volume Real', marker_color=COR_NEUTRO,
        text=dados['metro_carregado_real'].map(lambda v: f'{fmt_num(v)} m³'),
        textposition='inside', insidetextanchor='start', textfont={'color': '#FFFFFF', 'size': 12},
        customdata=hover_volume.to_numpy(),
        hovertemplate=(
            '<b>%{y}</b><br>Volume Real: %{customdata[0]} m³<br>Volume AA: %{customdata[1]} m³<br>'
            'Variação: <b>%{customdata[2]}</b><br>% do volume total: %{customdata[3]}<extra></extra>'
        ),
    ))
    cores = np.where(dados['ocupacao_real'] >= meta, COR_POSITIVO, COR_NEGATIVO)
    figura.add_trace(go.Bar(
        x=dados['ocupacao_real'], base=1.0 - dados['ocupacao_real'], y=dados[coluna], orientation='h',
        name='Ocupação Real', marker_color=cores,
        text=_fmt(dados['ocupacao_real'], fmt_pct, casas=1),
        textposition='inside', insidetextanchor='start', textfont={'color': '#FFFFFF', 'size': 12},
        customdata=hover_ocup.to_numpy(),
        hovertemplate=(
            '<b>%{y}</b><br>Ocupação Real: %{customdata[0]}<br>Ocupação AA: %{customdata[1]}<br>'
            'Variação: <b>%{customdata[2]}</b><br>Impacto na meta: <b>%{customdata[3]}</b><br>'
            'Causa principal: %{customdata[4]}<extra></extra>'
        ),
    ))
    figura.add_vline(x=1.0 - meta, line_dash='dash', line_color=COR_META, line_width=2)
    # Rotulo da meta acima da area do grafico (nao cobre a primeira barra).
    figura.add_annotation(x=1.0 - meta, y=1, xref='x', yref='paper', yanchor='bottom', yshift=4, showarrow=False,
                          text=f'<b>Meta {fmt_pct(meta, 1)}</b>', font={'color': COR_META, 'size': 12})
    figura.add_vline(x=0, line_color='rgba(128,128,128,0.35)', line_width=1)
    return _layout(
        figura, max(460, len(dados) * 34), barmode='overlay', bargap=0.25, showlegend=False,
        xaxis={'range': [-1.02, 1.02], 'showticklabels': False, 'showgrid': False, 'zeroline': False,
               'title': {'text': '◀ Volume Real          Ocupação Real ▶', 'font': {'size': 12}}},
        yaxis={'title': None, 'automargin': True},
    )


def grafico_volume_impacto(dados, coluna, meta):
    """Volume a esquerda e impacto na meta a direita, lado a lado por cliente."""
    from plotly.subplots import make_subplots
    dados = dados.iloc[::-1].reset_index(drop=True)
    figura = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.02, column_widths=[0.45, 0.55])
    figura.add_trace(go.Bar(
        x=dados['metro_carregado_real'], y=dados[coluna], orientation='h', marker_color=COR_NEUTRO,
        text=dados['metro_carregado_real'].map(lambda v: f'{fmt_num(v)} m³'), textposition='inside',
        insidetextanchor='end', textfont={'color': '#FFFFFF', 'size': 12},
        customdata=np.column_stack([_fmt(dados['metro_carregado_aa'], fmt_num), _fmt(dados['variacao_volume_pct'], fmt_var),
                                    _fmt(dados['participacao_volume_real'], fmt_pct)]),
        hovertemplate='<b>%{y}</b><br>Volume Real: %{x:,.0f} m³<br>Volume AA: %{customdata[0]} m³'
                      '<br>Variação: <b>%{customdata[1]}</b><br>% do volume total: %{customdata[2]}<extra></extra>',
    ), row=1, col=1)
    figura.add_trace(go.Bar(
        x=dados['impacto_meta_pp'], y=dados[coluna], orientation='h',
        marker_color=np.where(dados['impacto_meta_pp'] >= 0, COR_POSITIVO, COR_NEGATIVO),
        text=_fmt(dados['impacto_meta_pp'], fmt_pp), textposition='outside', cliponaxis=False,
        customdata=np.column_stack([
            _fmt(dados['ocupacao_real'], fmt_pct), _fmt(dados['ocupacao_aa'], fmt_pct),
            _fmt(dados['variacao_ocupacao_pp'], fmt_pp), _fmt(dados['metro_carregado_real'], fmt_num),
            dados['causa'] if 'causa' in dados else [''] * len(dados),
        ]),
        hovertemplate='<b>%{y}</b><br>Impacto na meta: <b>%{text}</b><br>Ocupação Real: %{customdata[0]}'
                      '<br>Ocupação AA: %{customdata[1]} (%{customdata[2]})<br>Meta: ' + fmt_pct(meta)
                      + '<br>Volume: %{customdata[3]} m³<br>Causa principal: %{customdata[4]}<extra></extra>',
    ), row=1, col=2)
    menor, maior = min(dados['impacto_meta_pp'].min(), 0), max(dados['impacto_meta_pp'].max(), 0)
    folga = (maior - menor) * 0.3 or 0.001
    figura.update_xaxes(autorange='reversed', showticklabels=False, showgrid=False, title_text='◀ Volume Real', row=1, col=1)
    figura.update_xaxes(tickformat='.2%', range=[menor - folga, maior + folga], zeroline=True, zerolinecolor='#8A95A5',
                        title_text='Impacto na meta ▶', row=1, col=2)
    figura.update_yaxes(automargin=True, row=1, col=1)
    return _layout(figura, max(460, len(dados) * 34), showlegend=False, bargap=0.25,
                   margin={'l': 10, 'r': 20, 't': 20, 'b': 40})


# ---------------------------------------------------------------------------
# Barras horizontais de pontos perdidos (ranking)
# ---------------------------------------------------------------------------

def grafico_pontos(dados, coluna, valor, titulo_valor, extra_hover=None):
    dados = dados.iloc[::-1].reset_index(drop=True)
    cores = np.where(dados[valor] >= 0, COR_POSITIVO, COR_NEGATIVO)
    hover = '<b>%{y}</b><br>' + titulo_valor + ': %{text}'
    customdata = None
    if extra_hover:
        customdata = pd.DataFrame({rotulo: serie for rotulo, serie in extra_hover.items()}).to_numpy()
        hover += ''.join(f'<br>{rotulo}: %{{customdata[{i}]}}' for i, rotulo in enumerate(extra_hover))
    figura = go.Figure(go.Bar(
        x=dados[valor], y=dados[coluna], orientation='h', marker_color=cores,
        text=_fmt(dados[valor], fmt_pp), textposition='outside', cliponaxis=False,
        customdata=customdata, hovertemplate=hover + '<extra></extra>',
    ))
    menor, maior = min(dados[valor].min(), 0), max(dados[valor].max(), 0)
    folga = (maior - menor) * 0.35 or 0.001
    return _layout(
        figura, max(320, len(dados) * 30), showlegend=False, margin={'l': 10, 'r': 20, 't': 20, 'b': 30},
        xaxis={'tickformat': '.2%', 'title': None, 'zeroline': True,
               'range': [menor - (folga if menor < 0 else 0), maior + (folga if maior > 0 else folga * 0.1)]},
        yaxis={'title': None, 'automargin': True},
    )


# ---------------------------------------------------------------------------
# Restrições operacionais
# ---------------------------------------------------------------------------

def grafico_restricoes(tabela, meta):
    tabela = tabela.iloc[::-1]
    figura = go.Figure()
    figura.add_trace(go.Bar(
        y=tabela['restricao'], x=tabela['ocupacao_sem'], orientation='h', name='Sem a restrição',
        marker_color=COR_AA, text=_fmt(tabela['ocupacao_sem'], fmt_pct, casas=1), textposition='outside',
        hovertemplate='<b>%{y}</b><br>Sem a restrição: %{x:.1%}<extra></extra>',
    ))
    figura.add_trace(go.Bar(
        y=tabela['restricao'], x=tabela['ocupacao_com'], orientation='h', name='Com a restrição',
        marker_color=np.where(tabela['ocupacao_com'] >= meta, COR_POSITIVO, COR_NEGATIVO),
        text=_fmt(tabela['ocupacao_com'], fmt_pct, casas=1), textposition='outside',
        customdata=np.column_stack([_fmt(tabela['participacao_volume'], fmt_pct, casas=0), tabela['clientes']]),
        hovertemplate='<b>%{y}</b><br>Com a restrição: %{x:.1%}<br>%{customdata[0]} do volume'
                      '<br>%{customdata[1]} clientes<extra></extra>',
    ))
    figura.add_vline(x=meta, line_dash='dash', line_color=COR_META, line_width=2)
    return _layout(
        figura, max(300, len(tabela) * 80), barmode='group', bargap=0.3, margin={'l': 10, 'r': 20, 't': 50, 'b': 20},
        xaxis={'tickformat': '.0%', 'range': [0, 1.02], 'title': f'Linha amarela: meta {fmt_pct(meta, 1)}'},
        yaxis={'title': None, 'automargin': True},
    )


# ---------------------------------------------------------------------------
# Ocupação dia a dia
# ---------------------------------------------------------------------------

def grafico_ocupacao_dia(dia_real, dia_aa, meta, corte):
    """Em cima: ocupacao acumulada no mes (com zoom). Embaixo: ocupacao de cada dia."""
    from plotly.subplots import make_subplots
    figura = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.64, 0.36], vertical_spacing=0.06)

    # Linhas do acumulado (o mais importante): grossas e com zoom no eixo.
    figura.add_trace(go.Scatter(
        x=dia_aa['dia'], y=dia_aa['ocupacao_acumulada'], name='Acumulada no mês – ano anterior',
        mode='lines', line={'color': COR_NEUTRO, 'width': 2, 'dash': 'dot'},
        hovertemplate='Dia %{x}<br>Acumulada AA: %{y:.2%}<extra></extra>',
    ), row=1, col=1)
    figura.add_trace(go.Scatter(
        x=dia_real['dia'], y=dia_real['ocupacao_acumulada'], name='Acumulada no mês – Real',
        mode='lines+markers', line={'color': COR_PRINCIPAL, 'width': 4}, marker={'size': 6},
        hovertemplate='Dia %{x}<br>Acumulada Real: %{y:.2%}<extra></extra>',
    ), row=1, col=1)
    figura.add_hline(y=meta, line_dash='dash', line_color=COR_META, line_width=1.5, row=1, col=1,
                     annotation_text=f'Meta {fmt_pct(meta, 1)}', annotation_position='bottom left',
                     annotation_font_color=COR_META)

    validos = dia_real.dropna(subset=['ocupacao_acumulada'])
    no_corte = validos.loc[validos['dia'] <= corte].tail(1)
    final = validos.tail(1)
    for ponto, rotulo, ax, ay in ((no_corte, f'Até o dia {corte}', -40, -42), (final, 'Fechou', -70, 38)):
        if ponto.empty:
            continue
        figura.add_annotation(
            x=ponto['dia'].iloc[0], y=ponto['ocupacao_acumulada'].iloc[0], row=1, col=1,
            text=f"<b>{rotulo}: {fmt_pct(ponto['ocupacao_acumulada'].iloc[0])}</b>",
            showarrow=True, arrowhead=2, ax=ax, ay=ay,
            bgcolor='rgba(255,255,255,0.95)', bordercolor=COR_PRINCIPAL, font={'color': COR_PRINCIPAL, 'size': 12},
        )

    # Barras: ocupacao de cada dia, fechamento em laranja.
    figura.add_trace(go.Bar(
        x=dia_real['dia'], y=dia_real['ocupacao_dia'], name='Ocupação do dia (Real)',
        marker_color=np.where(dia_real['dia'] > corte, COR_ALERTA, COR_AA),
        hovertemplate='Dia %{x}<br>Ocupação do dia: %{y:.1%}<extra></extra>',
    ), row=2, col=1)

    for linha in (1, 2):
        figura.add_vrect(x0=corte + 0.5, x1=31.5, fillcolor=COR_ALERTA, opacity=0.08, line_width=0, row=linha, col=1)
    figura.add_annotation(x=31.4, y=1, xref='x2', yref='y2 domain', text='Fechamento', showarrow=False,
                          xanchor='right', yanchor='top', font={'color': COR_ALERTA, 'size': 12})

    acumulados = pd.concat([dia_real['ocupacao_acumulada'], dia_aa['ocupacao_acumulada'], pd.Series([meta])]).dropna()
    baixo, alto = acumulados.min(), acumulados.max()
    folga = max((alto - baixo) * 0.15, 0.003)
    diarios = dia_real['ocupacao_dia'].dropna()
    figura.update_yaxes(tickformat='.1%', range=[baixo - folga * 2, alto + folga * 2], title_text='Acumulada', row=1, col=1)
    figura.update_yaxes(tickformat='.0%', range=[max(0, (diarios.min() if not diarios.empty else 0.4) - 0.05), 1],
                        title_text='Do dia', row=2, col=1)
    figura.update_xaxes(dtick=1, range=[0.5, 31.5], row=2, col=1, title_text='Dia do mês')
    figura.update_xaxes(dtick=1, range=[0.5, 31.5], row=1, col=1)
    return _layout(figura, 560, bargap=0.15, hovermode='x unified', margin={'l': 10, 'r': 20, 't': 40, 'b': 40})


# ---------------------------------------------------------------------------
# Paletizado × Estivado
# ---------------------------------------------------------------------------

def grafico_tipo(detalhe):
    figura = go.Figure()
    for visao, cor, nome in (('aa', COR_AA, 'Ano anterior'), ('real', COR_PRINCIPAL, 'Real')):
        figura.add_trace(go.Bar(
            x=detalhe['tipo_carregamento'], y=detalhe[f'representatividade_{visao}'], name=f'% do volume – {nome}',
            marker_color=cor, text=_fmt(detalhe[f'representatividade_{visao}'], fmt_pct, casas=1),
            textposition='outside', hovertemplate='%{x}<br>' + nome + ': %{y:.1%} do volume<extra></extra>',
        ))
    representatividade = _layout(figura, 320, barmode='group', yaxis={'tickformat': '.0%', 'title': None, 'range': [0, 1.05]})

    figura = go.Figure()
    for visao, cor, nome in (('aa', COR_AA, 'Ano anterior'), ('real', COR_PRINCIPAL, 'Real')):
        figura.add_trace(go.Bar(
            x=detalhe['tipo_carregamento'], y=detalhe[f'ocupacao_{visao}'], name=f'Ocupação – {nome}',
            marker_color=cor, text=_fmt(detalhe[f'ocupacao_{visao}'], fmt_pct, casas=1),
            textposition='outside', hovertemplate='%{x}<br>' + nome + ': %{y:.1%}<extra></extra>',
        ))
    ocupacao = _layout(figura, 320, barmode='group', yaxis={'tickformat': '.0%', 'title': None, 'range': [0, 1.05]})
    return representatividade, ocupacao


def grafico_mudanca_tipo(dados, coluna):
    """Antes e agora: como saiu o volume de cada cliente (paletizado x estivado).

    Duas barras 100% por cliente: ano anterior (esquerda) e este ano (direita).
    """
    from plotly.subplots import make_subplots
    dados = dados.sort_values('variacao_paletizado_pp').reset_index(drop=True)
    figura = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.03,
                           subplot_titles=['<b>Ano anterior</b>', '<b>Este ano</b>'])
    cores = {'Paletizado': COR_PRINCIPAL, 'Estivado': COR_ALERTA}
    for coluna_grafico, sufixo in ((1, 'aa'), (2, 'real')):
        perc_pal = dados[f'perc_paletizado_{sufixo}']
        partes = {'Paletizado': perc_pal, 'Estivado': 1 - perc_pal}
        volumes = {'Paletizado': dados[f'vol_paletizado_{sufixo}'], 'Estivado': dados[f'vol_estivado_{sufixo}']}
        for tipo, valores in partes.items():
            figura.add_trace(go.Bar(
                x=valores, y=dados[coluna], orientation='h', name=tipo, legendgroup=tipo,
                showlegend=coluna_grafico == 1, marker_color=cores[tipo],
                text=valores.map(lambda v: fmt_pct(v, 0) if pd.notna(v) and v >= 0.08 else ''),
                textposition='inside', insidetextanchor='middle', textfont={'color': '#FFFFFF', 'size': 12},
                customdata=_fmt(volumes[tipo], fmt_num),
                hovertemplate='<b>%{y}</b><br>' + tipo + ': %{x:.0%} do volume (%{customdata} m³)<extra></extra>',
            ), row=1, col=coluna_grafico)
    figura.update_xaxes(range=[0, 1], showticklabels=False, showgrid=False)
    return _layout(
        figura, max(380, len(dados) * 30 + 80), barmode='stack', bargap=0.25,
        margin={'l': 10, 'r': 10, 't': 70, 'b': 20},
        legend={'orientation': 'h', 'yanchor': 'bottom', 'y': 1.06, 'x': 0, 'title': None, 'traceorder': 'normal'},
        yaxis={'title': None, 'automargin': True},
    )


def grafico_tipo_mensal(mensal):
    """% do volume que saiu paletizado em cada mes: este ano x ano anterior."""
    mensal = mensal.sort_values('mes_numero')
    figura = go.Figure()
    for coluna, nome, cor, traco in (('perc_paletizado_aa', 'Ano anterior', COR_AA, 'dot'),
                                     ('perc_paletizado_real', 'Este ano', COR_PRINCIPAL, 'solid')):
        figura.add_trace(go.Scatter(
            x=mensal['mes_nome'], y=mensal[coluna], name=nome, mode='lines+markers',
            line={'color': cor, 'width': 3, 'dash': traco}, marker={'size': 7},
            hovertemplate='%{x}<br>' + nome + ': %{y:.0%} paletizado<extra></extra>',
        ))
    return _layout(figura, 300, hovermode='x unified',
                   yaxis={'tickformat': '.0%', 'range': [-0.05, 1.05], 'title': '% paletizado'})


# ---------------------------------------------------------------------------
# Mapa e heatmap
# ---------------------------------------------------------------------------

COORDENADAS_UF = {
    'AC': (-9.02, -70.81), 'AL': (-9.70, -34.80), 'AP': (1.41, -51.77), 'AM': (-3.47, -65.10),
    'BA': (-12.96, -41.70), 'CE': (-5.20, -39.53), 'DF': (-15.75, -46.80), 'ES': (-19.20, -38.80),
    'GO': (-15.98, -49.86), 'MA': (-5.42, -45.44), 'MT': (-12.64, -55.42), 'MS': (-20.51, -54.54),
    'MG': (-18.10, -44.38), 'PA': (-3.79, -52.48), 'PB': (-7.10, -34.50), 'PR': (-24.89, -51.55),
    'PE': (-8.15, -34.90), 'PI': (-6.60, -42.28), 'RJ': (-22.40, -40.50), 'RN': (-5.70, -34.60),
    'RS': (-30.17, -53.50), 'RO': (-10.83, -63.34), 'RR': (2.73, -61.33), 'SC': (-27.45, -50.95),
    'SP': (-22.19, -48.79), 'SE': (-10.80, -35.30), 'TO': (-10.25, -48.25),
}

# Estados pequenos demais para mostrar rotulo sem encavalar (aparecem no passar do mouse).
UFS_PEQUENAS = {'DF', 'SE', 'AL', 'PB', 'RN', 'PE', 'ES', 'RJ'}

_CODIGO_UF = {
    '11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO',
    '21': 'MA', '22': 'PI', '23': 'CE', '24': 'RN', '25': 'PB', '26': 'PE', '27': 'AL',
    '28': 'SE', '29': 'BA', '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP', '41': 'PR',
    '42': 'SC', '43': 'RS', '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF',
}


def carregar_geojson(caminho):
    with open(caminho, encoding='utf-8') as arquivo:
        geojson = json.load(arquivo)
    candidatos = ['sigla', 'SIGLA', 'uf', 'UF', 'abbrev_state', 'SIGLA_UF', 'CD_UF', 'codigo_ibge', 'id']
    for feature in geojson.get('features', []):
        prop = feature.get('properties', {})
        valor = next((prop.get(c) for c in candidatos if prop.get(c) is not None), feature.get('id'))
        texto = str(valor).upper().strip()
        uf = texto if len(texto) == 2 and texto.isalpha() else _CODIGO_UF.get(texto)
        if uf:
            feature['id'] = uf
    return geojson


def grafico_mapa(dados_uf, geojson, meta, uf_ativa=None):
    dados = dados_uf.loc[dados_uf['ocupacao_real'].notna()].copy()
    dados['ocupacao_pct'] = dados['ocupacao_real'] * 100
    dados['hover'] = (
        '<b>' + dados['uf'] + '</b><br>Ocupação Real: ' + _fmt(dados['ocupacao_real'], fmt_pct)
        + '<br>Ocupação AA: ' + _fmt(dados['ocupacao_aa'], fmt_pct)
        + '<br>Variação: ' + _fmt(dados['variacao_ocupacao_pp'], fmt_pp)
        + '<br>Volume Real: ' + _fmt(dados['metro_carregado_real'], fmt_num) + ' m³'
        + '<br>Impacto na meta: ' + _fmt(dados['impacto_meta_pp'], fmt_pp)
    )
    corte = float(np.clip(meta, 0, 1))
    escala = [[0.0, COR_NEGATIVO], [corte, COR_NEGATIVO], [corte, COR_POSITIVO], [1.0, COR_POSITIVO]]
    figura = px.choropleth(
        dados, geojson=geojson, locations='uf', featureidkey='id', color='ocupacao_pct',
        custom_data=['uf', 'hover'], color_continuous_scale=escala, range_color=[0, 100],
    )
    figura.update_traces(
        hovertemplate='%{customdata[1]}<extra></extra>', marker_line_color='#FFFFFF',
        marker_line_width=1, selector={'type': 'choropleth'},
        selected={'marker': {'opacity': 1.0}}, unselected={'marker': {'opacity': 0.4}},
    )
    if uf_ativa:
        opacidade = np.where(dados['uf'].eq(uf_ativa), 1.0, 0.35)
        figura.update_traces(marker_opacity=opacidade, selector={'type': 'choropleth'})
    rotulados = dados.loc[~dados['uf'].isin(UFS_PEQUENAS)].copy()
    dados = rotulados
    dados['lat'] = dados['uf'].map(lambda u: COORDENADAS_UF.get(u, (None, None))[0])
    dados['lon'] = dados['uf'].map(lambda u: COORDENADAS_UF.get(u, (None, None))[1])
    figura.add_trace(go.Scattergeo(
        lat=dados['lat'], lon=dados['lon'], mode='text',
        text=dados['uf'] + '<br>' + dados['ocupacao_pct'].round(0).astype(int).astype(str) + '%',
        textfont={'size': 10, 'color': '#FFFFFF', 'family': 'Segoe UI Semibold, Arial Black'},
        hoverinfo='skip', showlegend=False,
    ))
    figura.update_geos(fitbounds='locations', visible=False, bgcolor='rgba(0,0,0,0)', projection_type='mercator')
    return _layout(
        figura, 540, margin={'l': 0, 'r': 0, 't': 0, 'b': 0}, clickmode='event+select',
        paper_bgcolor='rgba(0,0,0,0)', geo={'bgcolor': 'rgba(0,0,0,0)'},
        coloraxis_showscale=False,
    )


def exibir(figura, **kwargs):
    """Mostra o grafico no Streamlit sem a barra de ferramentas do Plotly."""
    import streamlit as st
    return st.plotly_chart(figura, config={'displayModeBar': False, 'responsive': True}, **kwargs)

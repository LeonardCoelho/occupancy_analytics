"""Pagina Paletizado x Estivado: efeito da composicao e clientes que mudaram."""

import streamlit as st

import calculos as calc
import graficos as gr
from graficos import fmt_pct, fmt_pp

ctx = st.session_state['ctx']
df, meta = ctx['df'], ctx['meta']

analise = calc.analise_tipo_carregamento(df)
detalhe = analise['detalhe']
por_tipo = detalhe.set_index('tipo_carregamento')

with st.container(horizontal=True):
    st.metric(
        'Efeito na ocupação total', fmt_pp(analise['efeito_pp']),
        'a mudança ajudou' if analise['efeito_pp'] >= 0 else 'a mudança prejudicou',
        delta_color='normal' if analise['efeito_pp'] >= 0 else 'inverse', border=True,
        help='Quanto a ocupação total mudou só porque a proporção entre Paletizado e Estivado mudou contra o AA.',
    )
    for tipo in calc.TIPOS_CARREGAMENTO:
        if tipo in por_tipo.index:
            st.metric(f'Ocupação {tipo.lower()}', fmt_pct(por_tipo.loc[tipo, 'ocupacao_real'], 1),
                      f"{fmt_pp(por_tipo.loc[tipo, 'variacao_ocupacao_pp'])} vs. AA", border=True)

grafico_repr, grafico_ocup = gr.grafico_tipo(detalhe)
col_a, col_b = st.columns(2, gap='medium')
with col_a.container(border=True):
    st.markdown('##### :material/pie_chart: Quanto do volume é paletizado e estivado')
    gr.exibir(grafico_repr, key='tipo_repr')
with col_b.container(border=True):
    st.markdown('##### :material/bar_chart: Ocupação: Paletizado × Estivado')
    gr.exibir(grafico_ocup, key='tipo_ocup')
if {'Paletizado', 'Estivado'} <= set(por_tipo.index):
    st.caption(
        f"A carga paletizada ocupa {fmt_pct(por_tipo.loc['Paletizado', 'ocupacao_real'], 1)} e a estivada "
        f"{fmt_pct(por_tipo.loc['Estivado', 'ocupacao_real'], 1)}: quanto mais "
        f"{'paletizado' if por_tipo.loc['Paletizado', 'ocupacao_real'] < por_tipo.loc['Estivado', 'ocupacao_real'] else 'estivado'}"
        " no total, menor a ocupação."
    )

# --- Clientes que mudaram o tipo ---------------------------------------------------------
por_cliente = calc.tipo_carregamento_por_cliente(df, 'cliente_pai', meta)
mudaram = por_cliente.loc[
    por_cliente['perc_paletizado_aa'].notna() & por_cliente['perc_paletizado_real'].notna()
    & por_cliente['variacao_paletizado_pp'].abs().ge(0.05)
].copy()

with st.container(border=True):
    st.markdown('##### :material/swap_horiz: Clientes que mudaram a forma de carregar')
    with st.container(horizontal=True, vertical_alignment='bottom'):
        st.caption(
            'Como saiu o volume de cada cliente: **azul = paletizado**, **laranja = estivado**. '
            'Compare a barra do ano anterior com a deste ano: se o laranja cresceu, o cliente está recebendo mais carga '
            'estivada. Entram os maiores clientes que mudaram pelo menos 5 pontos.'
        )
        quantidade = st.select_slider('Quantidade', [10, 15, 20, 30], value=15, key='tipo_qtd', label_visibility='collapsed')
    if mudaram.empty:
        st.info('Nenhum cliente mudou entre Paletizado e Estivado de forma relevante neste recorte.')
        st.stop()
    destaque = mudaram.nlargest(quantidade, 'metro_carregado_real')
    gr.exibir(gr.grafico_mudanca_tipo(destaque, 'cliente_pai'), key='mudanca_tipo')

# --- Entender um cliente ---------------------------------------------------------------
with st.container(border=True):
    st.markdown('##### :material/search: Entender um cliente: onde e quando mudou')
    ordem = destaque.reindex(destaque['variacao_paletizado_pp'].abs().sort_values(ascending=False).index)
    cliente = st.selectbox('Cliente', ordem['cliente_pai'].tolist(), key='tipo_cliente', label_visibility='collapsed')
    linha = destaque.loc[destaque['cliente_pai'].eq(cliente)].iloc[0]
    total_aa = linha['vol_paletizado_aa'] + linha['vol_estivado_aa']
    total_real = linha['vol_paletizado_real'] + linha['vol_estivado_real']
    mais = 'paletizada' if linha['variacao_paletizado_pp'] > 0 else 'estivada'
    st.markdown(
        f"No ano anterior, **{fmt_pct(linha['perc_paletizado_aa'], 0)}** do volume de **{cliente}** saiu paletizado "
        f"({gr.fmt_num(linha['vol_paletizado_aa'])} de {gr.fmt_num(total_aa)} m³). "
        f"Este ano, **{fmt_pct(linha['perc_paletizado_real'], 0)}** "
        f"({gr.fmt_num(linha['vol_paletizado_real'])} de {gr.fmt_num(total_real)} m³): **mais carga {mais}**."
    )

    base_cliente = df.loc[df['cliente_pai'].eq(cliente)]
    restricoes = calc.restricoes_por_codigo(ctx['particularidades'])
    por_codigo = calc.tipo_carregamento_por_cliente(base_cliente, 'cod_cliente', meta)
    por_codigo = por_codigo.merge(
        base_cliente[['cod_cliente', 'cliente_unidade']].drop_duplicates('cod_cliente'), on='cod_cliente', how='left',
    ).merge(restricoes[['cod_cliente', 'palete_especial']], on='cod_cliente', how='left')
    por_codigo['recebe_paletizado'] = por_codigo['palete_especial'].map({True: 'Sim', False: 'Não'}).fillna('Sem cadastro')
    por_codigo['codigo_unidade'] = por_codigo['cod_cliente'] + ' - ' + por_codigo['cliente_unidade'].fillna('')
    paletizado_e_estivou = por_codigo.loc[por_codigo['palete_especial'].eq(True) & por_codigo['vol_estivado_real'].gt(0)]
    if not paletizado_e_estivou.empty:
        st.warning(
            f"Pelo cadastro, {len(paletizado_e_estivou)} código(s) deste cliente **recebem paletizado**, mas saíram "
            f"**{gr.fmt_num(paletizado_e_estivou['vol_estivado_real'].sum())} m³ estivados** este ano. "
            'Veja abaixo se foi carga sazonal (produto sazonal ou ordem FO) ou pedido regular.',
            icon=':material/warning:',
        )

    col_mes, col_codigo = st.columns([3, 2], gap='medium')
    with col_mes:
        st.caption('Mês a mês: quanto do volume saiu paletizado.')
        mensal = calc.tipo_carregamento_por_cliente(base_cliente, 'mes_numero', meta)
        mensal['mes_nome'] = mensal['mes_numero'].map(
            base_cliente.drop_duplicates('mes_numero').set_index('mes_numero')['mes_nome'])
        gr.exibir(gr.grafico_tipo_mensal(mensal), key='tipo_mensal')
    with col_codigo:
        st.caption('De onde vem a carga estivada: carga sazonal (produtos sazonais e ordens FO) ou pedido regular.')
        origem = calc.estivado_por_origem(base_cliente)
        st.dataframe(
            origem, hide_index=True,
            column_config={
                'tipo_produto': 'Produto', 'tipo_ordem': 'Ordem',
                'estivado_aa': st.column_config.NumberColumn('Estivado ano anterior (m³)', format='localized'),
                'estivado_real': st.column_config.NumberColumn('Estivado este ano (m³)', format='localized'),
            },
        )

    st.caption('Por código-filho. "Recebe paletizado" vem do cadastro de particularidades.')
    st.dataframe(
        por_codigo.sort_values('metro_carregado_real', ascending=False)[[
            'codigo_unidade', 'recebe_paletizado', 'vol_estivado_aa', 'vol_estivado_real',
            'perc_paletizado_aa', 'perc_paletizado_real',
        ]],
        hide_index=True,
        column_config={
            'codigo_unidade': st.column_config.TextColumn('Código - unidade', width='large'),
            'recebe_paletizado': 'Recebe paletizado?',
            'vol_estivado_aa': st.column_config.NumberColumn('Estivado ano anterior (m³)', format='localized'),
            'vol_estivado_real': st.column_config.NumberColumn('Estivado este ano (m³)', format='localized'),
            'perc_paletizado_aa': st.column_config.ProgressColumn('% paletizado ano anterior', format='percent', min_value=0, max_value=1),
            'perc_paletizado_real': st.column_config.ProgressColumn('% paletizado este ano', format='percent', min_value=0, max_value=1),
        },
    )

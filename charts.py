"""Camada visual compartilhada: tema Altair, formatação pt-BR e gráficos reutilizáveis.

Todos os gráficos do observatório passam por `show()`, que aplica o mesmo tema
(tipografia, cores, grade, números no padrão brasileiro) e ocupa a largura do
container. As funções de gráfico não alteram os dados: apenas ordenam, agrupam o
excedente visual em "Demais categorias" (conservando o total) e rotulam.
"""
import altair as alt
import pandas as pd
import streamlit as st

PRIMARY = '#087F8C'
ACCENT = '#C68B32'
MUTED = '#A0AEC0'
INK = '#1F2933'
SUBTLE = '#52606D'
GRID = '#E4E7EB'
# Paleta categórica validada para contraste; neutra (não usa cores partidárias).
PALETTE = ['#087F8C', '#C68B32', '#5475A8', '#8868A9', '#47A38B', '#B96B63', '#718096', '#D4A72C', '#2F6F8F', '#9C6644']
STATUS_COLORS = {
    'OK': '#087F8C', 'OK_COMPONENTES': '#087F8C', 'DIVERGENTE': '#C68B32', 'PENDENTE': '#C68B32',
    'ERRO_TECNICO': '#B85C55', 'MEDIDA_NAO_COMPARAVEL': '#8796AE', 'SEM_RELATORIO': '#CBD5E1', 'NAO_APLICAVEL': '#CBD5E1',
}
OTHER = 'Demais categorias'
FONT = '"Source Sans Pro", "Source Sans 3", sans-serif'

LOCALE = {
    'number': {'decimal': ',', 'thousands': '.', 'grouping': [3], 'currency': ['R$ ', '']},
    'time': {
        'dateTime': '%A, %e de %B de %Y. %X', 'date': '%d/%m/%Y', 'time': '%H:%M:%S',
        'periods': ['AM', 'PM'],
        'days': ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'],
        'shortDays': ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'],
        'months': ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'],
        'shortMonths': ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'],
    },
}


@alt.theme.register('brasil_eleitoral', enable=True)
def _theme():
    axis = {
        'labelFont': FONT, 'titleFont': FONT, 'labelColor': SUBTLE, 'titleColor': SUBTLE,
        'labelFontSize': 12, 'titleFontSize': 12, 'titleFontWeight': 600,
        'gridColor': GRID, 'domainColor': GRID, 'tickColor': GRID, 'labelAngle': 0, 'labelPadding': 6,
    }
    return alt.theme.ThemeConfig(config={
        'locale': LOCALE,
        'font': FONT,
        'background': 'transparent',
        'view': {'stroke': None},
        'padding': {'top': 6, 'bottom': 6, 'left': 4, 'right': 12},
        'axis': axis,
        'axisX': {'grid': False},
        'axisY': {'grid': True},
        'axisBand': {'grid': False},
        'legend': {'labelFont': FONT, 'titleFont': FONT, 'labelColor': SUBTLE, 'titleColor': SUBTLE,
                   'labelFontSize': 12, 'titleFontSize': 12, 'symbolType': 'circle', 'labelLimit': 220},
        'title': {'font': FONT, 'color': INK, 'fontSize': 14, 'anchor': 'start'},
        'range': {'category': PALETTE},
        'bar': {'color': PRIMARY},
        'line': {'color': PRIMARY, 'strokeWidth': 2.5},
        'point': {'color': PRIMARY, 'filled': True, 'size': 60},
        'text': {'font': FONT, 'color': SUBTLE, 'fontSize': 11},
    })


def show(chart):
    """Renderiza com o tema do projeto (o tema padrão do Streamlit sobrescreveria locale e cores)."""
    st.altair_chart(chart, width='stretch', theme=None)


def fmt_int(n):
    return '—' if n is None or pd.isna(n) else f'{int(round(n)):,}'.replace(',', '.')


def fmt_pct(n, digits=1):
    return '—' if n is None or pd.isna(n) else f'{n:.{digits}f}%'.replace('.', ',')


def top_with_other(frame, label, value, limit=None, other=OTHER):
    """Ordena desc e agrupa o excedente em uma linha residual, conservando o total."""
    q = frame[[label, value]].copy()
    q[label] = q[label].fillna('Não informado').astype(str)
    q = q.groupby(label, as_index=False, dropna=False)[value].sum(min_count=1).sort_values(value, ascending=False, na_position='last')
    q['_outro'] = False
    if limit and len(q) > limit:
        rest = q.iloc[limit:][value].sum(min_count=1)
        n_rest = len(q) - limit
        while other in set(q[label]):
            other += ' (agrupamento)'
        q = pd.concat([q.iloc[:limit], pd.DataFrame([{label: f'{other} ({n_rest})', value: rest, '_outro': True}])], ignore_index=True)
    total = q[value].sum(min_count=1)
    q['participacao'] = 100 * q[value] / total if pd.notna(total) and total else None
    return q


def ranked_bars(frame, label, value, title, limit=None, color=PRIMARY, percent=False, value_format=',.0f', height=None, note=True):
    """Barras horizontais ordenadas com rótulo de valor; o resíduo fica por último, em cinza."""
    if frame is None or frame.empty:
        return
    total_rows = frame[label].nunique()
    q = top_with_other(frame, label, value, limit)
    q['categoria'] = q[label].astype(str)
    hidden_rest = None
    if q._outro.any() and len(q) > 1 and q[value].iloc[-1] > 1.5 * q[value].iloc[:-1].max():
        # Cauda longa: a barra residual achataria o ranking; o resíduo vai para a legenda.
        hidden_rest = q.iloc[-1]
        q = q.iloc[:-1]
    measure = 'participacao' if percent else value
    if percent:
        q['rotulo'] = q.participacao.map(lambda x: fmt_pct(x))
    else:
        q['rotulo'] = q.apply(lambda r: fmt_int(r[value]) + ('' if pd.isna(r.participacao) else f'  ·  {fmt_pct(r.participacao)}'), axis=1)
    order = q.categoria.tolist()
    base = alt.Chart(q).encode(
        y=alt.Y('categoria:N', sort=order, title=None, axis=alt.Axis(labelLimit=260, domain=False, ticks=False)),
        x=alt.X(f'{measure}:Q', title=title if not percent else 'Participação (%)',
                axis=alt.Axis(labelExpr=AXIS_NUM, grid=True, tickCount=5) if not percent else alt.Axis(format='.0f', grid=True, tickCount=5),
                scale=alt.Scale(zero=True, nice=True)),
        tooltip=[alt.Tooltip('categoria:N', title='Categoria'),
                 alt.Tooltip(f'{value}:Q', title=title, format=value_format),
                 alt.Tooltip('participacao:Q', title='Participação (%)', format='.2f')],
    )
    bars = base.mark_bar(cornerRadiusEnd=3, height={'band': 0.72}).encode(
        color=alt.condition(alt.datum._outro, alt.value(MUTED), alt.value(color)))
    text = base.mark_text(align='left', dx=5, baseline='middle').encode(text='rotulo:N')
    h = height or max(150, min(720, 27 * len(q) + 40))
    # Espaço extra à direita para o rótulo não ser cortado.
    show((bars + text).properties(height=h))
    if note and limit and total_rows > limit:
        if hidden_rest is not None:
            st.caption(f'Exibindo as {limit} maiores de {total_rows} categorias. As outras {total_rows - limit} somam {fmt_int(hidden_rest[value])} ({fmt_pct(hidden_rest.participacao)}) e não aparecem no gráfico para não achatar o ranking; os percentuais são sobre o total do recorte. A tabela traz o recorte completo.')
        else:
            st.caption(f'Exibindo as {limit} maiores de {total_rows} categorias; as demais estão agrupadas em cinza. A tabela traz o recorte completo.')


def share_bar(parts, title=None):
    """Uma barra 100% empilhada para composição (ex.: válidos, brancos, nulos)."""
    q = pd.DataFrame(parts, columns=['categoria', 'valor']).dropna()
    q = q[q.valor > 0]
    if q.empty:
        return
    total = q.valor.sum()
    q['pct'] = 100 * q.valor / total
    q['ordem'] = range(len(q))
    q['rotulo'] = q.pct.map(lambda x: fmt_pct(x) if x >= 4 else '')
    colors = [PRIMARY, '#5FB3B3', ACCENT, '#B85C55', MUTED, '#5475A8'][:len(q)]
    base = alt.Chart(q).encode(
        x=alt.X('valor:Q', stack='normalize', axis=alt.Axis(format='%', title=None, grid=False, tickCount=5)),
        order=alt.Order('ordem:Q'),
        tooltip=[alt.Tooltip('categoria:N', title='Categoria'), alt.Tooltip('valor:Q', title='Votos', format=',.0f'),
                 alt.Tooltip('pct:Q', title='Participação (%)', format='.2f')],
    )
    bar = base.mark_bar(height=34).encode(color=alt.Color('categoria:N', sort=q.categoria.tolist(), title=None,
                                                         scale=alt.Scale(domain=q.categoria.tolist(), range=colors),
                                                         legend=alt.Legend(orient='bottom', direction='horizontal')))
    txt = base.mark_text(color='white', fontWeight=600, fontSize=12).encode(x=alt.X('valor:Q', stack='normalize', bandPosition=0.5), text='rotulo:N')
    chart = (bar + txt).properties(height=70)
    if title:
        chart = chart.properties(title=title)
    show(chart)


def status_bar(counts, label='situação', value='n', status='status', title='Quantidade'):
    """Barras de status com cores semânticas fixas."""
    if counts.empty:
        return
    domain = [s for s in STATUS_COLORS if s in set(counts[status])] + sorted(set(counts[status]) - set(STATUS_COLORS))
    rng = [STATUS_COLORS.get(s, MUTED) for s in domain]
    base = alt.Chart(counts).encode(
        y=alt.Y(f'{label}:N', sort='-x', title=None, axis=alt.Axis(labelLimit=240, domain=False, ticks=False)),
        x=alt.X(f'{value}:Q', title=title, axis=alt.Axis(tickMinStep=1, grid=True)),
        tooltip=[f'{label}:N', alt.Tooltip(f'{value}:Q', title=title)])
    chart = base.mark_bar(cornerRadiusEnd=3, height={'band': 0.7}).encode(
        color=alt.Color(f'{status}:N', legend=None, scale=alt.Scale(domain=domain, range=rng)))
    text = base.mark_text(align='left', dx=5).encode(text=f'{value}:Q')
    show((chart + text).properties(height=max(120, 34 * len(counts) + 30)))


# Eixo numérico legível em pt-BR: 1,2 mi / 350 mil / 900.
AXIS_NUM = ("abs(datum.value)>=1e6 ? format(datum.value/1e6,',.1~f')+' mi' : "
            "abs(datum.value)>=1e3 ? format(datum.value/1e3,',.0f')+' mil' : format(datum.value,',.0f')")

_CODE_COLS = {'ano', 'turno', 'zona', 'secao', 'local', 'eleicao', 'cargo_id', 'id', 'uf', 'territorio', 'nivel'}


def _is_code(col):
    c = str(col).lower()
    return c in _CODE_COLS or c.startswith(('codigo', 'numero', 'cod_', 'nr_', 'cd_')) or c.endswith(('_id', '_codigo', 'codigo'))


def _is_pct(col):
    c = str(col).lower()
    return any(k in c for k in ('percent', 'pct', 'participacao', 'taxa'))


def table(data, column_config=None, **kwargs):
    """`st.dataframe` com números formatados: códigos sem separador, contagens localizadas e percentuais com %."""
    cfg = {}
    if isinstance(data, pd.DataFrame):
        for col in data.columns:
            if not pd.api.types.is_numeric_dtype(data[col]) or pd.api.types.is_bool_dtype(data[col]):
                continue
            if _is_code(col):
                cfg[col] = st.column_config.NumberColumn(format='%d') if pd.api.types.is_integer_dtype(data[col]) else st.column_config.NumberColumn(format='plain')
            elif _is_pct(col):
                cfg[col] = st.column_config.NumberColumn(format='%.2f%%')
            else:
                cfg[col] = st.column_config.NumberColumn(format='localized')
    cfg.update(column_config or {})
    kwargs.setdefault('width', 'stretch')
    kwargs.setdefault('hide_index', True)
    return st.dataframe(data, column_config=cfg, **kwargs)

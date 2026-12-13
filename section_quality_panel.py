"""Display only published audit manifests; absent counts never become zeros."""
import json
import pandas as pd
import streamlit as st
def render_section_quality(data,csv_table,year=None,uf=None,key='global'):
    st.markdown('[Execuções e artefatos da auditoria](https://github.com/hugosgama/brasil-eleitoral/actions/workflows/section_candidate_audit.yml)')
    rows=[]
    for p in sorted((data/'section_audit').glob('*/*/manifest.json')):
        m=json.loads(p.read_text(encoding='utf-8'))
        if year is not None and m.get('ano')!=year:continue
        if uf is not None and m.get('uf')!=uf:continue
        fields=('ano','uf','status','pendencias_candidato_zona','pendencias_nominais_validos_zona','pendencias_total_votos_zona','pendencias_nulos_tecnicos_zona','chaves_nulos_tecnicos_conciliados','chaves_secao_repetidas','motivo','run_id')
        rows.append({k:m.get(k) for k in fields})
    if not rows:
        st.info('Nenhum manifesto publicado para este recorte. Não significa ausência de pendências.')
        return
    q=pd.DataFrame(rows)
    st.dataframe(q,hide_index=True,use_container_width=True)
    csv_table(q,key+'_section_audit')
    st.caption('Controle por ano e UF, não filtrado por município ou turno. OK_COMPARACOES não certifica votos válidos por seção, legenda individual ou cobertura de todas as seções.')

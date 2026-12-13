"""Display only published audit manifests; absent counts never become zeros."""
import json
import pandas as pd
import streamlit as st
from charts import table
def render_section_quality(data,csv_table,year=None,uf=None,key='global',allowed_ufs=None):
    st.markdown('[Execuções e artefatos da auditoria](https://github.com/hugosgama/brasil-eleitoral/actions/workflows/section_candidate_audit.yml)')
    rows=[]
    for p in sorted((data/'section_audit').glob('*/*/manifest.json')):
        m=json.loads(p.read_text(encoding='utf-8'))
        if year is not None and m.get('ano')!=year:continue
        if uf is not None and m.get('uf')!=uf:continue
        if allowed_ufs is not None and m.get('uf') not in allowed_ufs:continue
        fields=('ano','uf','status','pendencias_candidato_zona','pendencias_nominais_validos_zona','pendencias_total_votos_zona','pendencias_nulos_tecnicos_zona','chaves_nulos_tecnicos_conciliados','chaves_nulos_agregados_historicos','pendencias_nulos_nao_explicados','divergencias_quantidade_secoes','chaves_secoes_sem_referencia','chaves_secao_repetidas','motivo','run_id')
        rows.append({k:m.get(k) for k in fields})
    if not rows:
        st.info('Nenhum manifesto publicado para este recorte. Não significa ausência de pendências.')
        return
    q=pd.DataFrame(rows)
    table(q,hide_index=True,width='stretch')
    csv_table(q,key+'_section_audit')
    st.caption('Controle por ano e UF, não filtrado por município ou turno. OK_AGREGADO_HISTORICO indica igualdade do saldo agregado de nulos, sem validar a decomposição técnica. Contagem de seções principais é diagnóstica; não certifica identidade de todas as seções. Nenhum status certifica votos válidos por seção ou legenda individual.')

"""Explicit structural contracts for evidence/catalogues, not certification of their content.
Version 1: reviewed against schema inventory artifact 16669231446. New layouts fail closed.
"""
import re
VERSION=1
Z="ano eleicao turno cargo_id uf codigo_tse zona"
K="ano eleicao turno cargo_id uf codigo_tse"
REC="ano codigo diferenca fonte nivel nome observado origem referencia status teste uf"
CAND=Z+" votos_candidatos nominal_oficial diferenca registros_invalidos municipio cargo"
PARTY=Z+" nominais_partidos nominal_oficial diferenca_nominal legenda_partidos legenda_oficial diferenca_legenda registros_invalidos municipio cargo"
ALT=Z+" eleicao_alternativa linhas_alternativa valor_alternativa"
CSV={
"basedosdados/catalogo.csv":"bytes dataset id linhas motivo periodo registros sha256 status tabela",
"basedosdados/diretorio_comparacao.csv":"_merge codigo_ibge_bd codigo_ibge_tse codigo_tse fonte nome sha256 status uf",
"basedosdados/partido_comparacao_ANO.csv":K+" observado referencia diferenca linhas_candidato votos_partido status",
"cobertura.csv":"dataset ano sha origem linhas carregado_em",
"explorer_detail/ANO/UF/diagnostico_apuracao_secao.csv":Z+" secao municipio cargo aptos comparecimento abstencoes brancos nulos_brutos nominais_brutos legenda_bruta nominais_validos legenda_validos nulos nao_instaladas diferenca",
"explorer_detail/ANO/UF/diagnostico_candidatos_zona.csv":CAND,
"explorer_detail/ANO/UF/diagnostico_candidatos_zona_espelho.csv":CAND,
"explorer_detail/ANO/UF/diagnostico_candidatos_zona_chaves_origem.csv":ALT,
"explorer_detail/ANO/UF/diagnostico_partidos_zona.csv":PARTY,
"explorer_detail/ANO/UF/diagnostico_partidos_zona_espelho.csv":PARTY,
"explorer_detail/ANO/UF/diagnostico_partidos_zona_chaves_origem.csv":ALT,
"explorer_detail/ANO/UF/diagnostico_partidos_zona_composicao.csv":Z+" legenda_direta convertidos legenda_total",
"explorer_detail/ANO/UF/diagnostico_votos_secao_brutos.csv":Z+" votos_secao total_oficial diferenca municipio cargo",
"govbr/catalogo_api.csv":"id tema_busca titulo orgao pagina situacao temas_busca",
"govbr/recursos_api.csv":"dataset_id dataset recurso formato url situacao",
"govbr/recursos_quarentena.csv":"dataset_id dataset posicao recurso_id motivo",
"govbr/referencias.csv":"tema titulo orgao ano pagina situacao",
"historico/aquisicao_ANO_ANO.csv":"ano recurso url sha256 bytes arquivos status erro",
"historico/cobertura_tse.csv":"ano resultados eleitorado candidatos prestacao-de-contas status",
"historico/recursos_tse.csv":"ano grupo dataset recurso formato url pagina id_recurso atualizado licenca",
"reconciliation/diagnostico_perfil_ANO.csv":REC,
"reconciliation/ibge_ANO.csv":REC,
"reconciliation/tse_ANO.csv":REC,
"results/quality_ANO.csv":K+" observado referencia diferenca linhas_candidato",
"results/quality_brutos_ANO.csv":K+" observado referencia diferenca",
"results/quality_comparecimento_ANO.csv":K+" aptos comparecimento abstencoes eleitores_secoes_nao_instaladas diferenca",
"results/quality_secoes_nao_instaladas_ANO.csv":K+" aptos comparecimento abstencoes eleitores_secoes_nao_instaladas",
"results/quality_turno_ANO.csv":"ano eleicao turno cargo_id uf chaves_conciliadas chaves_total divergencias_nominais votos_candidato_observados votos_referencia_observados",
"results/quality_uf_ANO.csv":"ano uf chaves_conciliadas chaves_pendentes chaves_total percentual_conciliado sem_votacao_nominal status votos_referencia_sem_distribuicao",
"results/summary.csv":"ano status chaves_total chaves_conciliadas divergencias_nominais divergencias_comparecimento chaves_brutas_total chaves_brutas_iguais chaves_brutas_sem_referencia medida_candidato motivo percentual_conciliado",
"rio/quality.csv":"nivel codigo medida observado referencia status",
"rj_open_data/catalogo.csv":"id titulo orgao pagina temas licenca atualizado",
"rj_open_data/quarentena.csv":"dataset_id recurso_id motivo",
"rj_open_data/recursos.csv":"dataset_id recurso_id recurso formato url situacao",
"rj_open_data/referencias.csv":"fonte tema pagina situacao",
"rj_open_data/validacao_ipp.csv":"nivel codigo ap_atual ra_atual ap_censo2022 ra_censo2022 status",
"sections/quality_ANO.csv":"uf codigo_tse zona observado referencia",
"sections/quality_municipio_ANO.csv":"uf codigo_tse observado referencia",
"tse/qualidade_turnos.csv":"ano eleicao turno uf cargo_id medida chaves iguais divergentes sem_par comparecimento_pendencias percentual status_ano",
"tse/resumo_turnos.csv":"ano turno medida chaves iguais divergentes sem_par comparecimento_pendencias percentual status_ano situacao",
}
# All JSON layouts are explicitly typed. Alternative layouts reflect known status/producer versions.
HIST_OK="ano:i candidaturas_medida_ausente:i cargos_ausentes:l chaves_conciliadas:i chaves_explicadas_secoes_nao_instaladas:i chaves_total:i divergencias_comparecimento:i divergencias_nominais:i fontes:d linhas_apuracao:i linhas_votos:i medidas_obrigatorias_ausentes:i sentinelas:d status:s ufs_ausentes:l ufs_publicadas:l"
TURN="ano:i turno:i status:s chaves:i divergencias_nominais:i divergencias_comparecimento:i medidas_ausentes:i divergencias_cobertura:i ufs:l fontes:d"
JSON={
"basedosdados/partido_manifest_ANO.json":["ano:i fonte:s motivo:s sha256:s status:s","ano:i contagens:d fonte:s linhas:i observacao:s pendencias_originais:i pendencias_por_status:d sentinelas:d sha256:s status:s"],
"context/ibge_manifest.json":["comparacao_pib:l fontes:l observacoes:s status:s"],
"context/isp_manifest.json":["anos:l codigos_fora_do_universo:l fonte:s linhas:i municipios:i observacoes:s sha256:s status:s"],
"explorer_detail/ANO/UF/manifest.json":["ano:i componentes:d fontes:d observacao:s status:s uf:s"],
"govbr/manifest.json":["consultado_em:s consultas:l detalhes_com_erro:i detalhes_consultados:i detalhes_elegiveis:i erros_detalhes:l escopo:s fonte:s quarentena_sha256:s recursos_catalogados:i recursos_quarentena:i recursos_sha256:s registros:i sha256:s status:s"],
"national_detail/ANO/manifest.json":["componentes:d ufs_esperadas:l"],
"national_detail/manifest.json":["anos:d observacao:s recortes_esperados:i recortes_pendentes:i status:s"],
"reconciliation/manifesto_ANO.json":["ano:i linhas_estaduais:i linhas_nacional:i sha_perfil:s status:d","ano:i linhas_estaduais:i linhas_nacional:i sha_perfil:s status:d medida_locais:s sha_locais:s","ano:i linhas_estaduais:i linhas_nacional:i sha_perfil:s status:d status_anterior:d medida_locais:s evidencia_local:s commit_evidencia:s"],
"results/diagnostics/diagnostico_ANO.json":["detalhe_votacao_munzona:d votacao_candidato_munzona:d"],
"results/manifest_ANO.json":[HIST_OK,HIST_OK+" particoes:l status_publicacao:s","ano:i chaves_brutas_iguais:i chaves_brutas_sem_referencia:i chaves_brutas_total:i fontes:d linhas_apuracao:i linhas_votos:i medida_candidato:s motivo:s sentinelas:d status:s"],
"rio/manifest.json":["ano:i divergencias:i fontes:l status:s verificacoes:i"],
"rj_open_data/manifest.json":["componentes:d consultado_em:s status:s"],
"section_audit/ANO/UF/manifest.json":["ano:i chaves_nulos_agregados_historicos:i chaves_nulos_tecnicos_conciliados:i chaves_por_status:d chaves_secao_repetidas:i chaves_secoes_sem_referencia:i divergencias_quantidade_secoes:i fontes:d linhas_apuracao_zona:i linhas_secao_invalidas:i linhas_votacao_secao:i linhas_votacao_zona:i observacao:s pendencias_candidato_zona:i pendencias_nominais_validos_zona:i pendencias_nulos_nao_explicados:i pendencias_nulos_tecnicos_zona:i pendencias_total_votos_zona:i run_id:s secoes_por_turno_eleicao:i status:s uf:s"],
"sections/manifest_ANO.json":["ano:i divergencias_municipio:i divergencias_zona:i fonte:s locais_chaves:i locais_com_aliases:i municipios_verificados:i observacao:s secoes:i sha256:s status:s ufs:i zonas_verificadas:i"],
"tse/apuracao/manifest_ANO.json":["ano:i chaves:i divergencias_internas:i fonte:s linhas:i observacao:s sha256:s status:s turnos:l ufs_ausentes:l"],
"tse/candidaturas/manifest_ANO.json":["ano:i candidaturas:i chaves_conflitantes:i fonte:s linhas_origem:i observacao:s sha256:s status:s ufs_ausentes:l ufs_invalidas:l"],
"tse/catalogo_manifest.json":["observacao:s pacotes:i recursos:i status:s tipos:d turnos_catalogo:d"],
"tse/turnos/ANO/1/manifest.json":[TURN],
"tse/turnos/ANO/2/manifest.json":[TURN,TURN+" particoes:l"],
"zones/manifest_ANO.json":["ano:i chaves_municipio_zona:i divergencias:i divergencias_marginais:i fonte:s municipios:i sha256:s status:s zonas_distintas:i"],
"zones/results_manifest_ANO.json":["ano:i motivo:s status:s","ano:i codigos:l fontes:d motivo:s status:s tabela:s"],
}
TYPES={"i":"int","s":"str","l":"list","d":"dict","b":"bool","f":"float"}
def typed(s):return {k:TYPES[t] for k,t in (x.split(":") for x in s.split())}
def shapes(family):
    if family in CSV:return [{k:"csv_text" for k in CSV[family].split()}]
    if family in JSON:return [typed(s) for s in JSON[family]]
    if family=="maps/manifest.json":return [{"$":"list"}]
    if re.fullmatch(r"maps/(?:[A-Z]{2}_Municipios_ANO|BR_UF_ANO)\.geojson",family) or family in ("rio/ap.geojson","rio/ra.geojson","rio/bairro.geojson"):
        return [{"type":"str","features":"list"}]
    return []
def validate(family,schema,obj=None):
    expected=shapes(family)
    if not expected:return None
    errors=[]
    if schema not in expected:errors.append("LAYOUT_EVIDENCIA_NAO_VERSIONADO")
    if family=="maps/manifest.json" and isinstance(obj,list):
        seen=set()
        for row in obj:
            if not isinstance(row,dict) or {k:type(v).__name__ for k,v in row.items()}!=typed("arquivo:s fonte:s sha256:s geometrias:i ano:i"):
                errors.append("ITEM_MAPA_INVALIDO");break
            if row["arquivo"] in seen or row["geometrias"]<=0 or not re.fullmatch("[a-f0-9]{64}",row["sha256"]):
                errors.append("ITEM_MAPA_INCONSISTENTE");break
            seen.add(row["arquivo"])
    if family=="explorer_detail/ANO/UF/manifest.json" and isinstance(obj,dict):
        comps=obj.get("componentes")
        if not isinstance(comps,dict) or any(not isinstance(v,dict) or not isinstance(v.get("status"),str) for v in comps.values()):
            errors.append("COMPONENTES_INVALIDOS")
        elif obj.get("status")=="OK_COMPONENTES" and (set(comps)!={"apuracao_zona","candidatos_zona","partidos_zona","apuracao_secao","votos_secao_brutos"} or not all(v["status"].startswith("OK") for v in comps.values())):
            errors.append("APROVACAO_INCONSISTENTE")
    return errors
def drift_compatible(family,schemas):
    expected=shapes(family)
    if expected:return all(s in expected for s in schemas)
    if family=="explorer_detail/ANO/UF/apuracao_secao.parquet":
        # Only the optional field may differ; no silent type coercion.
        return all(s.get("nao_instaladas","int64")=="int64" for s in schemas) and len({tuple(sorted((k,v) for k,v in s.items() if k!="nao_instaladas")) for s in schemas})==1
    return len(schemas)<=1

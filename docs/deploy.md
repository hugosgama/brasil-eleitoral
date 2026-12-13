# Deploy e operação

Dashboard: https://brasil-eleitoral.streamlit.app/. Repositório público hugosgama/brasil-eleitoral, branch main, entrada `public_app.py`. Python 3.12 recomendado. A aplicação lê snapshots locais versionados; não exige chave GovBR para navegação. AppTest/CI não substituem inspeção em navegador. Não assumir deploy confirmado só por commit aprovado.

## Execução e pipelines
```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run public_app.py
```

| Workflow | Uso |
|---|---|
| ci.yml | Unidade, AppTest, compileall, seed SQLite/Parquet, dbt |
| national_detail.yml | 25 lotes ano/região; padrão retoma recortes não integralmente aprovados; force=true reprocessa aprovados |
| explorer_detail.yml | Detalhe das cinco eleições de uma UF, padrão RJ |
| section_candidate_audit.yml | Auditoria adicional por seção/candidato; publica manifestos de qualidade |
| results.yml, approved_rounds.yml, restore_municipal.yml | Matriz histórica e partições por ano/turno |
| tse_apuracao.yml, tse_rounds.yml | Apuração direta e qualidade por turno |
| govbr_catalog.yml | Sincronização de metadados; secret DADOS_GOV_BR_TOKEN |
| historical_catalog.yml, historical_archive.yml, tse_catalog.yml, bd_catalog.yml, bd_party_audit.yml | Catálogos, aquisição e triangulação |
| reconcile.yml, zones.yml, sections.yml, zone_results.yml, candidate_registry.yml | Perfil, zonas, seções e candidaturas |
| maps.yml, crosswalk.yml, municipios.yml, rio.yml, context.yml | Dimensões territoriais e contexto |
| integration.yml, refresh.yml | Fluxos locais/pilotos legados |

## Recuperação e verificação

1. Consultar Actions, etapa que falhou e manifesto correspondente. Distinguir erro técnico, indisponibilidade e reprovação de dados.
2. Para detalhe nacional, conferir `public_data/national_detail/cobertura.csv` e manifesto UF/ano; examinar diagnósticos por chave e hash. Corrigir código ou fonte antes de nova execução.
3. Reexecutar o workflow nacional atual na branch main; padrão evita recortes integralmente aprovados. O lote individual pode ser executado localmente com `national_detail_batch.py --ano 2024 --regiao Sudeste --out data/national-work`.
4. Conferir publicação e cobertura após término, sem declarar sucesso pela fila ou execução isolada.
5. No Streamlit Community Cloud, conferir branch e entrada; abrir em janela anônima. Testar RJ 2024, segunda volta quando aplicável, zona e seção, um estado com cobertura parcial, mudança de partido e candidatura, exportação e ausência de dados.
6. Se deploy não atualizar, verificar logs da aplicação e reiniciar pelo console autorizado; não alterar chaves de qualidade para esconder falhas.

## Segurança e capacidade

Secrets apenas no GitHub Actions; não registrar chave em log ou publicar dados pessoais de eleitores. A árvore pública tem cerca de 1,61 GB no snapshot de 13/12/2026. Medir clone, RAM, latência e custo antes de expandir histórico. Partições operam com limite de 90 MiB por arquivo; monitorar limites de repositório e Streamlit, artefatos temporários (7 dias onde configurado), cópias duráveis de Bronze e concorrência de publicação. Armazenamento externo/versionado é recomendação futura, não implementado. Referência: https://docs.streamlit.io/deploy/streamlit-community-cloud.

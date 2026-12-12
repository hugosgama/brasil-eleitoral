# Roadmap e critérios de aceite

- [x] Repositório, fonte seed, pipeline Bronze/Silver/Gold, testes unitários, painel Streamlit.
- [ ] Executar ingestão real TSE 2018–2026 e reconciliar com SIG por escopo. Acrescentar candidaturas, comparecimento, abstenção, votos brancos/nulos e legenda.
- [ ] Validar exportações FGV e BD, criar adaptadores específicos e reconciliar. Acesso BigQuery pode exigir projeto de faturamento.
- [ ] Validar carga IBGE 4714; acrescentar indicadores de renda, raça, idade, escolaridade e correspondência IBGE/TSE.
- [ ] Obter arquivos históricos IPP e coordenadas públicas TSE, validar junção geográfica e publicar indicadores por AP/RA.
- [ ] Dados de segurança: obter séries agregadas e documentação de uso; não publicar microterritórios sensíveis ou cruzamentos individualizados.
- [ ] Executar DuckDB/Parquet/dbt e testes de integração com dados reais; medir volume e custo.
- [ ] Validar CI/CD, persistência dos dados, atualização incremental e alertas.
- [ ] Deploy do dashboard: definir hospedagem e política de acesso antes de publicar. Repositório privado não implica dashboard privado.

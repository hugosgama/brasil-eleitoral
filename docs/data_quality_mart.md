# Data mart de qualidade e saneamento
O modelo adicional não substitui os fatos eleitorais nem certifica resultados. Gera 18 tabelas físicas DuckDB e Parquet, CSV dos agregados Gold. Cada execução usa um diretório novo. Escopo principal: recortes domésticos 2018–2026; dimensões de pleito/cargo e partido são observadas no recorte e não SCD histórico. Não há inferência de vínculo entre pessoas ou de validade individual dos votos. 

| Camada | Tabela | Grão |
|---|---|---|
| Silver | dim_ano | ano |
| Silver | dim_uf | UF |
| Silver | dim_componente | componente |
| Silver | dim_pleito_cargo | ano, UF, eleição, turno, cargo |
| Silver | dim_partido_pleito | ano, UF cadastral, eleição, número do partido |
| Governança | dim_status | status |
| Governança | dim_regra | regra |
| Governança | dim_fonte | URL e hash de origem |
| Governança | ponte_fonte_recorte | ano, UF, recurso, fonte |
| Governança | fato_cobertura | ano, UF, componente (inclui não aplicável) |
| Governança | fato_execucao_regra | ano, UF, regra |
| Governança | fato_ocorrencia | ano, UF, regra, chave original em JSON |
| Governança | fato_diagnostico_origem | arquivo, linha |
| Governança | fato_conciliacao_perfil | fonte, ano, nível, teste |
| Governança | fato_qualidade_historica | ano |
| Gold | agg_qualidade_ano_uf | ano, UF |
| Gold | agg_cobertura_ano | ano, componente |
| Gold | fila_saneamento | ano, UF, regra pendente |

14 regras com evidência explícita. Chaves duplicadas e nulas são preservadas; somas só conciliam medidas comparáveis, nulos nunca viram zero. Exceção documentada: agregados esparsos de candidatos/partidos permitem ausência de registro somente quando o valor oficial correspondente é zero. Regra de categorias brutas por seção é diagnóstico, não certificação jurídica. Para fonte não publicada ou reprovada, registrar SEM_REFERENCIA, não fabricar dados. A fila de saneamento sugere ação e não altera arquivos. Contagens de regras não são contagens de votos. A dimensão de partido registra conflito de sigla como nulo e número de rótulos, não escolhe uma sigla por conveniência.

```sh
python build_quality_mart.py --out data/quality_mart
python build_quality_mart.py --ano 2024 --uf RJ --out data/quality_rj
```

```sql
SELECT * FROM gold.fila_saneamento ORDER BY prioridade,ano,uf;
SELECT * FROM governanca.fato_ocorrencia WHERE uf='RJ' AND status='DIVERGENTE';
SELECT * FROM silver.dim_partido_pleito WHERE rotulos_distintos>1;
SELECT * FROM gold.agg_cobertura_ano ORDER BY ano,componente;
```

Relatórios históricos e perfil são referências completas, não filtrados por --ano; a dimensão de partido não cobre BR/ZZ quando o escopo é doméstico. A ponte de fonte usa hashes declarados pelos manifestos, não recalcula o hash do ZIP. Os arquivos Parquet são portáveis, o DuckDB é local e o workflow guarda os artefatos por 30 dias. Gate de qualidade reprova pendências após exportação. SCD histórica, validação geográfica fina e saneamento com evidência de origem continuam pendentes.

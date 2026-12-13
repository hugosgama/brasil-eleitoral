# Brasil Eleitoral

Observatório público de dados eleitorais e demográficos brasileiros, com aprofundamento no Rio de Janeiro. Código aberto; fontes públicas e rastreabilidade. Sem apuração em tempo real.

**[Acessar dashboard](https://brasil-eleitoral.streamlit.app/)** · [Pipelines](../../actions) · [Issues](../../issues) · [Documentação](docs/)

## Cobertura e estado dos dados

O horizonte de pesquisa é 1889–2026; isso não significa uma série contínua conciliada. A consulta oficial ao TSE catalogou 1.861 recursos e 36 anos com resultados (1933–2026). A aquisição histórica verificou a integridade de 56 ZIPs em 19 anos (1933–1990). O pipeline de votação detalhada contempla 17 eleições regulares, de 1994 a 2026. A conciliação do perfil do eleitorado ainda está limitada aos cinco anos de 2018–2026. Acervos FGV e Base dos Dados são fontes complementares, ainda não integralmente importadas. A lacuna de 1992 no catálogo principal não indica ausência de eleição.

| Componente | Estado verificável |
|---|---|
| Censo 2022 | 5.570 municípios, 27 UFs e Brasil; 5.598 verificações aprovadas |
| Mapas IBGE 2022 | 27 UFs e 5.570 municípios; 28 GeoJSONs |
| Correspondência TSE–IBGE | 5.571 registros; não implica cobertura histórica perfeita |
| Catálogo e aquisição histórica | Publicados; arquivos originais disponíveis na fonte e em artefatos temporários |
| Resultados nominais e apuração | Publicação por ano condicionada a testes de integridade e conciliação |
| Perfil demográfico eleitoral | Publicação condicionada a conciliação territorial |
| FGV, Base dos Dados, IPP, ISP | Integração pendente |

Os relatórios dinâmicos estão em [public_data](public_data/): [catálogo](public_data/historico/cobertura_tse.csv), [aquisição histórica](public_data/historico/aquisicao_1933_1990.csv), [qualidade dos resultados](public_data/results/summary.csv), [reconciliação territorial](public_data/reconciliation_summary.csv). Consulte o manifesto do ano e a existência dos agregados: êxito de um job não garante aprovação integral do dado.

## Interface

A aplicação pública usa `public_app.py`: visão geral, resultados eleitorais, acervo histórico, perfil eleitoral, Censo e territórios, Rio de Janeiro e fontes/qualidade. KPIs, percentuais, mapas, filtros por região/UF/município/cargo/turno/partido/candidato e grafo de vínculos partidários são habilitados conforme os dados publicados. O painel não baixa microdados durante a navegação.

## Execução local

Python 3.12 recomendado.
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run public_app.py
```

Para engenharia de dados local:
```sh
python pipeline.py seed
python pipeline.py censo
python pipeline.py parquet
dbt build --project-dir analytics --profiles-dir analytics
python historical_catalog.py
python historical_archive.py
python reconcile.py --ibge
python reconcile.py --ano 2024
python build_results.py --ano 2024 --out reconciliation_results
python publish_results.py
```
Os downloads podem ser grandes. A aplicação detalhada legada `app.py` usa o snapshot SQLite local; não é a interface pública. Para o ambiente Docker, consulte a configuração antes de montar os dados.

## Arquitetura e documentação

- [Arquitetura e fluxos](docs/arquitetura.md)
- [Dicionário de dados](docs/dicionario.md)
- [Exploração multidimensional, zonas e contexto territorial](docs/granularidade.md)
- [Reconciliação e limites](docs/reconciliacao.md)
- [Acervo histórico e operação](docs/historico.md)
- [Deploy](docs/deploy.md)
- [Backlog](docs/roadmap.md)

Bronze preserva arquivos e hashes; Silver normaliza chaves e medidas sem imputar votos; Gold publica agregados aprovados e relatórios de qualidade. O GitHub armazena código e snapshots leves, não um data lake durável de microdados. Não somar fontes sobrepostas, anos, cargos ou turnos indiscriminadamente. Não inferir preferências individuais a partir de distribuições demográficas.

## Portal Brasileiro de Dados Abertos

A página Fontes e qualidade apresenta referências verificadas em dados.gov.br e o último catálogo recuperado pela API. Execute `python catalog_govbr.py` para sincronizar. Se o portal exigir autenticação, configure `DADOS_GOV_BR_TOKEN` como secret do GitHub Actions; nunca publique o token. A descoberta não implica ingestão dos arquivos. A auditoria seção/zona/candidatura publica manifestos em `public_data/section_audit` mesmo quando os controles de qualidade reprovam os dados.

A especificação OpenAPI de dados.gov.br usa a chave no cabeçalho `chave-api-dados-abertos`, não Bearer. Gere a chave de consumidor em Minha Conta no portal e configure o secret `DADOS_GOV_BR_TOKEN`. O status 401 permanece visível até uma consulta real autorizada. Para eleições históricas, `OK_AGREGADO_HISTORICO` é um controle separado de nulos agregados e não certifica a decomposição técnica. A quantidade de seções principais é diagnóstica, não substitui a verificação de identidade de seção.

## Detalhamento nacional

O workflow `national_detail.yml` processa as cinco eleições de 2018–2026 em lotes por ano e região (133 recortes domésticos aplicáveis, DF municipal excluído). Publica cada UF individualmente, preserva snapshots aprovados e gera agregados compactos por UF. O dashboard só utiliza agregados regionais/domésticos quando todas as UFs aplicáveis do recorte estão presentes. Exterior permanece separado. Os votos brutos de seção são particionados por zona quando excedem o limite de arquivo. Consulte Cobertura e qualidade para acompanhar cada UF/ano/componente. Uma nova execução retoma recortes pendentes; `force` permite reprocessar aprovados.

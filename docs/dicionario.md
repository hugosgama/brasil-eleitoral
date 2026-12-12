# Dicionário e contratos

| Tabela | Grão | Medidas e chaves |
|---|---|---|
| silver_nacional | ano eleitoral | aptos, fonte, SHA |
| silver_perfil | linha original TSE | ano, UF, município TSE, zona, gênero, idade, escolaridade, raça; eleitores; SHA, arquivo, linha |
| silver_votos | linha original nominal | ano, eleição, turno, UF, município TSE, zona, cargo, candidato, partido; votos nominais; linhagem |
| silver_referencia | fonte, ano, território, indicador, referência | valor numérico, SHA |
| ingestao | dataset e ano | SHA, URL, linhas, data UTC |
| gold_nacional | ano | aptos e variação em quatro anos, mesmo tipo |
| gold_perfil | ano, UF, município, combinação demográfica | soma de eleitores |
| gold_votos | ano, eleição, turno, UF, município, cargo, candidato, partido | soma de votos nominais |
| gold_referencia | fonte, ano, território, indicador, referência | valor e unidade do indicador |
| gold_cobertura | dataset e ano | metadados da última ingestão |
| public_data/perfil.csv | ano, UF, dimensão e categoria | contagem marginal; não somar dimensões |
| public_data/populacao.csv | ano, código IBGE, indicador, referência | população residente, pessoas |
| public_data/nacional.csv | ano | eleitorado apto, pessoas |
| public_data/cobertura.csv | dataset, ano | origem, hash, linhas; carga não equivale a validação de todos os indicadores |

Aptos não são comparecimento, votos nominais não são votos válidos totais. Não informado não é zero. Códigos TSE não equivalem a IBGE. Não cruzar características demográficas com preferências individuais; não somar fontes concorrentes. Publicar somente agregados.

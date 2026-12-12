# Dicionário e contratos

| Arquivo ou tabela | Grão / chave | Medidas |
|---|---|---|
| silver_nacional / gold_nacional | ano eleitoral | aptos, fonte; variação em quatro anos do mesmo tipo |
| silver_perfil | registro de origem TSE, ano/UF/município/zona | eleitores; dimensões demográficas; linhagem |
| silver_votos / gold_votos | ano, eleição, turno, UF, município, cargo, candidato, partido (zona na Silver) | votos nominais; linhagem |
| silver_referencia / gold_referencia | fonte, ano, território, indicador | valor e referência |
| ingestao / gold_cobertura | dataset, ano | SHA-256, URL, linhas, data UTC |
| public_data/nacional.csv | ano | eleitorado apto, pessoas; fonte |
| public_data/perfil.csv | ano, UF, dimensão, categoria | eleitores; distribuição marginal |
| public_data/eleitorado_municipal.csv | ano, UF, codigo_tse | município, eleitores |
| public_data/populacao.csv | ano, território IBGE, indicador | população residente |
| public_data/municipios.csv | codigo_ibge | nome, fonte, SHA |
| public_data/crosswalk.csv | UF, codigo_tse | codigo_ibge, fonte e SHA |
| public_data/maps/*.geojson | código IBGE (UF ou município), malha 2022 | geometria simplificada WGS84 |
| public_data/results/votos_uf_ANO.parquet | ano, eleição, turno, cargo, UF, partido, candidato_id | votos nominais válidos |
| public_data/results/votos_ANO_UF.parquet | mesmo grão + codigo_tse e município | votos nominais válidos |
| public_data/results/apuracao_uf_ANO.parquet | ano, eleição, turno, cargo, UF | aptos, comparecimento, abstencoes, brancos, nulos, nominais_validos, legenda_validos |
| public_data/results/apuracao_ANO_UF.parquet | mesmo grão + codigo_tse e município | medidas da apuração |
| public_data/results/quality_ANO.csv | ano, eleição, turno, cargo_id, UF, codigo_tse | observado, referência, diferença; vazio significa ausente |
| public_data/results/quality_uf_ANO.csv | ano, UF | chaves_total, chaves_conciliadas, pendências, percentual |
| public_data/results/manifest_ANO.json | ano | status integral, contagens, cobertura, URLs e hashes |
| public_data/results/summary.csv | ano | resumo de qualidade e percentual de chaves nominais |
| public_data/reconciliation/*.csv | fonte, ano, nível, UF, código, teste | observado, referência, diferença, status |
| public_data/reconciliation_summary.csv | fonte, ano, nível, teste | contagens por status |
| public_data/historico/recursos_tse.csv | ano, grupo, ID de recurso | URL, formato, licença, atualização |
| public_data/historico/cobertura_tse.csv | ano | quantidade de recursos por grupo |
| public_data/historico/aquisicao_1933_1990.csv | ano, recurso, URL | hash, bytes, arquivos, status, erro |

## Medidas
- Comparecimento (%) = comparecimento / aptos × 100; abstenção (%) = abstencoes / aptos × 100.
- Votos válidos = nominais válidos + legenda válida. Votos nominais por partido excluem legenda; não são total partidário oficial.
- Percentual do candidato = votos nominais válidos / total nominal válido (ou todos os válidos, conforme rótulo). Denominador mantém todo o território/cargo/turno selecionado.
- Percentual de conciliação = chaves nominais conciliadas / chaves verificadas. Não é percentual de votos. Outros testes ainda podem impedir aprovação mesmo com 100% nominal.
- A soma entre cargos e turnos duplica eleitores; cargos com mais de um voto por pessoa não equivalem ao comparecimento. Perfil é marginal, não somar dimensões nem inferir voto individual.
- Não informado, ausência, zero e não aplicável são estados distintos. Códigos TSE e IBGE não são intercambiáveis.

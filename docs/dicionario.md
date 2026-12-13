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

## Novos contratos do detalhamento nacional

Chave Z = ano, eleicao, turno, cargo_id, uf, codigo_tse, zona. Chave S = Z + secao. Os arquivos a seguir ficam em `public_data/explorer_detail/ANO/UF/`.

| Arquivo | Grão | Medidas e atributos |
|---|---|---|
| indice_zonas.parquet | ano, eleição, turno, UF, município, zona | índices territoriais, sem medidas |
| indice_secoes.parquet / indice_secoes_apuracao.parquet | ano, eleição, turno, UF, município, zona, seção | índices por fonte |
| apuracao_zona.parquet | Z | aptos, comparecimento, abstencoes, brancos, nulos, nominais_validos, legenda_validos, total, nao_instaladas |
| candidatos_zona.parquet | Z + candidato_id | votos nominais válidos (votos), candidato, partido |
| partidos_zona.parquet | Z + numero_partido (proporcional) | nominais_validos, legenda_validos, partido |
| apuracao_secao.parquet | S | aptos, comparecimento, abstencoes, brancos, nulos_brutos, nominais_brutos, legenda_bruta, nominais_validos, legenda_validos, nulos (quando fornecidos) |
| votos_secao_brutos.parquet ou votos_secao_brutos/zona_N.parquet | S + numero (NR_VOTAVEL) | candidato_id, nome_votavel, partido quando identificado, votos brutos |
| diagnostico_*.csv | chave divergente | observado, referência, diferença e contexto |
| manifest.json | ano/UF | componentes, fontes, hashes, estados |

`public_data/national_detail/ANO/{apuracao,votos,partidos}_uf.parquet`: grão ano/eleição/turno/cargo/UF, acrescido de candidato ou partido conforme medida. O manifesto anual enumera UFs presentes e pendentes por componente. `cobertura.csv` distingue OK, PENDENTE e NAO_APLICAVEL. `manifest.json` consolida recortes.

Seção usa chave composta município/zona/seção, dentro de UF/ano. Número da seção isolado não é identidade nacional. Votável inclui categorias especiais, não apenas candidato. Votos brutos não são votos válidos. `nao_instaladas` representa eleitores de seções não instaladas, não quantidade de seções. Total de votos não equivale sempre a pessoas; não somar cargos ou turnos para estimar eleitorado.

Percentual de cobertura: recortes aprovados / aplicáveis; percentual de controles: componentes aprovados / componentes esperados. Não equivale à porcentagem de votos corretos. Para catálogo governamental, ver [contratos GovBR](govbr.md).

## Mart de validação

Ver [contratos do mart de validação](mart_validacao.md): dimensões por pleito, ponte candidatura/partido, fatos de cobertura, execução, conciliação por seção/zona e integridade cadastral; agregados por município e UF.

## Modelo dimensional de qualidade

Ver [data mart de qualidade e saneamento](data_quality_mart.md) para contratos de 18 tabelas físicas e 14 controles adicionais.

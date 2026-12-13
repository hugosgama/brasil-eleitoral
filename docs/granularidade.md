# Exploração multidimensional

## Contexto compartilhado

As páginas Exploração integrada, Resultados eleitorais, Perfil eleitoral, Censo e territórios e Rio de Janeiro usam o mesmo contexto de seleção: ano eleitoral, turno, região, UF, município, zona e seção. Busca textual sem acentos por nome/UF, município, código IBGE/TSE, número de zona, partido e nome de urna/ID de candidatura. As opções dependem dos filtros anteriores; o ano não é substituído silenciosamente.

- Território: Brasil → região → UF → município; zona é uma dimensão eleitoral que pode cruzar municípios. Identidade mínima: UF e número da zona; fato municipal/zona: ano, UF, código TSE e zona.
- Votação: eleição → turno → cargo → partido → candidato. O denominador de participação mantém território, cargo e turno; filtro de candidato/partido restringe o numerador.
- Perfil: gênero, faixa etária, escolaridade e raça/cor (quando informado), marginais por dimensão. Não somar dimensões nem inferir voto individual.
- Censo: população residente 2022; AP, RA e bairros da capital, com 5 APs, 33 RAs e 165 bairros, 79 verificações aprovadas. As fronteiras são as da publicação IPP do Censo 2022, não de todos os pleitos.
- Contexto socioeconômico: PIB 2022 (SIDRA 5938), alfabetização de pessoas de 15+ (9543), rendimento domiciliar mensal per capita médio/mediano (10295; manifesto OK). Valores oficiais por nível, não média simples de taxas municipais. PIB não equivale a renda.
- Violência: ISP/RJ, base municipal mensal desde 2014, apenas anos completos com cobertura dos municípios e medida válida; contagens registradas, não risco individual. Manifesto ISP OK para 2014–2025. Fonte nacional ainda pendente.
- Zona: 2020 (2.625 zonas, 6.083 chaves município/zona), 2024 (2.619 zonas, 6.085 chaves), zero divergências contra os totais municipais publicados; marginais conferidas. O perfil cadastral por zona é distinto da votação. O detalhe nacional 2018–2026 possui controle independente de apuração, candidato, partido e seção. Em 1994 houve código de zona inválido e o resultado por zona permanece bloqueado.

## Contratos

`public_data/zones/eleitorado_ANO.csv`: ano, UF, código TSE, município, zona, eleitores. `perfil_ANO_UF.csv`: mesmo grão + dimensão/categoria; manifesto de aprovação por ano. `votos_zona_ANO_UF.parquet` e `apuracao_zona_ANO_UF.parquet`: partições de votação/apuração com zona; só ler manifesto OK e ano municipal aprovado.

`public_data/rio/{ap,ra,bairro}.{csv,geojson}`: códigos oficiais IPP e hierarquia administrativa; população e domicílios; `quality.csv` e manifesto. `public_data/context/ibge.csv`: ano, nível SIDRA, código territorial, nome, indicador, valor, unidade, fonte; `isp.csv`: ano, código IBGE, indicador, valor, unidade e fonte. Manifestos por fonte.

## Limites
Zona não é bairro/AP/RA: a correspondência espacial de locais de votação ainda não existe. Sem dados socioeconômicos ou de violência por zona: ocultar o indicador, não repetir os totais municipais. Mapas de zona mostram municípios associados, não polígonos de zona. Não correlacionar raça/gênero/renda/violência com voto individual, não criar perfis de persuasão eleitoral. Não usar limites atuais como reconstrução de limites históricos. Indicadores de fontes diferentes têm datas e universos próprios.

## Filtros globais e consistência

Ano → turno → região → UF → município → zona → seção; eleição → cargo → partido → candidatura. Mudanças superiores invalidam seleções dependentes. Seção é global e usa município/zona/seção no contexto da UF/ano; índice territorial pode estar disponível mesmo sem medida aprovada. Não mostrar dados de zona como seção. Seleção de turno não cria turno artificial para perfil/Censo. O filtro de local pertence ao painel cadastral.

`filter_contract.py`: correspondências TSE–IBGE ambíguas são excluídas; comparação por UF e código; votação e apuração devem ter grão compatível e mesmas chaves; rankings preservam o numerador e o denominador oficial. `election_result_panel.py`: participação e totalização antes dos rankings, legenda por partido separada de nominais, seção com medidas brutas explicitamente rotuladas. `national_coverage.py`: agregados regionais/domésticos somente quando cada componente tem as UFs aplicáveis completas. Apuração pode estar disponível sem ranking de candidato.

A regra antiga de aprovação anual dos arquivos `public_data/zones/results_manifest_*.json` aplica-se ao pipeline legado; o novo detalhe em `public_data/explorer_detail/` usa manifestos independentes por UF/ano/componente. Consultar [dicionário](dicionario.md) e [status](status.md).

# Integração integral do catálogo TSE e separação por turno

Fonte: https://dadosabertos.tse.jus.br/dataset/ e API CKAN oficial.
Em 12/12/2026 foram catalogados 190 conjuntos e 6.115 recursos. O catálogo integral inclui eleições suplementares, boletins, correspondências, logs, candidaturas e contas. A indicação textual de turno (1.990 recursos de primeiro turno e 1.954 de segundo) não substitui o campo NR_TURNO. Os 2.171 recursos restantes exigem inspeção ou não têm turno aplicável. Catalogação não equivale à ingestão.

## Arquivos e fluxos
- `catalog_tse_all.py`: paginação de todos os pacotes, classificação de recursos; publica `public_data/tse/catalogo_integral.csv` e manifesto.
- `audit_rounds.py`: separa relatórios existentes por ano, eleição, turno, UF e cargo, sem misturar votos nominais brutos com válidos. Publica resumo de 34 combinações ano/turno de 1994–2026 e detalhes. Ausência de linha não é zero nem prova de inexistência de segundo turno.
- `build_tse_apuracao.py`: aquisição direta da apuração oficial por município, cargo, eleição e turno (1994–2026). Publica somente partições com validação interna (cobertura estadual e identidade aptos/comparecimento/abstenções/seções não instaladas). Esta validação não implica conciliação nominal por candidato. Sem imputação de votos.
- `build_results.py`: valida NR_TURNO e conserva o turno na chave de conciliação. Publicação de votação por candidato ainda exige aprovação integral e partições presentes.
- Interface: seleção explícita 1º/2º turno compartilhada entre votação, apuração e qualidade. Perfil cadastral e Censo não ganham uma dimensão de turno artificial. Locais e seções de segundo turno não devem exibir registros do primeiro. Cargos e eleições selecionados individualmente; não somar aptos entre cargos/turnos.

## Pendências
Integração detalhada de candidaturas, votação por seção, boletins de urna, eleições suplementares e prestação de contas ainda requer ingestão, contrato de chaves e reconciliação próprios. O catálogo contém os links oficiais. Resultados históricos anteriores a 1994 exigem leiaute específico. Não publicar dados pessoais de eleitores nem inferir voto individual.

Relatórios: [catálogo](../public_data/tse/catalogo_integral.csv), [qualidade por turno](../public_data/tse/resumo_turnos.csv), [detalhe por UF e cargo](../public_data/tse/qualidade_turnos.csv).

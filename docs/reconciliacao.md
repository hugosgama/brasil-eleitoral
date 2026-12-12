# Reconciliação territorial

A população do Censo 2022 é comparada à API SIDRA 4714, variável 93, níveis N6 (município), N3 (UF) e N1 (Brasil). A carga real em 12/12/2026 confirmou 5.570 municípios, 27 UFs e Brasil: 5.598 testes OK. A comparação municipal é reconsulta da mesma fonte; não é uma auditoria censitária independente.

Para cada eleição 2018, 2020, 2022, 2024, 2026:
- preservar as linhas e multiplicidade originais; somar por UF/código TSE, sem deduplicação por conteúdo.
- comparar arquivo nacional e arquivos estaduais quando ambos existirem, incluindo categorias demográficas marginais.
- verificar cobertura e total nacional conforme tipo da eleição; municipal exclui DF e exterior.
- confrontar com o dataset TSE de eleitorado por local de votação, que pode ter diferente data de extração. Diferenças são reportadas, não corrigidas artificialmente.
- não confundir códigos TSE e IBGE.
- a falta de uma segunda versão nacional/estadual é NAO_APLICAVEL; a falta da fonte de locais é SEM_REFERENCIA e impede publicação.
- somente partições que passam todos os testes obrigatórios são versionadas como perfil.csv e eleitorado_municipal.csv.
- relatórios em public_data/reconciliation/ e resumo em public_data/reconciliation_summary.csv, visíveis no painel Fontes e qualidade.
- a reconciliação cobre eleitorado apto e população residente, não resultados, votos, candidatos, abstenção, renda ou outros indicadores ainda não integrados.

Em 2024, a tentativa anterior de eliminar 113.826 registros idênticos diminuiu o total em 132.020 eleitores. O arquivo integral somava 155.912.680. Por isso, a deduplicação não é aplicada ao reconciliador territorial. A igualdade nacional sozinha não valida municípios.

Referências: https://dadosabertos.tse.jus.br/dataset/eleitorado-2024 e https://sidra.ibge.gov.br/tabela/4714.

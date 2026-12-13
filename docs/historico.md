# Acervo histórico eleitoral

Inventário executado em 12/12/2026: 1.861 recursos anuais principais do TSE, 36 anos com resultados, de 1933 a 2026. Os 56 ZIPs de resultados anteriores a 1994 foram baixados e verificados com CRC e SHA-256 (19 anos). Isso demonstra integridade de aquisição, não validade estatística ou reconciliação dos TXT legados.

Anos no catálogo de resultados: 1933, 1934, 1945, 1947, 1950, 1954, 1955, 1958, 1960, 1962, 1965, 1966, 1970, 1974, 1978, 1982, 1986, 1989, 1990, 1994, 1996, 1998, 2000, 2002, 2004, 2006, 2008, 2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024 e 2026.

## Escopo e lacunas
- TSE: catálogo principal de resultados, eleitorado e candidaturas. Inventário de prestação de contas e eleições suplementares requer consultas próprias.
- 1889–1930 e lacunas (como 1992): pesquisa complementar FGV CPDOC e outros acervos; ainda não ingeridos.
- 1933–1990: resultados por UF; leiaute histórico, códigos territoriais e cargos precisam de normalização específica.
- 1994–2026: 17 eleições regulares na matriz de votação. Nem todos os arquivos fornecem votos nominais válidos; não substituir automaticamente por votos nominais brutos.
- Perfil eleitoral: reconciliação implementada para 2018–2026; expansão anterior é pendente.

## Evidência de execução
A carga de 1994 passou nos testes de votação e apuração (28.745 chaves; zero divergências nominais e de comparecimento), e o resumo versionado agora registra OK. Isso não garante ausência de lacunas históricas.
1998: 3.648 divergências nominais; 2000: 766 nominais e 5 de comparecimento. 1996 está DIVERGENTE; 2002–2014 (sete anos pares) estão MEDIDA_NAO_COMPARAVEL por falta de votos nominais válidos. 2022 também está OK no resumo municipal. Não reclassificar votos nem sentinelas sem documentação oficial. Consulte os relatórios versionados para o estado mais recente.

## Fontes e relatórios
- https://dadosabertos.tse.jus.br/group/resultados
- https://cpdoc.fgv.br/banco-de-dados-eleitorais
- https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6
- [Catálogo](../public_data/historico/recursos_tse.csv), [cobertura](../public_data/historico/cobertura_tse.csv), [integridade](../public_data/historico/aquisicao_1933_1990.csv).
- [Matriz de votação histórica](https://github.com/hugosgama/brasil-eleitoral/actions/runs/48992174922).

## Escopo adicional desde 2018

A matriz nacional detalhada por UF/ano, zona e seção é independente da série municipal histórica. No consolidado de 13/12/2026, 119/133 recortes e 643/665 controles aprovados. A aprovação de um componente moderno não corrige retroativamente o resumo histórico. Ver [status](status.md) e [reconciliação](reconciliacao.md).

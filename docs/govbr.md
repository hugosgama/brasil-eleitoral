# Portal Brasileiro de Dados Abertos

Fonte: https://dados.gov.br/home · API: https://dados.gov.br/dados/api/publico/conjuntos-dados · documentação OpenAPI: https://dados.gov.br/v3/api-docs.

## Autenticação e operação

O conector `catalog_govbr.py` envia a chave no cabeçalho `chave-api-dados-abertos`, não Bearer. Secret de Actions: `DADOS_GOV_BR_TOKEN`. Não publicar chave em código, logs, CSV ou Streamlit. Para uso local, definir a variável de ambiente de forma segura e executar `python catalog_govbr.py`. Workflow `govbr_catalog.yml` executa semanalmente, manualmente e em mudanças relevantes; valida hashes, publica snapshot com tentativas de push e sinaliza falhas.

## Contratos

| Arquivo em public_data/govbr | Conteúdo |
|---|---|
| referencias.csv | Referências iniciais verificadas |
| catalogo_api.csv | ID, título, órgão, página, tema(s) e situação |
| recursos_api.csv | dataset_id, título, recurso, formato, URL HTTP(S), situação |
| recursos_quarentena.csv | Dataset, posição/ID de recurso e motivo; sem ativar URL inválida |
| manifest.json | Consultas, paginação, totais, hashes, erros, quarentena |

O conector deduplica por identificador de dataset, consulta detalhes dos conjuntos selecionados por termos eleitorais, valida título e URL dos recursos e preserva os irmãos válidos quando um registro falha. Respostas de origem são registradas com hash em Bronze local. No painel, tema → órgão → dataset → formato → recurso são filtros de metadados, não filtros de votação.

## Última evidência documental

Em 13/12/2026: 695 datasets, 287 detalhes selecionados consultados de 287, zero erros de detalhe, 6.602 recursos catalogados e 10 em quarentena. A paginação dos termos consultados terminou. O status CATALOGO_API_ATUALIZADO se refere à listagem; a qualidade de todos os recursos continua pendente. O gate do workflow mantém a quarentena sinalizada como pendência.

Descobrir uma URL não comprova que o arquivo existe, foi baixado, licenciado, normalizado ou conciliado. Antes de integrar nova medida, validar origem, licença, data, unidade, grão, hash, cobertura e sobreposição com fontes primárias. Consultar [manifesto](../public_data/govbr/manifest.json) e [quarentena](../public_data/govbr/recursos_quarentena.csv).

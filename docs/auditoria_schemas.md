# Auditoria integral de schema e conciliação

Workflow: `.github/workflows/schema_contracts.yml`. A auditoria é independente e não sobrescreve dados aprovados.

## Escopo
- Todos os arquivos em public_data: inventário de campos, tipos Parquet, cabeçalhos CSV, contagens, variações de schema, formato JSON/GeoJSON.
- Contratos explícitos para fatos eleitorais, cadastro de candidatura, perfil e território, com chaves compostas, medidas não negativas, nulos e duplicidade.
- Arquivos sem contrato semântico ficam INVENTARIADO_SEM_CONTRATO, não aprovados. Tipos CSV são texto na origem; conversões são verificações, não mutações.
- Fonte TSE: inventário de cabeçalhos originais de sete famílias nacionais 2018–2026. Não significa ingestão de todos os itens de catálogos TSE/GovBR/BD/RJ. Votação por seção em arquivos estaduais e históricos remotos adicionais requerem auditoria específica.
- Conciliações: perfil vs municípios e total nacional, crosswalk vs IBGE, hierarquia AP/RA/bairro, cadastro vs resumo, votação vs cadastro por ano/eleição/cargo/identificador oficial e escopo territorial; nomes e partidos comparados no mesmo pleito. Divergências não implicam fraude. Não unir candidatos por nome.
- Auditoria de release existente, em job separado: comparação independente dos agregados nacionais e votos nominais/legenda por zona. A cobertura não pode ser inferida de total zero.
- Histórico individual entre eleições e dados demográficos: workflow demographic_registry.yml; aguardar layout oficial e validar pareamento; não usar nome, raça ou gênero como chave.
- GeoJSON: checagem estrutural, não certificação topológica. JSON: inventário, não contrato completo. Códigos geográficos preservados como texto quando necessário.
- Artefatos: inventario.json, variantes_schema.json, conciliacao.json, manifest.json, fontes_ANO.json. Falhas mantêm status pendente; o modo strict reprova a execução se houver pendências.
- Após revisar evidências, corrigir contratos/ingestão por família, rerodar testes e publicar apenas dados conciliados. Nenhuma aprovação integral é reivindicada neste commit.

# Auditoria de raça, gênero e candidaturas (2018–2026)

A auditoria independente é executada em `.github/workflows/demographic_registry.yml`. Seus artefatos são diagnósticos, não substituem snapshots aprovados.

## Eleitorado
- Distinção entre CAMPO_AUSENTE e NÃO INFORMADO; normalização dos marcadores #NE, #NE#, #NULO, #NULO# sem imputação.
- Gênero cadastral e identidade de gênero são dimensões distintas. Raça/cor é autodeclarada.
- TSE iniciou coleta dos novos dados biográficos em 08/11/2022; comparar raça/cor de 2024 em diante. Não substituir por Censo IBGE.
- Soma por dimensão e UF, comparação com total oficial e com categorias do snapshot público. Ausência de snapshot não equivale a zero.
- Diagnóstico de 13/12/2026 no snapshot: 2020 raça #NE = 147.918.483; 2024 raça não informada = 140.038.765 (Brasil), 12.039.902 (RJ). A categoria #NE não deve ser exibida como grupo racial.
- Fonte: https://www.tse.jus.br/comunicacao/noticias/2026/Outubro/eleicoes-2026-em-numeros-158-7-milhoes-de-eleitores-estao-aptos-a-votar

## Candidaturas
- Auditoria das chaves, preenchimento de atributos públicos, conflitos código/descrição, comparação de contagem quando o ZIP tem o mesmo hash da referência.
- Controles não certificam identidade racial/gênero nem substituem decisões da Justiça Eleitoral.
- Não confundir troca de número/sigla, renomeação/incorporação partidária e mudança de filiação. Partido e nome de urna pertencem à candidatura no respectivo pleito.
- Histórico oficial localizado: https://dadosabertos.tse.jus.br/dataset/candidatos-2026/resource/6c3a8826-32da-460f-b306-97474b580efb
- Workflow baixa e inventaria o esquema desse recurso; validação longitudinal ainda depende de inspeção do leia-me e pareamento oficial. Não vincular por nome, CPF mascarado, raça ou gênero. Não publicar identificadores pessoais, nem interpretar alterações de autodeclaração como fraude.
- Pendentes: validar chaves do recurso histórico, conciliar atributos com votação e dados complementares, integrar painel, validar cobertura e reprocessar o snapshot. Artefatos devem ser examinados antes de declarar aprovação.

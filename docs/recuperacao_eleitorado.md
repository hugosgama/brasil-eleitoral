# Recuperação do universo cadastral — 13/12/2026

A conciliação histórica misturava o total do perfil com aptos de eleição federal. A referência correta para eleitorado registrado no local é QT_ELEITOR_SECAO (primeiro turno). Em todos os cinco anos, o diagnóstico previamente publicado de total da seção apresenta igualdade municipal, por UF e nacional. A correção recuperou as seguintes chaves:

| Ano | Chaves municipais (inclui exterior) | Divergências municipais corrigidas | Eleitorado |
|---|---:|---:|---:|
| 2018 | 5.741 | 5.030 | 147.306.275 |
| 2022 | 5.751 | 5.569 | 156.454.011 |
| 2026 | 5.757 | 5.567 | 158.745.463 |
| Total de chaves | 17.249 | 16.166 | não somar pessoas entre anos |

Foram corrigidas 16.252 divergências ao incluir os níveis UF e Brasil; não somar chaves de grãos distintos como pessoas. A validação confirmou igualdade de todas as chaves do controle anterior e do diagnóstico, igualdade observado/referência, origem idêntica, nenhuma chave duplicada, somas município→UF→Brasil e igualdade com o total oficial do seed. Os manifestos retêm status anterior e commit de evidência 1d81f2386972f3af2349d4577a528f5b38a2caf9. Os comparativos antigos permanecem em diagnostico_perfil_vs_aptos_federais. Nenhum valor eleitoral imputado. A tabela eleitorado_municipal.csv passa a 28.386 chaves nos cinco anos, mas não implica publicação das marginais de perfil em todos eles. O reprocessamento de perfil, zona e seção exige download e controle próprios; exterior permanece separado do agregado de votação doméstico. A nova rotina exige total da seção e não utiliza aptos como fallback.
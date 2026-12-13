# Auditoria granular de seções eleitorais

Diagnóstico dos manifestos consultados em 13/12/2026, não aprovação integral.

- Nacional 2018–2026: 132/133 recortes de apuração por seção e 130/133 de votação bruta por seção aprovados pelos controles de origem.
- 2018 PE: Fernando de Noronha, zona 4, eleição 339, cargo 25; apuração informa 1.970 votos e votação por seção não possui referência equivalente.
- 2018 MT: eleição 438, Senado, zona 43; Sorriso diferença -1.287 votos, Nova Ubiratã -844. Investigar fontes e eventuais seções agregadas sem imputar votos.
- 2022 PE: Fernando de Noronha, zona 4, eleição 548, cargo 25; votação por seção informa 2.299 votos sem referência equivalente de apuração por zona.
- 2022 AM: Manaus, zona 68, seção 797, sete chaves de apuração com 81 ou 84 aptos, zero comparecimento e abstenção e medida de não instalação ausente. Verificar leiaute e situação da seção; não assumir abstenção nem zero de não instalados.
- Cadastro de locais: 2020 483.665 seções, 597 divergências por zona (99 RJ); 2024 500.341 seções, 676 divergências por zona (107 RJ). Ambos com igualdade municipal. Demais anos não publicados nesse grão cadastral.
- RJ: auditoria específica 2018, 2020, 2022 divergente; 2024 e 2026 OK_COMPARACOES (não certifica destinação individual nem validade por seção).

Novo workflow section_grain.yml: verifica todas as UFs aplicáveis, seção/turno/cargo, identidade, soma de categorias brutas quando presentes, medidas de apuração agregadas à zona e cadastro local vs perfil. A soma de categorias brutas é um diagnóstico: diferenças podem indicar cobertura ou semântica do leiaute, não necessariamente erro do TSE. Arquivos de diagnóstico em artefatos. Não promove medidas ausentes a zero, não altera snapshots nem corrige divergências sem evidência. Seções agregadas e não instaladas exigem referência explícita. O modo strict reprova pendências.
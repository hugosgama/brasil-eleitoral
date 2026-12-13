# Roadmap e critérios de aceite

Aprovação é evidência verificável, não mera existência de código. Estado quantitativo em [status.md](status.md).

## P0 — Integridade eleitoral e disponibilização
- [x] Processar 133 recortes domésticos de 2018–2026; excluir DF municipal como não aplicável.
- [x] Apuração por zona aprovada em 133/133 no consolidado inicial.
- [x] Implementar publicação independente por UF/componente e conservação no particionamento.
- [x] Corrigir caminho de exportação DuckDB de SP 2022 e adicionar testes de regressão; CI aprovado.
- [x] Confirmar reprocessamento real de SP 2022.
- [ ] Investigar os 13 recortes restantes por chave, fonte, versão e classificação jurídica.
- [ ] Obter 665/665 controles aprovados e 133/133 recortes OK_COMPONENTES, sem divergências inexplicadas; manter estados não comparáveis explícitos.
- [ ] Conferir agregados domésticos/regionais e somas por turno/cargo com cobertura integral; tratar exterior separadamente.
- [ ] Validar identidade e cobertura cadastral de seções, partido/candidatura e destinação dos votos quando a fonte oferecer referência comparável.

## P1 — Dados complementares e histórico
- [x] Catálogo integral TSE, catálogo GovBR autenticado e detalhamento dos 287 conjuntos selecionados.
- [ ] Investigar 10 recursos GovBR em quarentena; validar URLs/conteúdo, licenças, contratos e ingestão seletiva sem duplicar TSE/IBGE.
- [x] Corrigir universo de perfil versus locais e recuperar totais municipais de 2018/2022/2026 por evidência QT_ELEITOR_SECAO.
- [ ] Reprocessar marginais e cadastro por zona/seção em todos os anos, sem imputação, e verificar diferenças por zona.
- [ ] Reconciliar matriz municipal histórica; sete anos com medidas brutas não comparáveis exigem documentação e referência própria, nunca imputação.
- [ ] Interpretar formatos 1933–1990, pesquisar lacunas via FGV e validar BD/BigQuery quando autorizado.
- [x] Censo 2022, limites AP/RA/bairro da capital e contexto agregado IBGE/ISP publicados com controles próprios.
- [ ] Validar pontes temporais TSE–IBGE e espacial de locais para AP/RA/bairro; ampliar demografia e socioeconomia com universo/ano definidos.
- [ ] Segurança agregada nacional e pesquisa territorial Geni/UFF conforme licença e metodologia, sem inferência individual.

## P1 — Aplicação e operação
- [x] Filtros de ano/turno/região/UF/município/zona/seção/eleição/cargo/partido/candidato e testes automatizados.
- [ ] Teste em navegador público, mobile, exportações, recortes sem dados, mudanças de turno e denominadores.
- [ ] Benchmark de memória, latência, clone e concorrência; definir armazenamento versionado de snapshots e backup durável.
- [ ] Auditoria de dependências, permissões, secrets, recuperação e alertas; não divulgar credenciais.
- [ ] Confirmar atualização do Streamlit em cada release relevante.

## P2 — Governança
- [ ] Definir periodicidade, responsáveis, política de retenção, versionamento de fontes e evidências de aceite.
- [ ] Documentar limitações e exceções oficiais; atualizar manifestos e este status quando um recorte mudar.
- [ ] Separar 100% de cobertura aplicável, 100% de execução, 100% de controles comparáveis e conclusão de todo o projeto. Nenhuma delas é automaticamente equivalente às outras.

## Execução adicional de 13/12/2026
- [x] Confirmar manifesto SP 2022: 19.974.281 registros de seção, OK_COMPONENTES.
- [x] Implementar testes de representações alternativas TSE sem duplicação.
- [x] Implementar auditoria independente de agregados, navegador e dependências; confirmar resultados dos jobs antes de marcar os critérios completos.
- [x] Implementar inventário de leiautes históricos e auditoria espacial de locais públicos RJ.
- [x] Incorporar referências estaduais CEPERJ/ISP e conector CKAN RJ, comparação de códigos/hierarquia IPP atual x Censo 2022 e painel de qualidade.
- [ ] Confirmar resultados das novas execuções, resolver diferenças identificadas e validar conteúdo dos recursos estaduais selecionados.

## Mart de validação e arquitetura
- [x] Implementar dimensões por pleito, ponte candidatura/partido, fatos de controle e agregados de qualidade.
- [ ] Confirmar execução em todos os anos, validar artefatos e corrigir divergências observadas.
- [ ] Integrar resultados aprovados aos painéis de qualidade e ampliar controles de perfil, locais e histórico.

## Prioridade imediata: Data Quality
- [x] Materializar 18 tabelas de qualidade (artefato 49084332316).
- [x] Desbloquear imports de auditoria sem Streamlit.
- [x] Corrigir teste duplicado e leitura de manifesto de mapas; CI aprovada (100 testes, 49085510126).
- [x] Confirmar materialização das 37 views (49085510101).
- [ ] Analisar 63 regras divergentes e 138 sem referência (201 pendências do mart de qualidade); resolver ou documentar evidência de não comparabilidade.
- [ ] Diagnosticar erros técnicos do mart de validação e confirmar nova execução dos cinco anos.
- [ ] Validar contratos, deriva de schemas e integridade referencial; persistir histórico por execução.
- [ ] Publicar no dashboard apenas agregados de qualidade com evidência e cobertura explícita.
- [ ] Implantar armazenamento durável, orquestração incremental e dimensões históricas com identidade comprovada.

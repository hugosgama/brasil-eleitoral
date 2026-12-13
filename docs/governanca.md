# Governança, atualização e critérios de release

Política técnica proposta para o repositório; o mantenedor deve confirmar responsáveis nominais e armazenamento contratado. Nenhuma credencial ou orçamento adicional foi provisionado.

| Área | Cadência operacional | Evidência |
|---|---|---|
| Integridade eleitoral | A cada alteração de fonte, correção e execução nacional | Manifestos UF/ano, diagnóstico por chave, SHA-256 de entrada |
| Catálogo GovBR | Semanal e manual | Manifesto, recursos, quarentena |
| Release / navegador / dependências | Semanal, manual e mudanças no auditor | Workflow release_audit.yml, artefatos por execução |
| Histórico / contexto / perfil | Após atualização oficial, com ano e escopo explícitos | Manifesto, contrato e comparação |
| Roadmap | Após novo consolidado ou aprovação comprovada | status.md, issue/commit e relatório |

Responsabilidade funcional: mantenedor do repositório aprova publicação; pipeline executa e registra; revisor de dados verifica exceções; responsável de infraestrutura verifica deploy e capacidade. Não pressupõe que essas funções já tenham pessoas designadas.

## Retenção e versionamento
Código e snapshots públicos versionados por commit. Hash de fonte e data de consulta obrigatórios onde disponíveis. Artefatos de detalhe têm retenção de 7 dias; auditoria de release tem 30 dias. Não são backup. Recomendação: armazenamento de objetos versionado com política de retenção e cópia independente; decidir provedor, autorização e custo antes de provisionar. Não armazenar token nem microdados pessoais no Git. A seleção do provedor e a restauração real continuam pendentes.

## Aceite
Separar execução (recortes processados), cobertura (recortes aplicáveis), controles comparáveis (componentes com aprovação), qualidade da aplicação (CI/navegador), e conclusão integral das fontes. A auditoria independente compara as somas por chave entre partições estaduais e agregados publicados; não altera fontes. Um resultado parcial não recebe selo integral. O teste de navegador registra desktop e mobile, screenshots e tempo, mas não substitui testes completos de acessibilidade, exportação, concorrência e todos os filtros. Pip-audit identifica vulnerabilidades conhecidas; não é auditoria de permissões e segredos.

## Incidentes
Registrar execução/commit, escopo, impacto, fonte, causa demonstrada, correção, teste e resultado. Preservar o último snapshot integralmente aprovado. Não remediar divergência com imputação. Se falha de origem persistir, manter pendência e acionar canal oficial. Consulte [roadmap](roadmap.md) e [deploy](deploy.md).

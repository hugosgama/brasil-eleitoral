# Deploy público gratuito

Acesse https://share.streamlit.io/ com GitHub e conceda acesso somente ao repositório hugosgama/brasil-eleitoral. Escolha main e public_app.py; nas opções avançadas, Python 3.12. Em Share > configuração de privacidade, escolha acesso público. Confirme a URL real em janela anônima. O app inicia com a série nacional versionada, sem ZIPs nem segredos. Agregados adicionais são versionados em public_data após validação. app.py permanece para análise local detalhada.

integration.yml executa o piloto TSE 2024 e IBGE 2022 mensalmente, com publicação apenas após validação de cobertura. refresh.yml permite outras cargas manualmente. Limites de minutos, tamanho dos artefatos e RAM da hospedagem gratuita devem ser acompanhados. Bronze/Silver integrais permanecem no disco local e exigem backup externo; Git não é data lake de microdados.

Referências: https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account e https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app.

# Deploy público gratuito

Dashboard informado como publicado em https://brasil-eleitoral.streamlit.app/. Repositório público: hugosgama/brasil-eleitoral, branch main, entrada public_app.py. Python 3.12 recomendado; sem segredos para leitura dos snapshots públicos. Atualizações do GitHub são normalmente refletidas no Streamlit Community Cloud; verificar o deploy e a navegação na instância pública em janela anônima. Testes AppTest não substituem essa verificação.

## Operação
- CI: testes unitários, AppTest, SQLite, Parquet e dbt.
- historical_catalog.yml: catálogo oficial dos anos; historical_archive.yml: aquisição Bronze histórica.
- reconcile.yml: perfil e Censo; execução mensal e manual.
- results.yml: votação e apuração; workflow manual permite todos os 17 anos ou um ano específico.
- maps.yml, crosswalk.yml, municipios.yml: dados cartográficos e dimensões.
- integration.yml e refresh.yml: pilotos e cargas locais/manuais legados.

A interface usa somente snapshots e relatórios versionados em public_data. Verifique Actions para cada execução e manifestos publicados, incluindo falhas. Não guardar credenciais nem microdados pessoais no Git. Limites de RAM, armazenamento, tamanho de arquivo GitHub e tempo de Actions/Streamlit precisam ser monitorados. Artefatos temporários não são backup durável. Para executar localmente: pip install -r requirements.txt e streamlit run public_app.py.

Referências: https://docs.streamlit.io/deploy/streamlit-community-cloud

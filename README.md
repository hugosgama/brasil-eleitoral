# Brasil Eleitoral

Observatório público de dados eleitorais, com foco nacional e aprofundamento no Rio de Janeiro. Repositório privado durante desenvolvimento.

## Execução
Python 3.11 ou 3.12. No VS Code:
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python pipeline.py seed
python -m unittest discover -s tests -v
streamlit run app.py
```

Para baixar dados oficiais (comece por 2024):
```sh
python pipeline.py download --anos 2024 --datasets perfil votos
python pipeline.py download --anos 2018 2020 2022 2024 2026 --datasets perfil votos
python pipeline.py censo
python pipeline.py gold
python pipeline.py parquet
dbt build --project-dir analytics --profiles-dir analytics
```
Para executar com Docker: docker compose up --build. A base local persiste em data/.

## Medalhão
Bronze: arquivo original imutável, SHA-256, URL e data UTC. Silver: SQLite transacional, tipos e chaves, partição por fonte/ano, rejeição de duplicatas e valores inválidos. Gold: snapshot independente com agregações SQL, reconciliação e cobertura; exportação DuckDB/Parquet e modelos dbt opcionais. O painel lê apenas Gold. Cada atualização de uma partição deve conter toda a cobertura pretendida; uma carga parcial substitui aquela partição. Não somar fontes sobrepostas.

## Status
O seed contém cinco totais nacionais do TSE (2018–2026). O download dos microdados, Censo, exportação e mapas requerem execução e validação externa. FGV e Base dos Dados: adaptador CSV de referência e consulta BigQuery documentados; não há registros reais dessas fontes no seed. Não há deploy público, credenciais de nuvem nem mapa de facções carregado. Ver docs/roadmap.md e docs/fontes.md.

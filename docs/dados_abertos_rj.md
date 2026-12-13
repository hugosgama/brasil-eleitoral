# Dados Abertos RJ e validação territorial

Portal estadual: https://dadosabertos.rj.gov.br/ — CKAN público. O conector build_rj_open_data.py pesquisa metadados por temas e consulta explicitamente Perfil Municipal CEPERJ e Divisão Territorial ISP. Registra IDs, órgãos, licenças informadas, recursos, URLs e hashes das respostas; não afirma download dos recursos. Referências verificadas:

- [Perfil Municipal CEPERJ](https://www.dadosabertos.rj.gov.br/dataset/https-www-rj-gov-br-ceperj-perfilmunicipal)
- [Divisão territorial ISP (RISP/AISP/CISP)](https://www.dadosabertos.rj.gov.br/pt_BR/dataset/isp-divisao-territorial)
- [Cartografia municipal IPP](https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Cartografia/Limites_administrativos/MapServer), camadas 1 (AP), 3 (RA), 4 (bairro).

O catálogo estadual não substitui os limites administrativos municipais. O segundo componente compara códigos oficiais e hierarquia da cartografia IPP atual com os snapshots do Censo 2022. Diferenças são diagnósticos de versão, não correções automáticas; não substitui polígonos nem soma populações de anos distintos. O campo cod_rp é consultado, mas RP não equivale a RA. AISP/CISP/RISP não equivalem a AP/RA/RP.

Arquivos: public_data/rj_open_data/{catalogo,recursos,quarentena,validacao_ipp}.csv e manifest.json. Execução semanal/manual via rj_open_data.yml. O painel Fontes e qualidade exibe referências, status e relatórios; um resultado catalogado não é ingestão de conteúdo. A ponte geográfica de locais de votação (audit_rio_locations.py) é independente, exige coordenadas oficiais, identidade de seção/local e correspondência espacial inequívoca. Não atribuir residência de eleitor ao bairro do local de votação.

A validação do portal/API e o cruzamento real de códigos estão sujeitos ao resultado da primeira execução; a pesquisa pública confirmou as páginas de referência e os campos do serviço municipal.

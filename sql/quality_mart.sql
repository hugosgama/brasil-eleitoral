CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS governanca;
CREATE TABLE silver.dim_ano(ano INTEGER PRIMARY KEY,tipo VARCHAR NOT NULL);
CREATE TABLE silver.dim_uf(uf VARCHAR PRIMARY KEY,regiao VARCHAR NOT NULL);
CREATE TABLE silver.dim_componente(componente VARCHAR PRIMARY KEY,grao VARCHAR NOT NULL);
CREATE TABLE silver.dim_pleito_cargo(ano INTEGER,uf VARCHAR,eleicao BIGINT,turno INTEGER,cargo_id INTEGER,cargo VARCHAR,rotulos_distintos BIGINT,
 PRIMARY KEY(ano,uf,eleicao,turno,cargo_id));
CREATE TABLE silver.dim_partido_pleito(ano INTEGER,uf VARCHAR,eleicao BIGINT,numero_partido VARCHAR,sigla VARCHAR,rotulos_distintos BIGINT,candidaturas BIGINT,
 PRIMARY KEY(ano,uf,eleicao,numero_partido));
CREATE TABLE governanca.dim_status(status VARCHAR PRIMARY KEY,significado VARCHAR NOT NULL);
CREATE TABLE governanca.dim_regra(regra VARCHAR PRIMARY KEY,componente VARCHAR,grao VARCHAR,medida VARCHAR,prioridade VARCHAR,descricao VARCHAR);
CREATE TABLE governanca.dim_fonte(fonte_id VARCHAR PRIMARY KEY,url VARCHAR,sha256 VARCHAR);
CREATE TABLE governanca.ponte_fonte_recorte(ano INTEGER,uf VARCHAR,recurso VARCHAR,fonte_id VARCHAR,PRIMARY KEY(ano,uf,recurso,fonte_id));
CREATE TABLE governanca.fato_cobertura(ano INTEGER,uf VARCHAR,componente VARCHAR,aplicavel BOOLEAN,status_origem VARCHAR,arquivos INTEGER,manifesto VARCHAR,
 PRIMARY KEY(ano,uf,componente));
CREATE TABLE governanca.fato_execucao_regra(ano INTEGER,uf VARCHAR,regra VARCHAR,status VARCHAR,verificadas BIGINT,aprovadas BIGINT,divergentes BIGINT,ausentes BIGINT,motivo VARCHAR,PRIMARY KEY(ano,uf,regra));
CREATE TABLE governanca.fato_ocorrencia(ano INTEGER,uf VARCHAR,regra VARCHAR,chave_json VARCHAR,status VARCHAR,observado HUGEINT,referencia HUGEINT,diferenca HUGEINT,
 evidencia VARCHAR);
CREATE TABLE governanca.fato_diagnostico_origem(arquivo VARCHAR,linha BIGINT,ano INTEGER,uf VARCHAR,registro_json VARCHAR,PRIMARY KEY(arquivo,linha));
CREATE TABLE governanca.fato_conciliacao_perfil(fonte VARCHAR,ano INTEGER,nivel VARCHAR,teste VARCHAR,ok BIGINT,divergente BIGINT,ausente BIGINT,sem_referencia BIGINT,nao_aplicavel BIGINT,status VARCHAR);
CREATE TABLE governanca.fato_qualidade_historica(ano INTEGER,status VARCHAR,chaves_total BIGINT,chaves_conciliadas BIGINT,divergencias_nominais BIGINT,divergencias_comparecimento BIGINT,chaves_brutas_total BIGINT,chaves_brutas_iguais BIGINT,chaves_brutas_sem_referencia BIGINT,medida_candidato VARCHAR,motivo VARCHAR);

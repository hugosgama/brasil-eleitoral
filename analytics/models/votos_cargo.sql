select ano, eleicao, turno, uf, cargo, candidato_id, sum(votos) as votos_nominais
from read_parquet('data/gold/gold_votos.parquet')
group by ano, eleicao, turno, uf, cargo, candidato_id

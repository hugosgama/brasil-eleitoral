select ano, uf, sum(eleitores) as eleitores
from read_parquet('data/gold/gold_perfil.parquet')
group by ano, uf

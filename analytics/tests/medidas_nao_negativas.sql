select * from {{ ref('eleitorado_uf') }} where eleitores < 0

"""Sparse raw voting: absence of a row is explainable only by explicit zero evidence.
No synthetic vote rows or identity assertion; original null observation remains null.
"""
def explain_zero_sections(query,section_relation,keys,missing_status):
    k=",".join(keys)
    # A valid explanation requires a single official section row and every raw category
    # and attendance explicitly zero. Nulls, positives and duplicate reference rows fail.
    measures=("comparecimento","brancos","nulos_brutos","nominais_brutos","legenda_bruta")
    predicate=" AND ".join(f"MIN({m})=0 AND COUNT({m})=1" for m in measures)
    match=" AND ".join(f"q.{x}=z.{x}" for x in keys)
    return f"""WITH zero_sec AS (SELECT {k},1 zero_evidence FROM {section_relation}
        GROUP BY {k} HAVING COUNT(*)=1 AND {predicate})
        SELECT q.* REPLACE(CASE WHEN q.status='{missing_status}' AND z.zero_evidence=1
        THEN 'SEM_VOTOS_DECLARADOS' ELSE q.status END AS status)
        FROM ({query}) q LEFT JOIN zero_sec z ON {match}"""

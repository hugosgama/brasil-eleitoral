"""Documented party name equivalence, restricted to the 2018 candidacy.
Only same-organization name/sigla changes, never mergers, incorporation or number reuse.
Both observed labels are preserved; registry number is checked.
"""
ALIASES={
 10:("PRB","REPUBLICANOS"),
 15:("PMDB","MDB"),
 19:("PTN","PODE"),
 22:("PR","PL"),
 23:("PPS","CIDADANIA"),
 27:("PSDC","DC"),
 51:("PEN","PATRI","PATRIOTA"),
 70:("PT DO B","PTDOB","AVANTE"),
 77:("SD","SOLIDARIEDADE"),
 36:("PTC","AGIR"),
 33:("PMN","MOBILIZA"),
 35:("PMB","DEMOCRATA"),
}
SOURCE="https://www.tre-rj.jus.br/partidos/partidos-politicos/partidos-politicos"
def literal(v):return "'"+v.replace("'","''")+"'"
def equivalent_sql(year,left,right,number):
    a=f"UPPER(TRIM({left}))";b=f"UPPER(TRIM({right}))"
    pairs=[]
    for n,labels in ALIASES.items():
        values="("+",".join(literal(x) for x in labels)+")"
        pairs.append(f"(TRY_CAST({number} AS INTEGER)={n} AND {a} IN {values} AND {b} IN {values})")
    return f"(TRY_CAST({year} AS INTEGER)=2018 AND ("+" OR ".join(pairs)+"))"

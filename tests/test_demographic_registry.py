from audit_demographic_registry import category, PROFILE, FIELDS

def test_missing_field_is_not_nonresponse():
    assert category(None) == "CAMPO_AUSENTE"
    for raw in ("#NE", "#NE#", "#NULO#", "", "-1", "-3", "NÃO INFORMADO"):
        assert category(raw) == "NÃO INFORMADO"

def test_preserves_declarations():
    for raw in ("PRETA", "PARDA", "BRANCA", "INDÍGENA", "AMARELA", "FEMININO", "MASCULINO"):
        assert category(raw) == raw

def test_distinct_dimensions_and_no_private_identifiers():
    assert PROFILE["genero"] != PROFILE["identidade_genero"]
    assert FIELDS["nome_urna"] != FIELDS["nome_registro"]
    assert not any("CPF" in v or "TITULO_ELEITORAL" in v for v in FIELDS.values())

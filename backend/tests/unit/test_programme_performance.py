from app.modules.programme_performance import _matches_programme, _programme_name


def test_programme_identity_uses_available_source_names_without_inventing_records():
    assert _matches_programme("Programme 1 - Administration", 1)
    assert _matches_programme("Programme 2: Research and Skills Planning", 2)
    assert _matches_programme("Programme 3 - Occupationally Directed Programmes", 3)
    assert _matches_programme("Programme 4: ETQA", 4)
    assert not _matches_programme("Programme 4: Administration", 4)
    assert _programme_name(3) == "Occupationally Directed Programmes"

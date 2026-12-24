import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils.archivio import sincronizza

TESTA = "url,hash_contenuto,data_scraping,titolo\n"
NOME = "x_sample.csv"


@pytest.fixture
def cartelle(tmp_path):
    raw, arch = tmp_path / "raw", tmp_path / "arch"
    raw.mkdir()
    arch.mkdir()
    return raw, arch


def test_unione_conserva_archivio_e_versioni(cartelle):
    raw, arch = cartelle
    (arch / NOME).write_text(TESTA + "u1,h1,giorno1,007\n", encoding="utf-8")
    # u1/h1 già noto; u1/h2 = testo aggiornato; u2/h1 = stesso testo, altro atto
    (raw / NOME).write_text(TESTA + "u1,h1,giorno2,007\nu1,h2,giorno2,b\nu2,h1,giorno2,NA\n", encoding="utf-8")
    assert sincronizza(raw, arch) == {NOME: (3, 2)}
    atteso = TESTA + "u1,h1,giorno1,007\nu1,h2,giorno2,b\nu2,h1,giorno2,NA\n"
    assert (arch / NOME).read_text(encoding="utf-8") == atteso
    assert (raw / NOME).read_text(encoding="utf-8") == atteso
    assert sincronizza(raw, arch) == {NOME: (3, 0)}


def test_file_presente_da_un_solo_lato(cartelle):
    raw, arch = cartelle
    (arch / "a_sample.csv").write_text(TESTA + "u1,h1,g,t\n", encoding="utf-8")
    (raw / "b_sample.csv").write_text(TESTA + "u2,h2,g,t\n", encoding="utf-8")
    assert sincronizza(raw, arch) == {"a_sample.csv": (1, 0), "b_sample.csv": (1, 1)}
    assert (raw / "a_sample.csv").exists() and (arch / "b_sample.csv").exists()


def test_csv_non_valido_non_scrive_nulla(cartelle):
    raw, arch = cartelle
    (raw / "a_sample.csv").write_text(TESTA + "u1,h1,g,t\n", encoding="utf-8")
    (raw / "z_sample.csv").write_text("altro\n1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        sincronizza(raw, arch)
    assert not list(arch.iterdir())

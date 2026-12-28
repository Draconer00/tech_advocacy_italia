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


def test_testi_tradotti_contano_per_url(cartelle):
    raw, arch = cartelle
    testa = "url,hash_contenuto,titolo,titolo_originale\n"
    (arch / NOME).write_text(testa + "u1,h1,Ciao,Salut\nu2,h2,Salut,Salut\n", encoding="utf-8")
    (raw / NOME).write_text(
        testa
        + "u1,h3,Salve,Salut\n"  # altra traduzione: doppione
        + "u1,h4,Salut,Salut\n"  # traduzione fallita, ma quella buona c'è già: doppione
        + "u2,h5,Ciao,Salut\n"  # prima traduzione riuscita: entra
        + "u2,h6,Salve,Salut\n"  # seconda traduzione: doppione
        + "u3,h7,Salut,Salut\n"  # indirizzo nuovo: entra
        + ",h8,Ciao,Salut\n,h9,Salve,Salut\n",  # senza url si confronta il testo
        encoding="utf-8",
    )
    assert sincronizza(raw, arch) == {NOME: (6, 4)}
    righe = (arch / NOME).read_text(encoding="utf-8").splitlines()[3:]
    assert [r.split(",")[1] for r in righe] == ["h5", "h7", "h8", "h9"]

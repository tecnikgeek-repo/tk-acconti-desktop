"""Pezzi comuni alle prove di tk-acconti per computer (senza rete, senza finestre)."""
import os
import sys
import tempfile
import traceback

os.environ.setdefault("TKACCONTI_LINGUA", "it")  # i risultati attesi sono in italiano
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tkacconti.archivio import Archivio, apri_database  # noqa: E402

CARTELLA = tempfile.mkdtemp(prefix="tkacconti-prove-")
CAMPIONI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campioni")
FATTI, ERRORI = [], []
_n = [0]


def uguale(a, b, cosa=""):
    if a != b:
        raise AssertionError(f"{cosa}: atteso {b!r}, trovato {a!r}")


def vicino(a, b, cosa=""):
    if abs(a - b) > 0.001:
        raise AssertionError(f"{cosa}: atteso {b!r}, trovato {a!r}")


def prova(f):
    try:
        f()
        FATTI.append(f.__name__)
        print(f"OK   {f.__name__}")
    except Exception:  # noqa: BLE001
        ERRORI.append(f.__name__)
        print(f"ERRORE {f.__name__}\n{traceback.format_exc()}")
    return f


def nuovo():
    """Un dispositivo = un database tutto suo."""
    _n[0] += 1
    a = Archivio(apri_database(os.path.join(CARTELLA, f"db{_n[0]}.db")))
    a.ricarica()
    return a


def esempio():
    """Lo stesso documento di test/dati_test.dart dell'app."""
    return {
        "clienti": [{
            "id": "c1c1c1c1c1c1c1c1", "nome": "Mario Rossi", "nomeWA": "Mario", "telefono": "333 1234567", "email": "",
            "note": "", "daSaldare": False, "updatedAt": 1000,
            "siti": [{
                "id": "s1s1s1s1s1s1s1s1", "nome": "Sito vetrina", "url": "rossi.it", "totale": 1500,
                "dataInizio": "2026-01-10", "dataFine": "", "note": "", "segnalatoreId": "g1g1g1g1g1g1g1g1",
                "provvigione": 150, "provvigionePagata": False, "lavoroFinito": False, "provvigionePagataIl": "",
                "updatedAt": 1000,
                "acconti": [
                    {"id": "a1a1a1a1a1a1a1a1", "importo": 500, "data": "2026-01-10", "note": "anticipo", "updatedAt": 1000},
                    {"id": "a2a2a2a2a2a2a2a2", "importo": 1000.5, "data": "2026-02-01", "note": "", "updatedAt": 1000},
                ],
            }],
        }],
        "segnalatori": [{"id": "g1g1g1g1g1g1g1g1", "nome": "Luca Bianchi", "telefono": "3471112222", "note": "",
                         "updatedAt": 1000}],
        "eliminati": [],
    }


def fine():
    import shutil
    shutil.rmtree(CARTELLA, ignore_errors=True)
    print(f"\n{len(FATTI)} prove riuscite, {len(ERRORI)} fallite")
    sys.exit(1 if ERRORI else 0)

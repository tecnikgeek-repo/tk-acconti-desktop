"""Importi, date e messaggi in chat in ogni lingua: la valuta resta l'euro, quello che si scrive nei campi si rilegge
uguale e nei messaggi non restano segnaposto. Ogni lingua gira in un processo suo (si fissa all'avvio)."""
import os
import subprocess
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) > 1:
    sys.path.insert(0, os.path.dirname(QUI))
    from datetime import datetime
    from tkacconti import whatsapp
    from tkacconti.formati import data_breve, data_ora, euro, leggi_importo, per_campo
    from tkacconti.lingua import LINGUA
    from tkacconti.modelli import DA_MATURARE, LAVORO_FINITO, PAGATA
    ms = int(datetime(2026, 5, 5, 9, 7).timestamp() * 1000)
    assert LINGUA == sys.argv[1]
    for v in (0.5, 5, 150, 1234.5, 44750, 1234567.89):
        assert "€" in euro(v), euro(v)
        assert abs(leggi_importo(per_campo(v)) - v) < .001, (per_campo(v), leggi_importo(per_campo(v)))
        assert abs(leggi_importo(euro(v).replace("€", "").strip()) - v) < .001, (euro(v), v)
    print(LINGUA, "|", euro(1234567.89), "|", euro(1500), "|", data_breve(ms), "|", data_ora(ms))
    import re
    for stato in (DA_MATURARE, LAVORO_FINITO, PAGATA):
        for provv in (0, 150.5):
            for cliente in ("Anna", ""):
                for _ in range(15):
                    m = whatsapp.messaggio_segnalatore(stato, "Luca", "Logo", cliente, provv)
                    assert "Luca" in m and "*Logo*" in m and not re.search(r"\{\d", m), m
    print(whatsapp.messaggio_segnalatore(LAVORO_FINITO, "Luca", "Logo", "Anna", 1150.5))
else:
    for c in ("it", "en", "fr", "es", "ru", "zh"):
        subprocess.run([sys.executable, os.path.abspath(__file__), c], check=True,
                       env={**os.environ, "TKACCONTI_LINGUA": c, "PYTHONIOENCODING": "utf-8"})
    print("OK")

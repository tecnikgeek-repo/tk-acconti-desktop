"""Riempie la cartella TKACCONTI_DATA come farebbe la versione scaricata dal sito: serve al collaudo del pacchetto Store
(passaggio dei dati al primo avvio)."""
import os

import _comune  # noqa: F401

assert os.environ.get("TKACCONTI_DATA"), "manca TKACCONTI_DATA"
from tkacconti import demo, vault  # noqa: E402
from tkacconti.app import apri_archivio  # noqa: E402
from tkacconti.impostazioni import Impostazioni  # noqa: E402
from tkacconti.util import Settings  # noqa: E402

imp = Impostazioni(Settings())
demo.riempi(apri_archivio(), imp)
imp.setValue("welcome_ok", True)
imp.setValue("dispositivo", "vecchio-del-sito")
vault.set_secret("prova-sito", "àèìòù-sito")
print("dati del sito pronti in", os.environ["TKACCONTI_DATA"], os.listdir(os.environ["TKACCONTI_DATA"]))

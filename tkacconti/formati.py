"""Euro e date come l'app per telefono (formati.dart): «44.750 €» se intero, «1.234,56 €» con i decimali,
date «5 mag 2026», ISO «yyyy-MM-dd» per il JSON."""
import re
import secrets
import time
from datetime import datetime

MESI_BREVI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]


def adesso():
    return int(time.time() * 1000)


def arrotonda(v):
    """Arrotondamento come round() di Dart: le metà si allontanano dallo zero (Python arrotonda al pari)."""
    return int(v + 0.5) if v >= 0 else -int(-v + 0.5)


def _migliaia(cifre):
    out = []
    for i, c in enumerate(cifre):
        if i > 0 and (len(cifre) - i) % 3 == 0:
            out.append(".")
        out.append(c)
    return "".join(out)


def euro(v):
    """«44.750 €» se intero, «1.234,56 €» se ha decimali (spazio non separabile prima del simbolo)."""
    v = float(v or 0)
    negativo = v < 0
    a = abs(v)
    centesimi = arrotonda(a * 100)
    t = _migliaia(str(centesimi // 100))
    if a % 1 != 0:
        t = f"{t},{centesimi % 100:02d}"
    return f"{'-' if negativo else ''}{t} €"


def _dt(ms):
    return datetime.fromtimestamp(ms / 1000)


def data_breve(ms):
    """«5 mag 2026», «—» se la data non c'è."""
    if not ms or ms <= 0:
        return "—"
    d = _dt(ms)
    return f"{d.day} {MESI_BREVI[d.month - 1]} {d.year}"


def data_ora(ms):
    """«17 set 2026, 18:42»"""
    if not ms or ms <= 0:
        return "—"
    d = _dt(ms)
    return f"{data_breve(ms)}, {d.hour:02d}:{d.minute:02d}"


def data_iso(ms):
    """«yyyy-MM-dd» per il JSON; vuota se la data non c'è."""
    if not ms or ms <= 0:
        return ""
    d = _dt(ms)
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"


def da_iso(s):
    """«yyyy-MM-dd» → millisecondi (mezzanotte locale), 0 se vuota o non valida."""
    m = re.match(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})", s or "")
    if not m:
        return 0
    a, me, g = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not 1 <= me <= 12 or not 1 <= g <= 31:
        return 0
    try:
        return int(datetime(a, me, g).timestamp() * 1000)
    except (ValueError, OverflowError, OSError):
        return 0


def inizio_giornata(ms):
    d = _dt(ms)
    return int(datetime(d.year, d.month, d.day).timestamp() * 1000)


def oggi():
    return inizio_giornata(adesso())


def leggi_importo(s):
    """Importo scritto a mano: «1.234,56», «1234,56», «1234.56», «1.500 €» → numero (0 se non si capisce)."""
    t = (s or "").strip().replace("€", "").replace(" ", "").replace(" ", "")
    if not t:
        return 0.0
    virgola, punto = "," in t, "." in t
    if virgola and punto:
        t = t.replace(".", "").replace(",", ".")
    elif virgola:
        t = t.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return 0.0
    return v if v == v and v not in (float("inf"), float("-inf")) else 0.0


def per_campo(v):
    """Importo nel campo di modifica: intero senza decimali, altrimenti con la virgola."""
    if v % 1 == 0:
        return str(int(v))
    return f"{v:.2f}".replace(".", ",")


def nuovo_uid():
    """Identificativo di 16 cifre esadecimali (come nuovoUid() dell'app)."""
    return secrets.token_hex(8)

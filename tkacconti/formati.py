"""Euro e date come l'app per telefono (formati.dart): «44.750 €» se intero, «1.234,56 €» con i decimali,
date «5 mag 2026», ISO «yyyy-MM-dd» per il JSON. Nelle altre lingue numeri e date si scrivono come lì
(«€44,750», «5 May 2026», «2026年5月5日»); il simbolo resta sempre €, la valuta degli importi."""
import re
import secrets
import time
from datetime import datetime

from tkacconti.lingua import LINGUA

_MESI_BREVI = {
    "it": ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"],
    "ru": ["янв.", "февр.", "мар.", "апр.", "мая", "июн.", "июл.", "авг.", "сент.", "окт.", "нояб.", "дек."],
}
MESI_BREVI = _MESI_BREVI.get(LINGUA, _MESI_BREVI["it"])
# iniziali dei mesi sotto il grafico degli incassi
INIZIALI_MESI = {"it": "GFMAMGLASOND", "en": "JFMAMJJASOND", "fr": "JFMAMJJASOND", "es": "EFMAMJJASOND",
                 "ru": "ЯФМАМИИАСОНД"}.get(LINGUA) or [str(m) for m in range(1, 13)]
# separatore delle migliaia, dei decimali e dove va il simbolo
_NUMERI = {"it": (".", ",", False), "es": (".", ",", False), "fr": ("\u202f", ",", False), "ru": ("\u00a0", ",", False),
           "en": (",", ".", True), "zh": (",", ".", True)}
MIGLIAIA, DECIMALI, SIMBOLO_PRIMA = _NUMERI.get(LINGUA, _NUMERI["it"])


def adesso():
    return int(time.time() * 1000)


def arrotonda(v):
    """Arrotondamento come round() di Dart: le metà si allontanano dallo zero (Python arrotonda al pari)."""
    return int(v + 0.5) if v >= 0 else -int(-v + 0.5)


def _migliaia(cifre):
    out = []
    for i, c in enumerate(cifre):
        if i > 0 and (len(cifre) - i) % 3 == 0:
            out.append(MIGLIAIA)
        out.append(c)
    return "".join(out)


def euro(v):
    """«44.750 €» se intero, «1.234,56 €» se ha decimali (spazio non separabile prima del simbolo);
    in inglese e in cinese «€44,750» e «€1,234.56»."""
    v = float(v or 0)
    negativo = v < 0
    a = abs(v)
    centesimi = arrotonda(a * 100)
    t = _migliaia(str(centesimi // 100))
    if a % 1 != 0:
        t = f"{t}{DECIMALI}{centesimi % 100:02d}"
    if SIMBOLO_PRIMA:
        return f"{'-' if negativo else ''}€{t}"
    return f"{'-' if negativo else ''}{t} €"


def _dt(ms):
    return datetime.fromtimestamp(ms / 1000)


def data_breve(ms):
    """«5 mag 2026», «—» se la data non c'è."""
    if not ms or ms <= 0:
        return "—"
    d = _dt(ms)
    if LINGUA == "zh":
        return f"{d.year}年{d.month}月{d.day}日"
    return f"{d.day} {MESI_BREVI[d.month - 1]} {d.year}"


def data_ora(ms):
    """«17 set 2026, 18:42»"""
    if not ms or ms <= 0:
        return "—"
    d = _dt(ms)
    return f"{data_breve(ms)}{' ' if LINGUA == 'zh' else ', '}{d.hour:02d}:{d.minute:02d}"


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
    """Importo scritto a mano: «1.234,56», «1234,56», «1234.56», «1.500 €» → numero (0 se non si capisce).
    Con virgola e punto insieme l'ultimo dei due separa i decimali («1,234.56» in inglese); in inglese e in cinese
    «1,500» sono millecinquecento."""
    t = (s or "").strip().replace("€", "")
    for x in (" ", "\u00a0", "\u202f", "'"):
        t = t.replace(x, "")
    if not t:
        return 0.0
    virgola, punto = "," in t, "." in t
    if virgola and punto:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif virgola:
        if DECIMALI == "." and re.fullmatch(r"-?\d{1,3}(,\d{3})+", t):
            t = t.replace(",", "")
        else:
            t = t.replace(",", ".")
    elif punto and DECIMALI == "," and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")  # «1.500» sono millecinquecento, non uno e mezzo
    try:
        v = float(t)
    except ValueError:
        return 0.0
    return v if v == v and v not in (float("inf"), float("-inf")) else 0.0


def per_campo(v):
    """Importo nel campo di modifica: intero senza decimali, altrimenti con la virgola."""
    if v % 1 == 0:
        return str(int(v))
    return f"{v:.2f}".replace(".", DECIMALI)


def nuovo_uid():
    """Identificativo di 16 cifre esadecimali (come nuovoUid() dell'app)."""
    return secrets.token_hex(8)

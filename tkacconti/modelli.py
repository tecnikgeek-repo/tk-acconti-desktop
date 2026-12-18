"""Modelli di tk-acconti (modelli.dart dell'app): stesse tabelle e stesse regole del telefono."""
from dataclasses import dataclass, field, fields, replace

from tkacconti.formati import adesso
from tkacconti.lingua import T

IN_CORSO, DA_SALDARE, CONCLUSO = "inCorso", "daSaldare", "concluso"
DA_MATURARE, LAVORO_FINITO, PAGATA = "daMaturare", "lavoroFinito", "pagata"
ETICHETTE_PROVVIGIONE = {DA_MATURARE: T("Da maturare"), LAVORO_FINITO: T("Lavoro finito"), PAGATA: T("Pagata")}
ETICHETTE_CATEGORIA = {IN_CORSO: T("In corso"), DA_SALDARE: T("Da saldare"), CONCLUSO: T("Concluso")}


def _b(v):
    return v in (1, True)


def _d(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def _i(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _s(v):
    return v if isinstance(v, str) else ""


class _Base:
    BOOL = ()
    REAL = ()

    @classmethod
    def da_riga(cls, r):
        valori = {}
        for f in fields(cls):
            v = r.get(f.name)
            if f.name in cls.BOOL:
                valori[f.name] = _b(v)
            elif f.name in cls.REAL:
                valori[f.name] = _d(v)
            elif f.type in ("int", int):
                valori[f.name] = _i(v)
            else:
                valori[f.name] = _s(v)
        return cls(**valori)

    def riga(self):
        out = {}
        for f in fields(self):
            v = getattr(self, f.name)
            if f.name == "id":
                if v > 0:
                    out["id"] = v
                continue
            out[f.name] = (1 if v else 0) if f.name in self.BOOL else v
        return out

    def copia(self, **k):
        return replace(self, **k)


@dataclass
class Cliente(_Base):
    BOOL = ("daSaldare",)
    id: int = 0
    uid: str = ""
    nome: str = ""  # nome completo mostrato in lista («Mario Rossi»)
    nomeWA: str = ""  # nome nel messaggio WhatsApp («Mario»)
    telefono: str = ""
    email: str = ""
    note: str = ""
    daSaldare: bool = False  # messo a mano: ha la precedenza su tutto nella classificazione
    createdAt: int = field(default_factory=adesso)
    updatedAt: int = field(default_factory=adesso)

    @property
    def nome_breve(self):
        """Nome per WhatsApp: quello indicato, altrimenti la prima parola del nome."""
        return self.nomeWA.strip() if self.nomeWA.strip() else (self.nome.strip().split(" ")[0] if self.nome.strip() else "")


@dataclass
class Progetto(_Base):
    BOOL = ("provvigionePagata", "lavoroFinito")
    REAL = ("totale", "provvigione")
    id: int = 0
    uid: str = ""
    clienteId: int = 0
    nome: str = ""
    url: str = ""
    totale: float = 0.0  # totale concordato in euro
    dataInizio: int = 0  # millisecondi, 0 = non impostata
    dataFine: int = 0
    note: str = ""
    presentatore: str = ""  # copiati dal segnalatore (compatibilità col JSON del plugin)
    presentatoreTel: str = ""
    provvigione: float = 0.0
    provvigionePagata: bool = False
    segnalatoreId: int = 0
    lavoroFinito: bool = False
    provvigionePagataIl: int = 0
    createdAt: int = field(default_factory=adesso)
    updatedAt: int = 0


@dataclass
class Acconto(_Base):
    REAL = ("importo",)
    id: int = 0
    uid: str = ""
    progettoId: int = 0
    importo: float = 0.0
    data: int = field(default_factory=adesso)
    note: str = ""
    createdAt: int = field(default_factory=adesso)
    updatedAt: int = 0


@dataclass
class Segnalatore(_Base):
    id: int = 0
    uid: str = ""
    nome: str = ""
    telefono: str = ""
    note: str = ""
    createdAt: int = field(default_factory=adesso)
    updatedAt: int = 0


# ───────────────────────── viste composte ─────────────────────────

class ProgettoConAcconti:
    def __init__(self, progetto, acconti):
        self.progetto, self.acconti = progetto, acconti

    @property
    def totale_pagato(self):
        return sum(a.importo for a in self.acconti)

    @property
    def residuo(self):
        return self.progetto.totale - self.totale_pagato

    @property
    def percentuale(self):
        t = self.progetto.totale
        return max(0, min(100, int(self.totale_pagato / t * 100))) if t > 0 else 0

    @property
    def pagato_manuale(self):
        """La nota «PAGATO» chiude il progetto anche con un residuo (scelta manuale)."""
        return "PAGATO" in self.progetto.note

    @property
    def concluso(self):
        return self.pagato_manuale or (self.progetto.totale > 0 and self.residuo <= 0)

    @property
    def stato_provvigione(self):
        """Pagata > lavoro finito (a mano o cliente saldato) > da maturare."""
        if self.progetto.provvigionePagata:
            return PAGATA
        if self.progetto.lavoroFinito or self.concluso:
            return LAVORO_FINITO
        return DA_MATURARE


class SegnalatoreConProgetti:
    def __init__(self, segnalatore, progetti):
        self.segnalatore, self.progetti = segnalatore, progetti

    @property
    def totale_provvigioni(self):
        return sum(p.progetto.provvigione for p in self.progetti)

    @property
    def pagato(self):
        return sum(p.progetto.provvigione for p in self.progetti if p.stato_provvigione == PAGATA)

    @property
    def da_pagare(self):
        """Ancora da pagare (lavori in corso + finiti)."""
        return self.totale_provvigioni - self.pagato

    @property
    def pronto(self):
        """Da pagare subito: lavori finiti con provvigione non ancora pagata."""
        return sum(p.progetto.provvigione for p in self.progetti if p.stato_provvigione == LAVORO_FINITO)


class ClienteCompleto:
    def __init__(self, cliente, progetti):
        self.cliente, self.progetti = cliente, progetti

    @property
    def totale(self):
        return sum(p.progetto.totale for p in self.progetti)

    @property
    def incassato(self):
        return sum(p.totale_pagato for p in self.progetti)

    @property
    def residuo(self):
        return self.totale - self.incassato

    @property
    def categoria(self):
        """«da saldare» a mano → DA_SALDARE; nessun progetto → IN_CORSO; tutti conclusi → CONCLUSO; altrimenti IN_CORSO."""
        if self.cliente.daSaldare:
            return DA_SALDARE
        if not self.progetti:
            return IN_CORSO
        return CONCLUSO if all(p.concluso for p in self.progetti) else IN_CORSO

    @property
    def ultimo_acconto(self):
        return max((a.data for p in self.progetti for a in p.acconti), default=0)

"""Le pagine di tk-acconti per computer, gemelle delle schermate dell'app per telefono: Panoramica (da incassare,
segnalatori, clienti con filtri e ricerca), cliente, progetto (anello, date, segnalatore riservato, acconti,
riepilogo in chat), segnalatori con le provvigioni, moduli e Impostazioni (Google Drive e backup)."""
import os
from datetime import datetime

from PySide6.QtCore import QDate, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from tkacconti import ACCENTO, ACCENTO_CHIARO, ACCENTO_SCURO, ACCENTO_TESTO
from tkacconti.comuni import (ROSSO_CHIARO, VERDE, VERDE_CHIARO, Campo, Pagina, apri_url, avatar, card,
                              casella_ricerca, colonne, info_riga, pilla, titolo_card, titolo_sezione)
from tkacconti.formati import INIZIALI_MESI, data_breve, data_ora, euro, leggi_importo, oggi, per_campo
from tkacconti.grafica import (GRIGIO_200, GRIGIO_300, GRIGIO_400, GRIGIO_500, NAVY, ROSSO, Barre, CalendarioTk, Cliccabile,
                               StatoVuoto, TkDialog, avviso, conferma, ic, mini, pulsante, riepilogo, scegli)
from tkacconti.modelli import (CONCLUSO, DA_MATURARE, DA_SALDARE, IN_CORSO, LAVORO_FINITO, PAGATA, Acconto, Cliente,
                               ETICHETTE_PROVVIGIONE, Progetto, Segnalatore)
from tkacconti.whatsapp import apri_whatsapp, etichetta_whatsapp_segnalatore, messaggio_segnalatore, riepilogo_cliente

BLU = "#2e5bff"
BLU_CHIARO = "#e1e8ff"
WHATSAPP = "#128c4a"


# ───────────────────────── pezzi comuni ─────────────────────────

def badge_categoria(c):
    return {CONCLUSO: pilla("Concluso", VERDE, VERDE_CHIARO), IN_CORSO: pilla("In corso", ACCENTO_TESTO, ACCENTO_CHIARO),
            DA_SALDARE: pilla("Da saldare", ROSSO, ROSSO_CHIARO)}[c]


def badge_provvigione(s):
    colori = {DA_MATURARE: (ACCENTO_TESTO, ACCENTO_CHIARO), LAVORO_FINITO: (BLU, BLU_CHIARO), PAGATA: (VERDE, VERDE_CHIARO)}
    return pilla(ETICHETTE_PROVVIGIONE[s], *colori[s])


def colore_avanzamento(percentuale, da_saldare=False):
    """Rosso se da saldare, verde se pagato tutto, altrimenti accento (come l'app)."""
    if da_saldare:
        return ROSSO
    return VERDE if percentuale >= 100 else ACCENTO


class Barra(QWidget):
    """Barra sottile dell'avanzamento."""

    def __init__(self, percentuale, colore=ACCENTO, altezza=6):
        super().__init__()
        self.p, self.c = max(0, min(100, percentuale)), colore
        self.setFixedHeight(altezza)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        r = self.height() / 2
        p.setBrush(QColor(GRIGIO_200))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), r, r)
        if self.p > 0:
            p.setBrush(QColor(self.c))
            p.drawRoundedRect(QRectF(0, 0, self.width() * self.p / 100, self.height()), r, r)


class Anello(QWidget):
    """Anello della percentuale incassata (scheda progetto)."""

    def __init__(self, percentuale, colore=ACCENTO, lato=118):
        super().__init__()
        self.p, self.c = max(0, min(100, percentuale)), colore
        self.setFixedSize(lato, lato)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = 11
        r = QRectF(s / 2, s / 2, self.width() - s, self.height() - s)
        penna = QPen(QColor(GRIGIO_200), s)
        penna.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(penna)
        p.drawArc(r, 0, 360 * 16)
        if self.p > 0:
            penna.setColor(QColor(self.c))
            p.setPen(penna)
            p.drawArc(r, 90 * 16, int(-self.p * 360 / 100 * 16))
        p.setPen(QColor(NAVY))
        f = QFont(p.font())
        f.setPixelSize(26)
        f.setWeight(QFont.Weight.ExtraBold)
        p.setFont(f)
        p.drawText(QRectF(0, -8, self.width(), self.height()), Qt.AlignmentFlag.AlignCenter, f"{self.p}%")
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor(GRIGIO_500))
        p.drawText(QRectF(0, 22, self.width(), self.height()), Qt.AlignmentFlag.AlignCenter, "incassato")


def cifra(valore, etichetta_, colore=NAVY, grande=False):
    """Cifra con l'etichetta sotto (Cifra dell'app)."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    x = QLabel(valore)
    x.setStyleSheet(f"color:{colore}; font-size:{20 if grande else 17}px; font-weight:800;")
    x.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    v.addWidget(x)
    y = QLabel(etichetta_)
    y.setStyleSheet(f"color:{GRIGIO_500}; font-size:12px; font-weight:600;")
    v.addWidget(y)
    return w


def riga_cifre(*cifre):
    h = QHBoxLayout()
    h.setSpacing(10)
    for c in cifre:
        h.addWidget(c, 1)
    return h


def testo(t, colore=GRIGIO_500, dim=12.5, peso=600, a_capo=False):
    l = QLabel(t)
    l.setTextFormat(Qt.TextFormat.PlainText)
    l.setWordWrap(a_capo)
    l.setStyleSheet(f"color:{colore}; font-size:{dim}px; font-weight:{peso};")
    return l


def nome(t):
    l = QLabel(t)
    l.setObjectName("nome")
    l.setTextFormat(Qt.TextFormat.PlainText)
    return l


def voce(etichetta_, valore, colore=NAVY, link=""):
    """Etichetta piccola sopra e valore (Voce dell'app)."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(1)
    v.addWidget(testo(etichetta_, GRIGIO_500, 11.5, 700))
    if link:
        b = QPushButton(valore)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet(f"QPushButton {{ background:transparent; border:0; color:{colore}; font-size:14px;"
                        f" font-weight:700; text-align:left; padding:0; }} QPushButton:hover {{ text-decoration:underline; }}")
        b.clicked.connect(lambda: apri_url(link))
        v.addWidget(b)
    else:
        x = testo(valore, colore, 14, 700, True)
        x.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(x)
    return w


def tasto(testo_, al_clic, colore, fondo, icona=""):
    """Tasto colorato a tutta larghezza (Tasto dell'app)."""
    b = pulsante(("  " + testo_) if icona else testo_, al_clic, icona, "", colore)
    bordo = GRIGIO_200 if fondo in ("#fff", "#ffffff") else fondo
    b.setStyleSheet(f"QPushButton {{ background:{fondo}; border:1px solid {bordo}; border-radius:12px; color:{colore};"
                    f" font-size:13px; font-weight:800; min-height:40px; padding:0 12px; }}"
                    f" QPushButton:hover {{ border:1px solid {colore}; }}")
    return b


def freccia():
    l = QLabel()
    l.setPixmap(ic("avanti", GRIGIO_300, 18).pixmap(18, 18))
    return l


def link_url(u):
    u = u.strip()
    return u if u.startswith(("http://", "https://")) else "https://" + u


def apri_chat(ctx, telefono, testo_):
    if not apri_whatsapp(telefono, testo_):
        avviso(ctx.finestra, "Non riesco ad aprire la chat: controlla di avere un browser predefinito.")


def scegli_data(parent, titolo, ms, cancellabile=False):
    """Calendario TK in una finestra: millisecondi (mezzanotte), 0 = tolta, None = annullato."""
    d = TkDialog(parent, 400)
    d.testa(None, titolo)
    cal = CalendarioTk()
    dt = datetime.fromtimestamp((ms if ms > 0 else oggi()) / 1000)
    cal.setSelectedDate(QDate(dt.year, dt.month, dt.day))
    d.corpo.addWidget(cal)
    esito = {"v": None}

    def ok():
        q = cal.selectedDate()
        esito["v"] = int(datetime(q.year(), q.month(), q.day()).timestamp() * 1000)
        d.accept()

    def togli():
        esito["v"] = 0
        d.accept()

    def a_oggi():
        o = QDate.currentDate()
        cal.setSelectedDate(o)
        cal.setCurrentPage(o.year(), o.month())
    cal.activated.connect(lambda _: ok())
    voci = [("Oggi", "ghost", a_oggi)]
    if cancellabile:
        voci.append(("Nessuna data", "ghost", togli))
    d.pulsanti(voci + [("Annulla", "ghost", d.reject), ("Scegli", "accento", ok)])
    d.exec()
    return esito["v"]


class CampoData(QWidget):
    """Campo data che apre il calendario (vuoto = nessuna data)."""

    def __init__(self, etichetta_, ms, cancellabile=False):
        super().__init__()
        self.ms, self.cancellabile, self.titolo = ms, cancellabile, etichetta_
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 4)
        v.setSpacing(4)
        l = QLabel(etichetta_)
        l.setStyleSheet(f"color:{GRIGIO_500}; font-size:12px; font-weight:700;")
        v.addWidget(l)
        self.b = QPushButton()
        self.b.setIcon(ic("calendario", GRIGIO_500, 18))
        self.b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b.setStyleSheet(f"QPushButton {{ background:#fff; border:1px solid {GRIGIO_200}; border-radius:10px;"
                             f" min-height:36px; text-align:left; padding:0 10px; color:{NAVY}; font-size:14px; }}"
                             f" QPushButton:hover {{ border-color:{ACCENTO}; }}")
        self.b.clicked.connect(self._scegli)
        v.addWidget(self.b)
        self._scrivi()

    def _scrivi(self):
        self.b.setText("  " + (data_breve(self.ms) if self.ms > 0 else "Nessuna data"))

    def _scegli(self):
        v = scegli_data(self.window(), self.titolo, self.ms, self.cancellabile)
        if v is not None:
            self.ms = v
            self._scrivi()


# ───────────────────────── Panoramica ─────────────────────────

FILTRI = [("tutti", "Tutti"), (IN_CORSO, "In corso"), (DA_SALDARE, "Da saldare"), (CONCLUSO, "Conclusi")]
_ORDINE_CATEGORIA = {DA_SALDARE: 0, IN_CORSO: 1, CONCLUSO: 2}


class PaginaHome(Pagina):
    def __init__(self, ctx):
        super().__init__(ctx, "Panoramica")
        self.l_sotto.setText("Acconti, clienti e segnalatori")
        self.filtro = IN_CORSO
        self.cerca = ""
        self.azioni.addWidget(pulsante("Nuovo cliente", lambda: ctx.modifica_cliente(), "persona+", "accento",
                                       "#ffffff", "Nuovo cliente (Ctrl+N)"))

    def cerca_dentro(self):
        if getattr(self, "ricerca", None) is not None:
            self.ricerca.setFocus()
            self.ricerca.selectAll()
            return True
        return False

    def _cambia_ricerca(self, t):
        self.cerca = t.strip()
        self._riempi_clienti()

    def _filtra(self, f):
        self.filtro = f
        for k, b in self.chip.items():
            b.setChecked(k == f)
        self._riempi_clienti()

    def riempi(self):
        a = self.ctx.archivio
        clienti = a.clienti
        totale = sum(c.totale for c in clienti)
        incassato = sum(c.incassato for c in clienti)
        n_da_saldare = sum(1 for c in clienti if c.categoria == DA_SALDARE)

        # incassi degli ultimi 12 mesi, dal più vecchio a questo
        ora = datetime.now()
        mesi = [divmod(ora.year * 12 + ora.month - 1 - i, 12) for i in range(11, -1, -1)]
        incassi = dict.fromkeys(mesi, 0.0)
        for c in clienti:
            for pc in c.progetti:
                for x in pc.acconti:
                    d = datetime.fromtimestamp(x.data / 1000)
                    if (d.year, d.month - 1) in incassi:
                        incassi[d.year, d.month - 1] += x.importo
        self.corpo.addWidget(riepilogo(
            [("Da incassare", euro(max(0.0, totale - incassato)), f"su {euro(totale)} di lavori", None),
             ("Incassato", euro(incassato), "", lambda: self._filtra("tutti")),
             ("Clienti", len(clienti), "", lambda: self._filtra("tutti")),
             ("Da saldare", n_da_saldare, "", lambda: self._filtra(DA_SALDARE))],
            Barre("Incassi, ultimi 12 mesi", [(INIZIALI_MESI[m], v) for (_, m), v in incassi.items()])))
        self.corpo.addWidget(self._card_segnalatori())

        # clienti: filtri e ricerca
        testa = QHBoxLayout()
        testa.setSpacing(8)
        t = QLabel("Clienti")
        t.setStyleSheet(f"color:{NAVY}; font-size:15px; font-weight:800; padding-left:6px;")
        testa.addWidget(t)
        testa.addSpacing(8)
        self.chip = {}
        for k, et in FILTRI:
            b = QPushButton(et)
            b.setObjectName("pastiglia")
            b.setCheckable(True)
            b.setChecked(k == self.filtro)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=k: self._filtra(x))
            self.chip[k] = b
            testa.addWidget(b)
        testa.addStretch(1)
        self.ricerca = casella_ricerca("Cerca cliente…", self._cambia_ricerca)
        self.ricerca.setText(self.cerca)
        self.ricerca.setMinimumWidth(150)
        self.ricerca.setMaximumWidth(300)
        testa.addWidget(self.ricerca)
        self.corpo.addLayout(testa)
        self.box_clienti = QVBoxLayout()
        self.box_clienti.setSpacing(10)
        self.corpo.addLayout(self.box_clienti)
        self._riempi_clienti()

    def _riempi_clienti(self):
        from tkacconti.comuni import svuota
        svuota(self.box_clienti)
        clienti = self.ctx.archivio.clienti
        q = self.cerca.lower()
        filtrati = [c for c in clienti if (not q or q in c.cliente.nome.lower())
                    and (self.filtro == "tutti" or c.categoria == self.filtro)]
        filtrati.sort(key=lambda c: (_ORDINE_CATEGORIA[c.categoria], -c.ultimo_acconto))
        if not filtrati:
            self.box_clienti.addWidget(
                StatoVuoto("persone", "Nessun cliente", "Premi «Nuovo cliente» per aggiungere il primo") if not clienti
                else StatoVuoto("cerca", "Nessun risultato", "Prova un altro filtro o un altro nome"))
            return
        w, cols = colonne(1, 1)
        for i, c in enumerate(filtrati):
            cols[i % 2].addWidget(self._riga(c))
        self.box_clienti.addWidget(w)

    def _riga(self, cc):
        c = cc.cliente
        perc = max(0, min(100, int(cc.incassato / cc.totale * 100))) if cc.totale > 0 else 0
        n = len(cc.progetti)
        descr = ("Nessun progetto" if n == 0 else cc.progetti[0].progetto.nome if n == 1
                 else f"{cc.progetti[0].progetto.nome} · {n} progetti")
        k, v = card(cliccabile=True, margini=(14, 12, 14, 12))
        h = QHBoxLayout()
        h.setSpacing(12)
        h.addWidget(avatar(c.nome))
        col = QVBoxLayout()
        col.setSpacing(3)
        r1 = QHBoxLayout()
        r1.addWidget(nome(c.nome.strip() or "(senza nome)"), 1)
        r1.addWidget(badge_categoria(cc.categoria))
        col.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(testo(descr, GRIGIO_500, 12), 1)
        r2.addWidget(testo(f"{euro(cc.incassato)} su {euro(cc.totale)}", GRIGIO_500, 12))
        col.addLayout(r2)
        col.addSpacing(4)
        col.addWidget(Barra(perc, colore_avanzamento(perc, cc.categoria == DA_SALDARE)))
        h.addLayout(col, 1)
        v.addLayout(h)
        k.clic.connect(lambda cid=c.id: self.ctx.apri_cliente(cid))
        return k

    def _card_segnalatori(self):
        seg = self.ctx.archivio.segnalatori
        da_pagare = sum(x.da_pagare for x in seg)
        pronti = sum(1 for x in seg if x.pronto > 0)
        k, v = card(cliccabile=True, margini=(14, 12, 14, 12))
        h = QHBoxLayout()
        h.setSpacing(12)
        from tkacconti.grafica import riquadro_icona
        h.addWidget(riquadro_icona("persone", ACCENTO_SCURO, 42))
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(nome("Segnalatori"))
        col.addWidget(testo("Chi ti presenta i clienti" if not seg else
                            f"{len(seg)} · provvigioni da pagare {euro(da_pagare)}" if da_pagare > 0 else
                            f"{len(seg)} · provvigioni tutte pagate", GRIGIO_500, 12))
        h.addLayout(col, 1)
        if pronti:
            h.addWidget(pilla(f"{pronti} da pagare", BLU, BLU_CHIARO))
        h.addWidget(freccia())
        v.addLayout(h)
        k.clic.connect(lambda: self.ctx.sezione("segnalatori"))
        return k


# ───────────────────────── cliente ─────────────────────────

class PaginaCliente(Pagina):
    def __init__(self, ctx, cid):
        super().__init__(ctx, "Cliente", indietro=True)
        self.cid = cid
        self.azioni.addWidget(pulsante("Modifica", lambda: self._c() and ctx.modifica_cliente(self._c().cliente),
                                       "modifica", ""))
        self.azioni.addWidget(pulsante("Nuovo progetto", lambda: ctx.modifica_progetto(cid), "piu", "accento",
                                       "#ffffff"))

    def _c(self):
        return self.ctx.archivio.cliente(self.cid)

    def _elimina(self):
        cc = self._c()
        if cc is None:
            return
        c = cc.cliente
        if not conferma(self.ctx.finestra, "Eliminare il cliente?",
                        f"«{c.nome}» e tutti i suoi progetti e acconti verranno eliminati. Operazione non annullabile.",
                        tipo="cestino"):
            return
        self.ctx.archivio.elimina_cliente(c)
        self.ctx.indietro()
        self.ctx.avvisa("Cliente eliminato")

    def _elimina_progetto(self, p):
        if conferma(self.ctx.finestra, "Eliminare il progetto?", f"«{p.nome}» e i suoi acconti verranno eliminati.",
                    tipo="cestino"):
            self.ctx.archivio.elimina_progetto(p)
            self.ctx.avvisa("Progetto eliminato")

    def riempi(self):
        cc = self._c()
        if cc is None:
            self.l_titolo.setText("Cliente eliminato")
            self.l_sotto.setText("")
            return
        c = cc.cliente
        self.l_titolo.setText(c.nome.strip() or "Cliente")
        self.l_sotto.setText(c.telefono.strip() or "Scheda cliente")
        w, (c1, c2) = colonne(5, 6)
        k, v = card()
        h = QHBoxLayout()
        h.setSpacing(14)
        h.addWidget(avatar(c.nome, 52))
        col = QVBoxLayout()
        col.setSpacing(4)
        r = QHBoxLayout()
        r.addWidget(badge_categoria(cc.categoria))
        r.addStretch(1)
        col.addLayout(r)
        n = len(cc.progetti)
        col.addWidget(testo("1 progetto" if n == 1 else f"{n} progetti", GRIGIO_500, 12))
        h.addLayout(col, 1)
        v.addLayout(h)
        v.addSpacing(8)
        v.addLayout(riga_cifre(cifra(euro(cc.totale), "Totale lavori"), cifra(euro(cc.incassato), "Incassato", VERDE),
                               cifra(euro(max(0.0, cc.residuo)), "Da incassare",
                                     ACCENTO_TESTO if cc.residuo > 0 else VERDE)))
        c1.addWidget(k)

        k, v = card()
        v.addLayout(titolo_card("Contatti", "telefono"))
        if not (c.telefono.strip() or c.email.strip() or c.note.strip()):
            v.addWidget(testo("Nessun contatto registrato"))
        if c.telefono.strip():
            v.addWidget(voce("Telefono", c.telefono))
        if c.email.strip():
            v.addWidget(voce("Email", c.email, ACCENTO_SCURO, "mailto:" + c.email.strip()))
        if c.note.strip():
            v.addWidget(voce("Note", c.note))
        if c.telefono.strip():
            v.addWidget(tasto("Scrivi in chat", lambda: apri_chat(self.ctx, c.telefono, f"Ciao {c.nome_breve}! "),
                              "#ffffff", WHATSAPP, "chat"))
        c1.addWidget(k)
        b = QHBoxLayout()
        b.setSpacing(10)
        b.addWidget(tasto("Togli «da saldare»" if c.daSaldare else "Segna da saldare",
                          lambda: self.ctx.archivio.cambia_da_saldare(c), ROSSO, ROSSO_CHIARO), 1)
        b.addWidget(tasto("Elimina cliente", self._elimina, GRIGIO_500, "#ffffff", "cestino"), 1)
        c1.addLayout(b)

        c2.addWidget(titolo_sezione(f"Progetti ({n})"))
        if not cc.progetti:
            c2.addWidget(StatoVuoto("valigetta", "Nessun progetto", "Premi «Nuovo progetto» per crearne uno"))
        for pc in cc.progetti:
            c2.addWidget(self._riga_progetto(pc))
        self.corpo.addWidget(w)

    def _riga_progetto(self, pc):
        p = pc.progetto
        colore = colore_avanzamento(pc.percentuale)
        k, v = card(cliccabile=True, margini=(14, 12, 14, 12))
        h = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(nome(p.nome))
        if p.url.strip():
            col.addWidget(testo(p.url, GRIGIO_500, 12))
        h.addLayout(col, 1)
        pc_l = QLabel(f"{pc.percentuale}%")
        pc_l.setStyleSheet(f"color:{colore}; font-size:16px; font-weight:800;")
        h.addWidget(pc_l)
        h.addWidget(mini("cestino", "Elimina progetto", lambda: self._elimina_progetto(p), ROSSO))
        v.addLayout(h)
        r = QHBoxLayout()
        r.addWidget(testo(f"{euro(pc.totale_pagato)} su {euro(p.totale)}", GRIGIO_500, 12), 1)
        if p.dataFine > 0:
            r.addWidget(testo(f"consegna {data_breve(p.dataFine)}", GRIGIO_500, 11.5))
        v.addLayout(r)
        v.addWidget(Barra(pc.percentuale, colore))
        k.clic.connect(lambda pid=p.id: self.ctx.apri_progetto(pid))
        k.setToolTip("Apri il progetto")
        return k


class PaginaModificaCliente(Pagina):
    def __init__(self, ctx, cliente=None):
        self.nuovo = cliente is None
        super().__init__(ctx, "Nuovo cliente" if self.nuovo else "Modifica cliente", indietro=True)
        self.c = cliente.copia() if cliente else Cliente()
        c = self.c
        # il nome completo è «nome per i messaggi» + cognome, come nell'app
        if cliente is not None:
            nome_wa = c.nomeWA.strip() if c.nomeWA.strip() else (c.nome.strip().split(" ")[0] if c.nome.strip() else "")
            if c.nomeWA.strip():
                cognome = c.nome.replace(c.nomeWA, "", 1).strip()
            else:
                t = c.nome.strip()
                cognome = t[t.index(" ") + 1:] if " " in t else ""
        else:
            nome_wa = cognome = ""
        self.f = {"nomeWA": Campo("Nome (per i messaggi) *", nome_wa),
                  "cognome": Campo("Cognome / Ragione sociale", cognome),
                  "telefono": Campo("Telefono (per i messaggi)", c.telefono, suggerimento="es. 333 1234567"),
                  "email": Campo("Email", c.email), "note": Campo("Note", c.note, righe=3)}
        self.f["nomeWA"].cambiato.connect(lambda _: self.f["nomeWA"].errore(""))
        self.azioni.addWidget(pulsante("Salva", self._salva, "spunta", "accento", "#ffffff", "Salva (Ctrl+S)"))
        w, (c1, c2) = colonne(1, 1)
        k, v = card()
        v.addLayout(titolo_card("Cliente", "persona"))
        for x in self.f.values():
            v.addWidget(x)
        c1.addWidget(k)
        k, v = card()
        v.addLayout(titolo_card("Come si usano", "chat"))
        v.addWidget(testo("Il nome serve per i messaggi in chat («Ciao Mario!»); in elenco compare nome e cognome. "
                          "Il telefono serve per mandare il riepilogo degli acconti al cliente.", a_capo=True))
        c2.addWidget(k)
        self.corpo.addWidget(w)
        self.corpo.addStretch(1)
        self.f["nomeWA"].e.setFocus()

    def aggiorna(self):
        pass  # il modulo si costruisce una volta sola (non si perde quello che si sta scrivendo)

    def salva_scorciatoia(self):
        self._salva()

    def _salva(self):
        f = self.f
        n = f["nomeWA"].testo().strip()
        if not n:
            f["nomeWA"].errore("Scrivi il nome")
            f["nomeWA"].e.setFocus()
            return
        cog = f["cognome"].testo().strip()
        c = self.c.copia(nome=f"{n} {cog}" if cog else n, nomeWA=n, telefono=f["telefono"].testo().strip(),
                         email=f["email"].testo().strip(), note=f["note"].testo().strip())
        cid = self.ctx.archivio.salva_cliente(c)
        if self.nuovo:
            self.ctx.sostituisci_con(lambda: PaginaCliente(self.ctx, cid))
        else:
            self.ctx.indietro()
        self.ctx.avvisa("Cliente salvato")


# ───────────────────────── progetto ─────────────────────────

class CardSegnalatore(Cliccabile):
    """«Segnalato da» riservato: chiusa mostra un lucchetto, al clic si apre e rivela chi e lo stato."""

    def __init__(self, ctx, pc):
        super().__init__("card")
        self.ctx, self.pc, self.aperta = ctx, pc, False
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(14, 12, 14, 12)
        self.clic.connect(self._gira)
        self._disegna()

    def _gira(self):
        self.aperta = not self.aperta
        self._disegna()

    def _disegna(self):
        from tkacconti.comuni import svuota
        svuota(self.v)
        p = self.pc.progetto
        if not self.aperta:
            self.setToolTip("Clic per vedere chi ha segnalato il progetto")
            l = QLabel()
            l.setPixmap(ic("lucchetto", GRIGIO_300, 18).pixmap(18, 18))
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setFixedHeight(28)
            self.v.addWidget(l)
            self.setStyleSheet("")
            return
        self.setToolTip("Clic per nascondere")
        self.setStyleSheet(f"QFrame#card {{ border:1px solid {ACCENTO}; }}")
        h = QHBoxLayout()
        h.setSpacing(10)
        h.addWidget(avatar(p.presentatore, 38))
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(testo("Segnalato da", GRIGIO_500, 11, 700))
        col.addWidget(nome(p.presentatore))
        r = QHBoxLayout()
        r.addWidget(badge_provvigione(self.pc.stato_provvigione))
        r.addStretch(1)
        col.addLayout(r)
        h.addLayout(col, 1)
        b = pulsante("Apri scheda", lambda: self.ctx.apri_segnalatore(p.segnalatoreId), "", "")
        b.setStyleSheet(f"QPushButton {{ background:{NAVY}; color:#fff; border:0; border-radius:12px; padding:8px 14px;"
                        f" font-weight:800; }}")
        h.addWidget(b)
        self.v.addLayout(h)


class PaginaProgetto(Pagina):
    def __init__(self, ctx, pid):
        super().__init__(ctx, "Progetto", indietro=True)
        self.pid = pid
        self.azioni.addWidget(pulsante("Modifica", self._modifica, "modifica", ""))
        self.azioni.addWidget(pulsante("Elimina", self._elimina, "cestino", "", ROSSO))
        self.azioni.addWidget(pulsante("Acconto", lambda: dialogo_acconto(ctx, pid, None), "euro", "accento", "#ffffff",
                                       "Nuovo acconto (Ctrl+N)"))

    def _pc(self):
        return self.ctx.archivio.progetto(self.pid)

    def nuovo(self):
        dialogo_acconto(self.ctx, self.pid, None)

    def _modifica(self):
        pc = self._pc()
        if pc:
            self.ctx.modifica_progetto(pc.progetto.clienteId, pc.progetto)

    def _elimina(self):
        pc = self._pc()
        if pc and conferma(self.ctx.finestra, "Eliminare il progetto?",
                           f"«{pc.progetto.nome}» e i suoi acconti verranno eliminati.", tipo="cestino"):
            self.ctx.archivio.elimina_progetto(pc.progetto)
            self.ctx.indietro()
            self.ctx.avvisa("Progetto eliminato")

    def _elimina_acconto(self, a):
        if conferma(self.ctx.finestra, "Eliminare l'acconto?",
                    f"Verrà eliminato l'acconto da {euro(a.importo)} del {data_breve(a.data)}.", tipo="cestino"):
            self.ctx.archivio.elimina_acconto(a)
            self.ctx.avvisa("Acconto eliminato")

    def riempi(self):
        pc = self._pc()
        if pc is None:
            self.l_titolo.setText("Progetto eliminato")
            self.l_sotto.setText("")
            return
        p = pc.progetto
        cc = self.ctx.archivio.cliente(p.clienteId)
        cliente = cc.cliente if cc else None
        colore = colore_avanzamento(pc.percentuale)
        acconti = sorted(pc.acconti, key=lambda a: -a.data)
        self.l_titolo.setText(p.nome)
        self.l_sotto.setText(cliente.nome if cliente else "")
        w, (c1, c2) = colonne(5, 6)
        k, v = card(margini=(20, 18, 20, 18))
        h = QHBoxLayout()
        h.setSpacing(22)
        h.addWidget(Anello(pc.percentuale, colore))
        col = QVBoxLayout()
        col.setSpacing(8)
        col.addWidget(cifra(euro(p.totale), "Totale", grande=True))
        col.addWidget(cifra(euro(pc.totale_pagato), "Incassato", grande=True))
        col.addWidget(cifra(euro(max(0.0, pc.residuo)), "Residuo", ACCENTO_TESTO if pc.residuo > 0 else VERDE, True))
        h.addLayout(col, 1)
        v.addLayout(h)
        c1.addWidget(k)
        if p.dataInizio > 0 or p.dataFine > 0 or p.url.strip() or p.note.strip():
            k, v = card()
            if p.dataInizio > 0 or p.dataFine > 0:
                r = QHBoxLayout()
                r.addWidget(voce("Inizio", data_breve(p.dataInizio)), 1)
                r.addWidget(voce("Consegna", data_breve(p.dataFine)), 1)
                v.addLayout(r)
            if p.url.strip():
                v.addWidget(voce("Sito", p.url, BLU, link_url(p.url)))
            if p.note.strip():
                v.addWidget(voce("Note", p.note))
            c1.addWidget(k)
        if p.segnalatoreId > 0:
            c1.addWidget(CardSegnalatore(self.ctx, pc))
        b = tasto("Invia riepilogo al cliente in chat",
                  lambda: apri_chat(self.ctx, cliente.telefono if cliente else "", riepilogo_cliente(cliente, pc)),
                  "#ffffff", WHATSAPP, "chat")
        b.setMinimumHeight(48)
        c1.addWidget(b)

        c2.addWidget(titolo_sezione("Acconti · nessuno" if not acconti else
                                   f"Acconti · {len(acconti)} · ultimo {data_breve(acconti[0].data)}"))
        if not acconti:
            c2.addWidget(StatoVuoto("euro", "Nessun acconto", "Premi «Acconto» per registrare il primo pagamento"))
        for a in acconti:
            c2.addWidget(self._riga_acconto(a, colore))
        if acconti:
            c2.addWidget(testo("Clic su un acconto per modificarlo", GRIGIO_400, 11.5))
        self.corpo.addWidget(w)

    def _riga_acconto(self, a, colore):
        k, v = card(cliccabile=True, margini=(12, 10, 10, 10))
        h = QHBoxLayout()
        h.setSpacing(12)
        pall = QLabel()
        pall.setFixedSize(24, 24)
        pall.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pall.setStyleSheet(f"background:#fff; border:2px solid {colore}; border-radius:12px;")
        pall.setPixmap(ic("spunta", colore, 12).pixmap(12, 12))
        h.addWidget(pall)
        col = QVBoxLayout()
        col.setSpacing(0)
        x = QLabel(euro(a.importo))
        x.setStyleSheet(f"color:{NAVY}; font-size:15px; font-weight:800;")
        col.addWidget(x)
        col.addWidget(testo(data_breve(a.data) + (f" · {a.note}" if a.note.strip() else ""), GRIGIO_500, 12))
        h.addLayout(col, 1)
        h.addWidget(mini("cestino", "Elimina acconto", lambda: self._elimina_acconto(a), ROSSO))
        v.addLayout(h)
        k.clic.connect(lambda: dialogo_acconto(self.ctx, a.progettoId, a))
        return k


def dialogo_acconto(ctx, progetto_id, acconto):
    """Nuovo acconto o modifica di uno esistente (finestra TK)."""
    d = TkDialog(ctx.finestra, 420)
    d.testa(None, "Nuovo acconto" if acconto is None else "Modifica acconto")
    stato = {"data": acconto.data if acconto is not None and acconto.data > 0 else oggi()}
    et = QLabel("Importo (€) *")
    et.setObjectName("asotto")
    d.corpo.addWidget(et)
    importo = QLineEdit(per_campo(acconto.importo) if acconto is not None and acconto.importo > 0 else "")
    importo.setPlaceholderText("es. 500")
    d.corpo.addWidget(importo)
    err = QLabel("")
    err.setStyleSheet("color:#fca5a5; font-size:12.5px; font-weight:700;")
    err.hide()
    d.corpo.addWidget(err)
    et = QLabel("Data")
    et.setObjectName("asotto")
    d.corpo.addWidget(et)
    b_data = QPushButton()
    b_data.setObjectName("voce")
    b_data.setIcon(ic("calendario", "#cbd5e1", 18))
    b_data.setCursor(Qt.CursorShape.PointingHandCursor)

    def scrivi_data():
        b_data.setText("  " + data_breve(stato["data"]))

    def cambia_data():
        v = scegli_data(d, "Data dell'acconto", stato["data"])
        if v:
            stato["data"] = v
            scrivi_data()
    b_data.clicked.connect(cambia_data)
    scrivi_data()
    d.corpo.addWidget(b_data)
    et = QLabel("Note (facoltative)")
    et.setObjectName("asotto")
    d.corpo.addWidget(et)
    note = QLineEdit(acconto.note if acconto is not None else "")
    d.corpo.addWidget(note)

    def salva():
        v = leggi_importo(importo.text())
        if v <= 0:
            err.setText("Scrivi l'importo")
            err.show()
            importo.setFocus()
            return
        ctx.archivio.salva_acconto((acconto or Acconto()).copia(progettoId=progetto_id, importo=v, data=stato["data"],
                                                                note=note.text().strip()))
        d.accept()
        ctx.avvisa("Acconto salvato")
    importo.textChanged.connect(lambda _: err.hide())
    importo.returnPressed.connect(salva)
    note.returnPressed.connect(salva)
    d.pulsanti([("Annulla", "ghost", d.reject), ("Salva", "accento", salva)])
    importo.setFocus()
    d.exec()


class PaginaModificaProgetto(Pagina):
    def __init__(self, ctx, cliente_id, progetto=None):
        self.vecchio = progetto
        super().__init__(ctx, "Nuovo progetto" if progetto is None else "Modifica progetto", indietro=True)
        self.cliente_id = cliente_id
        p = progetto or Progetto()
        cc = ctx.archivio.cliente(cliente_id)
        self.l_sotto.setText(cc.cliente.nome if cc else "")
        self.f = {"nome": Campo("Nome progetto *", p.nome), "url": Campo("Sito / indirizzo", p.url),
                  "totale": Campo("Totale concordato (€) *", per_campo(p.totale) if p.totale > 0 else "",
                                  suggerimento="es. 1500"),
                  "note": Campo("Note", p.note, righe=3),
                  "provvigione": Campo("Provvigione (€)", per_campo(p.provvigione) if p.provvigione > 0 else "",
                                       suggerimento="es. 150")}
        self.inizio = CampoData("Inizio", p.dataInizio if progetto else oggi(), cancellabile=True)
        self.fine = CampoData("Consegna prevista", p.dataFine, cancellabile=True)
        self.segnalatore_id = p.segnalatoreId
        self.finito = QCheckBox("Lavoro finito (anche se il cliente non ha saldato)")
        self.finito.setChecked(p.lavoroFinito)
        self.pagata = QCheckBox("Provvigione già pagata")
        self.pagata.setChecked(p.provvigionePagata)
        for k in ("nome", "totale"):
            self.f[k].cambiato.connect(lambda _, x=k: self.f[x].errore(""))
        self.azioni.addWidget(pulsante("Salva progetto", self._salva, "spunta", "accento", "#ffffff", "Salva (Ctrl+S)"))

        w, (c1, c2) = colonne(1, 1)
        k, v = card()
        v.addLayout(titolo_card("Progetto", "valigetta"))
        for x in (self.f["nome"], self.f["url"], self.f["totale"]):
            v.addWidget(x)
        r = QHBoxLayout()
        r.setSpacing(12)
        r.addWidget(self.inizio, 1)
        r.addWidget(self.fine, 1)
        v.addLayout(r)
        v.addWidget(self.f["note"])
        c1.addWidget(k)
        k, v = card()
        lucch = QLabel()
        lucch.setPixmap(ic("lucchetto", GRIGIO_300, 18).pixmap(18, 18))
        v.addLayout(titolo_card("Segnalato da", "persone", destra=lucch))
        v.addWidget(testo("Riservato: compare solo nella scheda progetto, mai nel riepilogo al cliente.", a_capo=True))
        et = QLabel("Segnalatore")
        et.setStyleSheet(f"color:{GRIGIO_500}; font-size:12px; font-weight:700;")
        v.addWidget(et)
        self.b_segn = QPushButton()
        self.b_segn.setIcon(ic("persone", GRIGIO_500, 18))
        self.b_segn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_segn.setStyleSheet(f"QPushButton {{ background:#fff; border:1px solid {GRIGIO_200}; border-radius:10px;"
                                  f" min-height:36px; text-align:left; padding:0 10px; color:{NAVY}; font-size:14px; }}"
                                  f" QPushButton:hover {{ border-color:{ACCENTO}; }}")
        self.b_segn.clicked.connect(self._scegli_segnalatore)
        v.addWidget(self.b_segn)
        self.box_provv = QWidget()
        bv = QVBoxLayout(self.box_provv)
        bv.setContentsMargins(0, 6, 0, 0)
        bv.setSpacing(6)
        bv.addWidget(self.f["provvigione"])
        bv.addWidget(self.finito)
        bv.addWidget(self.pagata)
        v.addWidget(self.box_provv)
        c2.addWidget(k)
        self.corpo.addWidget(w)
        self.corpo.addStretch(1)
        self._mostra_segnalatore()
        self.f["nome"].e.setFocus()

    def aggiorna(self):
        self._mostra_segnalatore()  # un segnalatore nuovo appena creato; i campi scritti restano

    def salva_scorciatoia(self):
        self._salva()

    def _mostra_segnalatore(self):
        s = self.ctx.archivio.segnalatore(self.segnalatore_id)
        if s is None:
            self.segnalatore_id = 0
        self.b_segn.setText("  " + (s.segnalatore.nome if s else "Nessuno"))
        self.box_provv.setVisible(self.segnalatore_id > 0)

    def imposta_segnalatore(self, sid):
        self.segnalatore_id = sid
        self._mostra_segnalatore()

    def _scegli_segnalatore(self):
        voci = [(0, "chiudi", "Nessuno")]
        voci += [(s.segnalatore.id, "persona", s.segnalatore.nome + (f" · {s.segnalatore.telefono}"
                                                                     if s.segnalatore.telefono.strip() else ""))
                 for s in self.ctx.archivio.segnalatori]
        voci.append((-1, "persona+", "Nuovo segnalatore"))
        v = scegli(self.ctx.finestra, "Segnalato da", voci, self.segnalatore_id)
        if v is None:
            return
        if v == -1:
            self.ctx.modifica_segnalatore(None, al_salvataggio=self.imposta_segnalatore)
            return
        self.imposta_segnalatore(v)

    def _salva(self):
        f = self.f
        tot = leggi_importo(f["totale"].testo())
        ok = True
        if not f["nome"].testo().strip():
            f["nome"].errore("Scrivi il nome del progetto")
            ok = False
        if tot <= 0:
            f["totale"].errore("Scrivi il totale concordato")
            ok = False
        if not ok:
            return
        vecchio = self.vecchio
        con = self.segnalatore_id > 0
        pagata = con and self.pagata.isChecked()
        p = (vecchio or Progetto()).copia(
            clienteId=self.cliente_id, nome=f["nome"].testo().strip(), url=f["url"].testo().strip(), totale=tot,
            dataInizio=self.inizio.ms, dataFine=self.fine.ms, note=f["note"].testo().strip(),
            segnalatoreId=self.segnalatore_id, provvigione=leggi_importo(f["provvigione"].testo()) if con else 0.0,
            provvigionePagata=pagata, lavoroFinito=con and self.finito.isChecked(),
            provvigionePagataIl=0 if not pagata else (vecchio.provvigionePagataIl if vecchio is not None
                                                      and vecchio.provvigionePagata else _adesso()))
        pid = self.ctx.archivio.salva_progetto(p)
        if vecchio is None:
            self.ctx.sostituisci_con(lambda: PaginaProgetto(self.ctx, pid))
        else:
            self.ctx.indietro()
        self.ctx.avvisa("Progetto salvato")


def _adesso():
    from tkacconti.formati import adesso
    return adesso()


# ───────────────────────── segnalatori ─────────────────────────

class PaginaSegnalatori(Pagina):
    def __init__(self, ctx):
        super().__init__(ctx, "Segnalatori")
        self.l_sotto.setText("Chi ti presenta i clienti")
        self.azioni.addWidget(pulsante("Nuovo segnalatore", lambda: ctx.modifica_segnalatore(None), "persona+",
                                       "accento", "#ffffff"))

    def nuovo(self):
        self.ctx.modifica_segnalatore(None)

    def riempi(self):
        seg = self.ctx.archivio.segnalatori
        # prima chi ha compensi pronti, poi chi ha ancora qualcosa in sospeso
        ordinati = sorted(seg, key=lambda x: (0 if x.pronto > 0 else 1, 0 if x.da_pagare > 0 else 1,
                                              x.segnalatore.nome.lower()))
        if seg:
            k, v = card()
            v.addLayout(riga_cifre(cifra(euro(sum(x.totale_provvigioni for x in seg)), "Provvigioni"),
                                   cifra(euro(sum(x.pagato for x in seg)), "Pagate", VERDE),
                                   cifra(euro(sum(x.da_pagare for x in seg)), "Da pagare", ACCENTO_TESTO)))
            self.corpo.addWidget(k)
        if not ordinati:
            self.corpo.addWidget(StatoVuoto("persone", "Nessun segnalatore",
                                            "Premi «Nuovo segnalatore» oppure scegli «Segnalato da» in un progetto"))
            return
        w, cols = colonne(1, 1)
        for i, s in enumerate(ordinati):
            cols[i % 2].addWidget(self._riga(s))
        self.corpo.addWidget(w)

    def _riga(self, sp):
        s = sp.segnalatore
        n = len(sp.progetti)
        k, v = card(cliccabile=True, margini=(14, 12, 14, 12))
        h = QHBoxLayout()
        h.setSpacing(12)
        h.addWidget(avatar(s.nome))
        col = QVBoxLayout()
        col.setSpacing(2)
        r1 = QHBoxLayout()
        r1.addWidget(nome(s.nome), 1)
        if sp.pronto > 0:
            r1.addWidget(pilla("Da pagare", BLU, BLU_CHIARO))
        elif sp.da_pagare > 0:
            r1.addWidget(pilla("In attesa", ACCENTO_TESTO, ACCENTO_CHIARO))
        elif n > 0:
            r1.addWidget(pilla("Saldato", VERDE, VERDE_CHIARO))
        col.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(testo("1 lavoro portato" if n == 1 else f"{n} lavori portati", GRIGIO_500, 12), 1)
        r2.addWidget(testo(f"da pagare {euro(sp.da_pagare)}" if sp.da_pagare > 0 else euro(sp.totale_provvigioni),
                           ACCENTO_TESTO if sp.da_pagare > 0 else GRIGIO_500, 12, 700))
        col.addLayout(r2)
        h.addLayout(col, 1)
        h.addWidget(freccia())
        v.addLayout(h)
        k.clic.connect(lambda sid=s.id: self.ctx.apri_segnalatore(sid))
        return k


_ORDINE_STATO = {LAVORO_FINITO: 0, DA_MATURARE: 1, PAGATA: 2}


class PaginaSegnalatore(Pagina):
    def __init__(self, ctx, sid):
        super().__init__(ctx, "Segnalatore", indietro=True)
        self.sid = sid
        self.azioni.addWidget(pulsante("Modifica", lambda: self._s() and ctx.modifica_segnalatore(self._s().segnalatore),
                                       "modifica", ""))

    def _s(self):
        return self.ctx.archivio.segnalatore(self.sid)

    def _nome_cliente(self, pc):
        cc = self.ctx.archivio.cliente(pc.progetto.clienteId)
        return cc.cliente.nome if cc else None

    def _whatsapp(self, pc, stato):
        s = self._s().segnalatore
        apri_chat(self.ctx, s.telefono, messaggio_segnalatore(stato, s.nome, pc.progetto.nome, self._nome_cliente(pc),
                                                              pc.progetto.provvigione))

    def _avanza(self, pc):
        s = self._s().segnalatore
        stato = pc.stato_provvigione
        nuovo = None
        if stato == DA_MATURARE:
            self.ctx.archivio.cambia_lavoro_finito(pc.progetto)
            nuovo = LAVORO_FINITO
        else:
            self.ctx.archivio.cambia_provvigione_pagata(pc.progetto)
            if stato == LAVORO_FINITO:
                nuovo = PAGATA
        if nuovo is None or not s.telefono.strip():
            return
        if conferma(self.ctx.finestra, "Provvigione pagata" if nuovo == PAGATA else "Lavoro finito",
                    f"Vuoi avvisare {s.nome.strip().split(' ')[0]} con un messaggio in chat?", si="Invia messaggio",
                    tipo="domanda"):
            nuovo_pc = self.ctx.archivio.progetto(pc.progetto.id) or pc
            self._whatsapp(nuovo_pc, nuovo)

    def _elimina(self):
        s = self._s().segnalatore
        if not conferma(self.ctx.finestra, "Eliminare il segnalatore?",
                        f"«{s.nome}» verrà eliminato. I progetti restano, senza segnalatore e senza provvigione "
                        "collegata.", tipo="cestino"):
            return
        self.ctx.archivio.elimina_segnalatore(s)
        self.ctx.indietro()
        self.ctx.avvisa("Segnalatore eliminato")

    def riempi(self):
        sp = self._s()
        if sp is None:
            self.l_titolo.setText("Segnalatore eliminato")
            self.l_sotto.setText("")
            return
        s = sp.segnalatore
        self.l_titolo.setText(s.nome)
        self.l_sotto.setText(s.telefono.strip() or "Segnalatore")
        lavori = sorted(sp.progetti, key=lambda pc: (_ORDINE_STATO[pc.stato_provvigione], -pc.progetto.createdAt))
        w, (c1, c2) = colonne(5, 6)
        k, v = card()
        h = QHBoxLayout()
        h.setSpacing(14)
        h.addWidget(avatar(s.nome, 52))
        col = QVBoxLayout()
        col.setSpacing(1)
        x = QLabel(s.nome)
        x.setStyleSheet(f"color:{NAVY}; font-size:16px; font-weight:800;")
        col.addWidget(x)
        n = len(sp.progetti)
        col.addWidget(testo("1 lavoro portato" if n == 1 else f"{n} lavori portati", GRIGIO_500, 12))
        h.addLayout(col, 1)
        v.addLayout(h)
        v.addSpacing(8)
        v.addLayout(riga_cifre(cifra(euro(sp.totale_provvigioni), "Totale"), cifra(euro(sp.pagato), "Pagato", VERDE),
                               cifra(euro(sp.da_pagare), "Da pagare", ACCENTO_TESTO if sp.da_pagare > 0 else VERDE)))
        if sp.pronto > 0:
            v.addWidget(testo(f"{euro(sp.pronto)} pronti da pagare (lavori finiti)", BLU, 12.5, 700))
        c1.addWidget(k)
        if s.note.strip():
            k, v = card()
            v.addWidget(voce("Note", s.note))
            c1.addWidget(k)
        b = QHBoxLayout()
        b.setSpacing(10)
        if s.telefono.strip():
            b.addWidget(tasto("Scrivi in chat", lambda: apri_chat(self.ctx, s.telefono,
                                                                  f"Ciao {s.nome.strip().split(' ')[0]}! "),
                              "#ffffff", WHATSAPP, "chat"), 1)
        b.addWidget(tasto("Elimina segnalatore", self._elimina, GRIGIO_500, "#ffffff", "cestino"), 1)
        c1.addLayout(b)

        c2.addWidget(titolo_sezione(f"Lavori portati ({len(lavori)})"))
        if not lavori:
            c2.addWidget(StatoVuoto("valigetta", "Nessun lavoro",
                                    "Scegli questo segnalatore in «Segnalato da» di un progetto"))
        for pc in lavori:
            c2.addWidget(self._lavoro(pc, bool(s.telefono.strip())))
        self.corpo.addWidget(w)

    def _lavoro(self, pc, ha_telefono):
        p = pc.progetto
        stato = pc.stato_provvigione
        k, v = card(cliccabile=True, margini=(14, 12, 14, 12))
        h = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(nome(p.nome))
        cliente = self._nome_cliente(pc)
        col.addWidget(testo(" · ".join(x for x in (cliente, f"lavoro al {pc.percentuale}% incassato")
                                       if x and x.strip()), GRIGIO_500, 12))
        h.addLayout(col, 1)
        dx = QVBoxLayout()
        dx.setSpacing(3)
        x = QLabel(euro(p.provvigione))
        x.setStyleSheet(f"color:{NAVY}; font-size:16px; font-weight:800;")
        x.setAlignment(Qt.AlignmentFlag.AlignRight)
        dx.addWidget(x)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(badge_provvigione(stato))
        dx.addLayout(r)
        h.addLayout(dx)
        v.addLayout(h)
        if stato == PAGATA and p.provvigionePagataIl > 0:
            v.addWidget(testo(f"pagata il {data_breve(p.provvigionePagataIl)}", GRIGIO_500, 11.5))
        b = QHBoxLayout()
        b.setSpacing(8)
        if ha_telefono:
            b.addWidget(tasto(etichetta_whatsapp_segnalatore(stato), lambda: self._whatsapp(pc, stato), "#ffffff",
                              WHATSAPP, "chat"), 1)
        if stato == DA_MATURARE:
            b.addWidget(tasto("Segna lavoro finito", lambda: self._avanza(pc), BLU, BLU_CHIARO), 1)
        elif stato == LAVORO_FINITO:
            b.addWidget(tasto("Segna pagata", lambda: self._avanza(pc), VERDE, VERDE_CHIARO), 1)
        else:
            b.addWidget(tasto("Annulla pagamento", lambda: self._avanza(pc), GRIGIO_500, "#ffffff"), 1)
        v.addLayout(b)
        k.clic.connect(lambda pid=p.id: self.ctx.apri_progetto(pid))
        return k


class PaginaModificaSegnalatore(Pagina):
    def __init__(self, ctx, segnalatore=None, al_salvataggio=None):
        self.vecchio = segnalatore
        self.al_salvataggio = al_salvataggio
        super().__init__(ctx, "Nuovo segnalatore" if segnalatore is None else "Modifica segnalatore", indietro=True)
        s = segnalatore or Segnalatore()
        self.f = {"nome": Campo("Nome e cognome *", s.nome),
                  "telefono": Campo("Telefono (per i messaggi)", s.telefono, suggerimento="es. 333 1234567"),
                  "note": Campo("Note", s.note, righe=3)}
        self.f["nome"].cambiato.connect(lambda _: self.f["nome"].errore(""))
        self.azioni.addWidget(pulsante("Salva segnalatore", self._salva, "spunta", "accento", "#ffffff",
                                       "Salva (Ctrl+S)"))
        w, (c1, c2) = colonne(1, 1)
        k, v = card()
        v.addLayout(titolo_card("Segnalatore", "persona"))
        for x in self.f.values():
            v.addWidget(x)
        c1.addWidget(k)
        k, v = card()
        v.addLayout(titolo_card("A cosa serve", "persone"))
        v.addWidget(testo("Chi ti presenta un cliente: lo scegli in «Segnalato da» nel progetto e ne segui la "
                          "provvigione fino al pagamento, con i messaggi già scritti per la chat.", a_capo=True))
        c2.addWidget(k)
        self.corpo.addWidget(w)
        self.corpo.addStretch(1)
        self.f["nome"].e.setFocus()

    def aggiorna(self):
        pass

    def salva_scorciatoia(self):
        self._salva()

    def _salva(self):
        f = self.f
        if not f["nome"].testo().strip():
            f["nome"].errore("Scrivi nome e cognome")
            f["nome"].e.setFocus()
            return
        sid = self.ctx.archivio.salva_segnalatore((self.vecchio or Segnalatore()).copia(
            nome=f["nome"].testo().strip(), telefono=f["telefono"].testo().strip(), note=f["note"].testo().strip()))
        if self.al_salvataggio is not None:
            self.ctx.indietro()
            self.al_salvataggio(sid)
        elif self.vecchio is None:
            self.ctx.sostituisci_con(lambda: PaginaSegnalatore(self.ctx, sid))
        else:
            self.ctx.indietro()
        self.ctx.avvisa("Segnalatore salvato")


# ───────────────────────── impostazioni ─────────────────────────

class PaginaImpostazioni(Pagina):
    def __init__(self, ctx):
        super().__init__(ctx, "Impostazioni")
        self.l_sotto.setText("Google Drive, lingua e backup dei dati")

    def riempi(self):
        w, (sx, dx) = colonne(1, 1)
        sx.addWidget(self._card_drive())
        sx.addWidget(self._card_lingua())
        dx.addWidget(self._card_backup())
        a = self.ctx.archivio
        k, v = card()
        v.addLayout(titolo_card("I tuoi dati", "archivio"))
        progetti = sum(len(c.progetti) for c in a.clienti)
        acconti = sum(len(p.acconti) for c in a.clienti for p in c.progetti)
        for et, val in (("Clienti", str(len(a.clienti))), ("Progetti", str(progetti)), ("Acconti", str(acconti)),
                        ("Segnalatori", str(len(a.segnalatori)))):
            v.addWidget(info_riga(et, val))
        dx.addWidget(k)
        self.corpo.addWidget(w)

    def _card_drive(self):
        ctx = self.ctx
        imp, r = ctx.impostazioni, ctx.regista
        k, v = card()
        v.addLayout(titolo_card("Google Drive", "nuvola", ACCENTO))
        if not imp.drive:
            v.addWidget(testo("Facoltativo. I tuoi dati uguali su tutti i telefoni e i computer, e al sicuro se cambi "
                              "computer: si sincronizzano da soli e per ogni cliente, progetto o acconto vale la "
                              "modifica più recente. Senza Google Drive tk-acconti funziona lo stesso e i dati restano "
                              "sul computer.", a_capo=True))
            v.addWidget(pulsante("Collega Google Drive", ctx.collega_drive, "nuvola", "accento", "#ffffff"))
            return k

        def intero(chiave):
            try:
                return int(imp.value(chiave, 0) or 0)
            except (TypeError, ValueError):
                return 0
        v.addWidget(testo("Clienti, progetti, acconti e segnalatori si sincronizzano da soli.", a_capo=True))
        if imp.drive_account:
            v.addWidget(info_riga("Account", imp.drive_account))
        from tkacconti import cartella_drive
        v.addWidget(info_riga("Cartella", cartella_drive.nome_cartella(imp)))
        v.addWidget(info_riga("Stato", "Sto sincronizzando…" if r.in_corso else (r.esito or "—")))
        ultima = intero("drive_ultima")
        v.addWidget(info_riga("Ultima volta", data_ora(ultima) if ultima else "—"))
        altri, ultimo = intero("drive_altri"), intero("drive_ultimo_altri")
        v.addWidget(info_riga("Altri dispositivi", "nessuno: collega gli altri con la stessa email" if altri == 0 else
                              f"{altri}" + (f", ultimo invio {data_ora(ultimo)}" if ultimo else "")))
        if r.esito in ("Ricollega Google Drive dalle Impostazioni.",
                       "Ricollega Google Drive dalle Impostazioni: serve il permesso per la cartella scelta."):
            v.addWidget(pulsante("Ricollega Google Drive", ctx.collega_drive, "collega", "accento", "#ffffff"))
        b = QHBoxLayout()
        b.setSpacing(8)
        b.addWidget(pulsante("Sincronizza adesso", r.subito, "aggiorna", "accento", "#ffffff", "Sincronizza adesso (F5)"))
        b.addWidget(pulsante("Scollega", lambda: ctx.scollega_drive(False), "chiudi", ""))
        v.addLayout(b)
        v.addWidget(pulsante("Scegli la cartella", lambda: cartella_drive.scegli_cartella(ctx), "cartella", ""))
        v.addWidget(pulsante("Scollega e cancella i dati su Google Drive", lambda: ctx.scollega_drive(True), "cestino",
                             "", ROSSO))
        if r.in_corso:
            for x in k.findChildren(QPushButton):
                x.setEnabled(False)
        return k

    def _card_lingua(self):
        from tkacconti import lingua
        k, v = card()
        v.addLayout(titolo_card("Lingua", "sito"))
        attuale = lingua.scelta(self.ctx.impostazioni)
        nomi = dict((("auto", "Automatica (come il sistema)"),) + lingua.LINGUE)
        v.addWidget(testo("Lingua dei menu, dei messaggi e dei riepiloghi in chat. Cambia alla prossima apertura.",
                          a_capo=True))
        b = pulsante(nomi[attuale], self._scegli_lingua, "sito", "")
        v.addWidget(b)
        return k

    def _scegli_lingua(self):
        from tkacconti import lingua
        imp = self.ctx.impostazioni
        attuale = lingua.scelta(imp)
        voci = [("auto", "impostazioni", T("Automatica (come il sistema)"))] + [(c, "sito", n) for c, n in lingua.LINGUE]
        c = scegli(self.ctx.finestra, T("Lingua"), voci, attuale)
        if c is None or c == attuale:
            return
        lingua.scegli(c, imp)
        self.sporca = True
        self.aggiorna()
        # il messaggio nella lingua appena scelta, così lo capisce chi l'ha scelta
        avviso(self.ctx.finestra, lingua.in_lingua("La lingua cambia alla prossima apertura di tk-acconti.",
                                                   lingua.effettiva(c)), tipo="ok")

    def _card_backup(self):
        k, v = card()
        v.addLayout(titolo_card("Backup dei dati", "salva"))
        v.addWidget(testo("Esporta un file JSON con tutti i dati. L'importazione sostituisce i dati di questo computer "
                          "(legge anche i backup del vecchio plugin per WordPress e dell'app per telefono).",
                          a_capo=True))
        b = QHBoxLayout()
        b.setSpacing(8)
        b.addWidget(pulsante("Esporta", self._esporta, "carica", "accento", "#ffffff"), 1)
        b.addWidget(pulsante("Importa", self._importa, "scarica", ""), 1)
        v.addLayout(b)
        return k

    def _cartella(self):
        from tkacconti.util import cartella_documenti_utente
        c = self.ctx.impostazioni.value("cartella_backup", "") or ""
        return c if c and os.path.isdir(c) else cartella_documenti_utente()

    def _esporta(self):
        percorso, _ = QFileDialog.getSaveFileName(self.ctx.finestra, "Esporta il backup",
                                                  os.path.join(self._cartella(), "tk-acconti-backup.json"),
                                                  "File JSON (*.json)")
        if not percorso:
            return
        self.ctx.impostazioni.setValue("cartella_backup", os.path.dirname(percorso))
        try:
            with open(percorso, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(self.ctx.archivio.esporta_backup())
            self.ctx.avvisa(f"Backup esportato: {os.path.basename(percorso)}")
        except OSError as e:
            self.ctx.scrivi_log(f"esportazione: {e!r}")
            avviso(self.ctx.finestra, "Non sono riuscito a salvare il file: scegli un'altra cartella.", "Non riuscito",
                   "errore")

    def _importa(self):
        percorso, _ = QFileDialog.getOpenFileName(self.ctx.finestra, "Importa un backup", self._cartella(),
                                                  "File JSON (*.json);;Tutti i file (*)")
        if not percorso:
            return
        self.ctx.impostazioni.setValue("cartella_backup", os.path.dirname(percorso))
        if not conferma(self.ctx.finestra, "Importare il backup?",
                        f"Tutti i dati di questo computer verranno sostituiti con quelli del file "
                        f"«{os.path.basename(percorso)}», anche sugli altri dispositivi collegati a Google Drive."
                        if self.ctx.impostazioni.drive else
                        f"Tutti i dati di questo computer verranno sostituiti con quelli del file "
                        f"«{os.path.basename(percorso)}».", si="Importa"):
            return
        from tkacconti.archivio import Avviso
        try:
            with open(percorso, "rb") as fh:
                n = self.ctx.archivio.importa_backup(fh.read().decode("utf-8", errors="replace"))
        except Avviso as e:
            avviso(self.ctx.finestra, f"Importazione non riuscita: {e}.", "Non riuscito", "errore")
            return
        except Exception as e:  # noqa: BLE001
            self.ctx.scrivi_log(f"importazione: {e!r}")
            avviso(self.ctx.finestra, "Importazione non riuscita: il file non si legge.", "Non riuscito", "errore")
            return
        self.ctx.avvisa(f"Importati {n} clienti")

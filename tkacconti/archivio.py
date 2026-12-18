"""Archivio di tk-acconti (archivio.dart + database.dart dell'app): stesso database del telefono (tk_acconti.db,
schema 4), tutto in memoria (sono pochi dati), uid stabili, tracce delle eliminazioni, segnalatori copiati nei
progetti. Con Google Drive il documento di ogni dispositivo si unisce agli altri (sincro.py) e il risultato si
applica qui con applica(): ogni modifica a documento()/applica() va fatta anche nell'app."""
import json
import sqlite3
import threading

from tkacconti.formati import adesso, da_iso, data_iso, nuovo_uid
from tkacconti.modelli import (Acconto, Cliente, ClienteCompleto, Progetto, ProgettoConAcconti, Segnalatore,
                               SegnalatoreConProgetti)
from tkacconti.lingua import T

NOME_DATABASE = "tk_acconti.db"
VERSIONE_DATABASE = 4

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS clienti (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, uid TEXT NOT NULL DEFAULT '', "
    "nome TEXT NOT NULL, nomeWA TEXT NOT NULL, telefono TEXT NOT NULL, email TEXT NOT NULL, note TEXT NOT NULL, "
    "daSaldare INTEGER NOT NULL, createdAt INTEGER NOT NULL, updatedAt INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS progetti (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, uid TEXT NOT NULL DEFAULT '', "
    "clienteId INTEGER NOT NULL, nome TEXT NOT NULL, url TEXT NOT NULL, totale REAL NOT NULL, "
    "dataInizio INTEGER NOT NULL, dataFine INTEGER NOT NULL, note TEXT NOT NULL, "
    "presentatore TEXT NOT NULL DEFAULT '', presentatoreTel TEXT NOT NULL DEFAULT '', "
    "provvigione REAL NOT NULL DEFAULT 0, provvigionePagata INTEGER NOT NULL DEFAULT 0, "
    "segnalatoreId INTEGER NOT NULL DEFAULT 0, lavoroFinito INTEGER NOT NULL DEFAULT 0, "
    "provvigionePagataIl INTEGER NOT NULL DEFAULT 0, createdAt INTEGER NOT NULL, updatedAt INTEGER NOT NULL DEFAULT 0, "
    "FOREIGN KEY(clienteId) REFERENCES clienti(id) ON UPDATE NO ACTION ON DELETE CASCADE)",
    "CREATE INDEX IF NOT EXISTS index_progetti_clienteId ON progetti (clienteId)",
    "CREATE TABLE IF NOT EXISTS acconti (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, uid TEXT NOT NULL DEFAULT '', "
    "progettoId INTEGER NOT NULL, importo REAL NOT NULL, data INTEGER NOT NULL, note TEXT NOT NULL, "
    "createdAt INTEGER NOT NULL, updatedAt INTEGER NOT NULL DEFAULT 0, "
    "FOREIGN KEY(progettoId) REFERENCES progetti(id) ON UPDATE NO ACTION ON DELETE CASCADE)",
    "CREATE INDEX IF NOT EXISTS index_acconti_progettoId ON acconti (progettoId)",
    "CREATE TABLE IF NOT EXISTS segnalatori (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, uid TEXT NOT NULL DEFAULT '', "
    "nome TEXT NOT NULL, telefono TEXT NOT NULL, note TEXT NOT NULL, createdAt INTEGER NOT NULL, updatedAt INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS eliminati (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, "
    "tipo TEXT NOT NULL, uid TEXT NOT NULL, at INTEGER NOT NULL)",
]


class Avviso(Exception):
    """Errore con una frase da mostrare così com'è (come i `throw '...'` dell'app)."""


def apri_database(percorso):
    db = sqlite3.connect(percorso, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    # come Room: le eliminazioni a cascata (cliente → progetti → acconti) le fa SQLite
    db.execute("PRAGMA foreign_keys = ON")
    if db.execute("PRAGMA user_version").fetchone()[0] == 0:
        for s in SCHEMA:
            db.execute(s)
        db.execute(f"PRAGMA user_version = {VERSIONE_DATABASE}")
    return db


def _s(v):
    """'$v' dell'app: null → '', il resto come testo."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v == int(v) and abs(v) < 1e21:
        return f"{int(v)}.0"
    return str(v)


def _num(v):
    if isinstance(v, bool):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    try:
        r = float(_s(v).strip())
        return r if r == r else 0.0
    except ValueError:
        return 0.0


def _int(v):
    if isinstance(v, bool):
        return 0
    if isinstance(v, (int, float)):
        return int(v)
    t = _s(v).strip()
    try:
        return int(t)
    except ValueError:
        return 0


def _bool(v):
    """v == true || v == 1 || v == 'true' dell'app (anche 1.0, come in Dart)."""
    return v is True or (isinstance(v, (int, float)) and not isinstance(v, bool) and v == 1) or v == "true"


def _lista(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


class Archivio:
    def __init__(self, db):
        self.db = db
        self.blocco = threading.RLock()
        self.clienti = []
        self.segnalatori = []
        self.pronto = False
        self.giro = 0  # versione dei dati: cambia a ogni modifica
        self.on_modifica = None  # programma la sincronizzazione con Google Drive
        self._ascoltatori = []

    # ── avvisi alle schermate ──
    def ascolta(self, f):
        self._ascoltatori.append(f)

    def _avvisa(self):
        for f in list(self._ascoltatori):
            try:
                f()
            except Exception:  # noqa: BLE001
                pass

    def _query(self, sql, args=()):
        with self.blocco:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def _transazione(self, f):
        with self.blocco:
            self.db.execute("BEGIN")
            try:
                r = f(self.db)
                self.db.execute("COMMIT")
                return r
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    @staticmethod
    def _inserisci(db, tabella, m):
        colonne = ", ".join(m.keys())
        segni = ", ".join("?" for _ in m)
        return db.execute(f"INSERT INTO {tabella} ({colonne}) VALUES ({segni})", list(m.values())).lastrowid

    @staticmethod
    def _aggiorna(db, tabella, m, id_):
        imposta = ", ".join(f"{k} = ?" for k in m)
        db.execute(f"UPDATE {tabella} SET {imposta} WHERE id = ?", list(m.values()) + [id_])

    @staticmethod
    def _righe(db, sql, args=()):
        return [dict(r) for r in db.execute(sql, args).fetchall()]

    # ───────────────────────── lettura ─────────────────────────
    def ricarica(self):
        with self.blocco:
            acc_per_progetto = {}
            for r in self._query("SELECT * FROM acconti"):
                a = Acconto.da_riga(r)
                acc_per_progetto.setdefault(a.progettoId, []).append(a)
            progetti = [Progetto.da_riga(r) for r in self._query("SELECT * FROM progetti")]
            pca = {p.id: ProgettoConAcconti(p, acc_per_progetto.get(p.id, [])) for p in progetti}
            per_cliente, per_segnalatore = {}, {}
            for p in progetti:
                per_cliente.setdefault(p.clienteId, []).append(pca[p.id])
                if p.segnalatoreId > 0:
                    per_segnalatore.setdefault(p.segnalatoreId, []).append(pca[p.id])
            clienti = []
            for r in self._query("SELECT * FROM clienti"):
                c = Cliente.da_riga(r)
                ps = sorted(per_cliente.get(c.id, []), key=lambda x: x.progetto.id)
                clienti.append(ClienteCompleto(c, ps))
            self.clienti = sorted(clienti, key=lambda x: x.cliente.nome.lower())
            segn = [SegnalatoreConProgetti(s, per_segnalatore.get(s.id, []))
                    for s in (Segnalatore.da_riga(r) for r in self._query("SELECT * FROM segnalatori"))]
            self.segnalatori = sorted(segn, key=lambda x: x.segnalatore.nome.lower())
            self.pronto = True
            self.giro += 1
        self._avvisa()

    def cliente(self, id_):
        return next((c for c in self.clienti if c.cliente.id == id_), None)

    def progetto(self, id_):
        return next((p for c in self.clienti for p in c.progetti if p.progetto.id == id_), None)

    def segnalatore(self, id_):
        return next((s for s in self.segnalatori if s.segnalatore.id == id_), None)

    def cliente_di(self, progetto_id):
        return next((c for c in self.clienti for p in c.progetti if p.progetto.id == progetto_id), None)

    # ───────────────────────── scrittura ─────────────────────────
    def _fatto(self):
        self.ricarica()
        if self.on_modifica:
            self.on_modifica()

    @staticmethod
    def _traccia(db, tipo, uid):
        if uid.strip():
            db.execute("INSERT INTO eliminati (tipo, uid, at) VALUES (?, ?, ?)", (tipo, uid, adesso()))

    def _salva(self, tabella, x):
        ts = adesso()
        if not x.uid:
            x = x.copia(uid=nuovo_uid())

        def lavoro(db):
            if x.id == 0:
                return self._inserisci(db, tabella, x.copia(createdAt=ts, updatedAt=ts).riga())
            self._aggiorna(db, tabella, x.copia(updatedAt=ts).riga(), x.id)
            return x.id

        id_ = self._transazione(lavoro)
        self._fatto()
        return id_

    def salva_cliente(self, c):
        return self._salva("clienti", c)

    def cambia_da_saldare(self, c):
        self._transazione(lambda db: self._aggiorna(db, "clienti", {"daSaldare": 0 if c.daSaldare else 1,
                                                                    "updatedAt": adesso()}, c.id))
        self._fatto()

    def elimina_cliente(self, c):
        """Elimina il cliente con progetti e acconti (cascata del database) e ne lascia la traccia."""
        def lavoro(db):
            db.execute("DELETE FROM clienti WHERE id = ?", (c.id,))
            self._traccia(db, "cliente", c.uid)
        self._transazione(lavoro)
        self._fatto()

    def salva_progetto(self, progetto):
        ts = adesso()

        def lavoro(db):
            # nome e telefono del segnalatore copiati nel progetto (compatibilità col JSON del plugin)
            s = None
            if progetto.segnalatoreId > 0:
                r = self._righe(db, "SELECT * FROM segnalatori WHERE id = ?", (progetto.segnalatoreId,))
                if r:
                    s = Segnalatore.da_riga(r[0])
            p = progetto.copia(segnalatoreId=s.id if s else 0, presentatore=s.nome if s else "",
                               presentatoreTel=s.telefono if s else "")
            if not p.uid:
                p = p.copia(uid=nuovo_uid())
            if p.id == 0:
                return self._inserisci(db, "progetti", p.copia(createdAt=ts, updatedAt=ts).riga())
            self._aggiorna(db, "progetti", p.copia(updatedAt=ts).riga(), p.id)
            return p.id

        id_ = self._transazione(lavoro)
        self._fatto()
        return id_

    def cambia_provvigione_pagata(self, p):
        pagata = not p.provvigionePagata
        self._transazione(lambda db: self._aggiorna(db, "progetti", {
            "provvigionePagata": 1 if pagata else 0, "provvigionePagataIl": adesso() if pagata else 0,
            "updatedAt": adesso()}, p.id))
        self._fatto()

    def cambia_lavoro_finito(self, p):
        self._transazione(lambda db: self._aggiorna(db, "progetti", {"lavoroFinito": 0 if p.lavoroFinito else 1,
                                                                     "updatedAt": adesso()}, p.id))
        self._fatto()

    def elimina_progetto(self, p):
        def lavoro(db):
            db.execute("DELETE FROM progetti WHERE id = ?", (p.id,))
            self._traccia(db, "sito", p.uid)
        self._transazione(lavoro)
        self._fatto()

    def salva_segnalatore(self, segnalatore):
        ts = adesso()
        s = segnalatore if segnalatore.uid else segnalatore.copia(uid=nuovo_uid())

        def lavoro(db):
            if s.id == 0:
                return self._inserisci(db, "segnalatori", s.copia(createdAt=ts, updatedAt=ts).riga())
            self._aggiorna(db, "segnalatori", s.copia(updatedAt=ts).riga(), s.id)
            # tiene allineati nome e telefono copiati nei suoi progetti
            db.execute("UPDATE progetti SET presentatore = ?, presentatoreTel = ? WHERE segnalatoreId = ?",
                       (s.nome, s.telefono, s.id))
            return s.id

        id_ = self._transazione(lavoro)
        self._fatto()
        return id_

    def elimina_segnalatore(self, s):
        """Elimina il segnalatore: i progetti restano, senza segnalatore."""
        def lavoro(db):
            db.execute("UPDATE progetti SET segnalatoreId = 0, presentatore = '', presentatoreTel = '', updatedAt = ? "
                       "WHERE segnalatoreId = ?", (adesso(), s.id))
            db.execute("DELETE FROM segnalatori WHERE id = ?", (s.id,))
            self._traccia(db, "segnalatore", s.uid)
        self._transazione(lavoro)
        self._fatto()

    def salva_acconto(self, a):
        return self._salva("acconti", a)

    def elimina_acconto(self, a):
        def lavoro(db):
            db.execute("DELETE FROM acconti WHERE id = ?", (a.id,))
            self._traccia(db, "acconto", a.uid)
        self._transazione(lavoro)
        self._fatto()

    # ───────────────────────── backup JSON (compatibile col plugin) ─────────────────────────
    def esporta_backup(self):
        """{ "clienti": [ {id, nome, nomeWA, telefono, email, note, daSaldare, siti: [ {…, acconti: [...]}]}],
        "segnalatori": [ {nome, telefono, note} ] } — date ISO, id come stringhe (esportaBackup dell'app)."""
        out = {
            "clienti": [{
                "id": str(cc.cliente.id), "nome": cc.cliente.nome, "nomeWA": cc.cliente.nomeWA,
                "telefono": cc.cliente.telefono, "email": cc.cliente.email, "note": cc.cliente.note,
                "daSaldare": cc.cliente.daSaldare,
                "siti": [{
                    "id": str(pc.progetto.id), "nome": pc.progetto.nome, "url": pc.progetto.url,
                    "totale": pc.progetto.totale, "dataInizio": data_iso(pc.progetto.dataInizio),
                    "dataFine": data_iso(pc.progetto.dataFine), "note": pc.progetto.note,
                    "presentatore": pc.progetto.presentatore, "presentatoreTel": pc.progetto.presentatoreTel,
                    "provvigione": pc.progetto.provvigione, "provvigionePagata": pc.progetto.provvigionePagata,
                    "lavoroFinito": pc.progetto.lavoroFinito,
                    "provvigionePagataIl": data_iso(pc.progetto.provvigionePagataIl),
                    "acconti": [{"id": str(a.id), "importo": a.importo, "data": data_iso(a.data), "note": a.note}
                                for a in pc.acconti],
                } for pc in cc.progetti],
            } for cc in self.clienti],
            "segnalatori": [{"nome": s.segnalatore.nome, "telefono": s.segnalatore.telefono,
                             "note": s.segnalatore.note} for s in self.segnalatori],
        }
        return json.dumps(out, ensure_ascii=False, indent=2)

    def importa_backup(self, testo):
        """Sostituisce TUTTI i dati con quelli del backup. I segnalatori vengono dall'elenco del backup e, per i JSON
        del plugin che non lo hanno, dai nomi «presentatore» (stesso nome = stessa scheda). Restituisce il numero di
        clienti importati. Lancia Avviso se il file non è un backup valido."""
        try:
            radice = json.loads(testo)
        except (ValueError, TypeError):
            radice = None
        if not isinstance(radice, dict) or not isinstance(radice.get("clienti"), list):
            raise Avviso(T("Il file non è un backup di Acconti"))
        clienti_j = _lista(radice["clienti"])
        segn_j = _lista(radice.get("segnalatori"))

        def lavoro(db):
            db.execute("DELETE FROM clienti")  # progetti e acconti vanno via a cascata
            db.execute("DELETE FROM segnalatori")
            ts = adesso()
            per_nome = {}
            for j in segn_j:
                nome = _s(j.get("nome")).strip()
                chiave = nome.lower()
                if not chiave or chiave in per_nome:
                    continue
                nuovo = Segnalatore(uid=nuovo_uid(), nome=nome, telefono=_s(j.get("telefono")).strip(),
                                    note=_s(j.get("note")), createdAt=ts, updatedAt=ts)
                per_nome[chiave] = nuovo.copia(id=self._inserisci(db, "segnalatori", nuovo.riga()))
            for jc in clienti_j:
                c = Cliente(uid=nuovo_uid(), nome=_s(jc.get("nome")), nomeWA=_s(jc.get("nomeWA")),
                            telefono=_s(jc.get("telefono")), email=_s(jc.get("email")), note=_s(jc.get("note")),
                            daSaldare=_bool(jc.get("daSaldare")))
                cid = self._inserisci(db, "clienti", c.riga())
                for js in _lista(jc.get("siti")):
                    pres = _s(js.get("presentatore")).strip()
                    pres_tel = _s(js.get("presentatoreTel")).strip()
                    seg = None
                    if pres:
                        seg = per_nome.get(pres.lower())
                        if seg is None:
                            nuovo = Segnalatore(uid=nuovo_uid(), nome=pres, telefono=pres_tel, createdAt=ts,
                                                updatedAt=ts)
                            seg = nuovo.copia(id=self._inserisci(db, "segnalatori", nuovo.riga()))
                            per_nome[pres.lower()] = seg
                    p = Progetto(
                        uid=nuovo_uid(), clienteId=cid, nome=_s(js.get("nome")), url=_s(js.get("url")),
                        totale=_num(js.get("totale")), dataInizio=da_iso(_s(js.get("dataInizio"))),
                        dataFine=da_iso(_s(js.get("dataFine"))), note=_s(js.get("note")),
                        presentatore=seg.nome if seg else "",
                        presentatoreTel="" if seg is None else (seg.telefono or pres_tel),
                        provvigione=_num(js.get("provvigione")), provvigionePagata=_bool(js.get("provvigionePagata")),
                        segnalatoreId=seg.id if seg else 0, lavoroFinito=_bool(js.get("lavoroFinito")),
                        provvigionePagataIl=da_iso(_s(js.get("provvigionePagataIl"))))
                    pid = self._inserisci(db, "progetti", p.riga())
                    for ja in _lista(js.get("acconti")):
                        data = da_iso(_s(ja.get("data")))
                        self._inserisci(db, "acconti", Acconto(
                            uid=nuovo_uid(), progettoId=pid, importo=_num(ja.get("importo")),
                            data=data if data > 0 else adesso(), note=_s(ja.get("note"))).riga())

        self._transazione(lavoro)
        self._fatto()
        return len(clienti_j)

    # ───────────────────────── sincronizzazione con Google Drive ─────────────────────────
    def tracce(self):
        """Le tracce delle eliminazioni (una per scheda, la più recente)."""
        out = {}
        for e in self._query("SELECT * FROM eliminati"):
            k = f"{e['tipo']}:{e['uid']}"
            at = int(e["at"] or 0)
            if at > (out[k]["at"] if k in out else -1):
                out[k] = {"tipo": e["tipo"], "id": e["uid"], "at": at}
        return list(out.values())

    def documento(self, eliminati):
        """I dati di questo dispositivo: { clienti (con «siti» e «acconti»), segnalatori, eliminati } con uid e
        updatedAt. Stesso formato che usava il sito, così i backup e i dati di prima restano leggibili."""
        uid_segnalatore = {s.segnalatore.id: s.segnalatore.uid for s in self.segnalatori}
        return {
            "clienti": [{
                "id": cc.cliente.uid, "nome": cc.cliente.nome, "nomeWA": cc.cliente.nomeWA,
                "telefono": cc.cliente.telefono, "email": cc.cliente.email, "note": cc.cliente.note,
                "daSaldare": cc.cliente.daSaldare, "updatedAt": cc.cliente.updatedAt,
                "siti": [{
                    "id": pc.progetto.uid, "nome": pc.progetto.nome, "url": pc.progetto.url,
                    "totale": float(pc.progetto.totale), "dataInizio": data_iso(pc.progetto.dataInizio),
                    "dataFine": data_iso(pc.progetto.dataFine), "note": pc.progetto.note,
                    "segnalatoreId": uid_segnalatore.get(pc.progetto.segnalatoreId, ""),
                    "presentatore": pc.progetto.presentatore, "presentatoreTel": pc.progetto.presentatoreTel,
                    "provvigione": float(pc.progetto.provvigione), "provvigionePagata": pc.progetto.provvigionePagata,
                    "lavoroFinito": pc.progetto.lavoroFinito,
                    "provvigionePagataIl": data_iso(pc.progetto.provvigionePagataIl),
                    "updatedAt": pc.progetto.updatedAt,
                    "acconti": [{"id": a.uid, "importo": float(a.importo), "data": data_iso(a.data), "note": a.note,
                                 "updatedAt": a.updatedAt} for a in pc.acconti],
                } for pc in cc.progetti],
            } for cc in sorted(self.clienti, key=lambda x: x.cliente.uid)],
            "segnalatori": [{"id": s.segnalatore.uid, "nome": s.segnalatore.nome, "telefono": s.segnalatore.telefono,
                             "note": s.segnalatore.note, "updatedAt": s.segnalatore.updatedAt}
                            for s in self.segnalatori],
            "eliminati": eliminati,
        }

    def applica(self, d, inizio):
        """Applica il documento unito di tutti i dispositivi. inizio = quando è partita la sincronizzazione: ciò che
        qui è stato modificato o eliminato DOPO non viene toccato (partirà al giro dopo). Restituisce True se è
        rimasto qualcosa da rimandare."""
        clienti_r = _lista(d.get("clienti"))
        segn_r = _lista(d.get("segnalatori"))
        stato = {"rimanda": False}
        ora = adesso()

        def lavoro(db):
            tracce = {}
            for e in self._righe(db, "SELECT * FROM eliminati"):
                k = f"{e['tipo']}:{e['uid']}"
                at = _int(e["at"])
                if at > tracce.get(k, 0):
                    tracce[k] = at

            def eliminato_dopo(tipo, uid):
                return tracce.get(f"{tipo}:{uid}", 0) > inizio

            # segnalatori
            def seg_locali():
                return {_s(r["uid"]): Segnalatore.da_riga(r) for r in self._righe(db, "SELECT * FROM segnalatori")}

            loc_seg = seg_locali()
            for js in segn_r:
                uid = _s(js.get("id"))
                if not uid.strip():
                    continue
                if eliminato_dopo("segnalatore", uid):
                    stato["rimanda"] = True
                    continue
                l = loc_seg.get(uid)
                up = _int(js.get("updatedAt"))
                if l is None:
                    self._inserisci(db, "segnalatori", Segnalatore(
                        uid=uid, nome=_s(js.get("nome")), telefono=_s(js.get("telefono")), note=_s(js.get("note")),
                        createdAt=ora, updatedAt=up).riga())
                elif up >= l.updatedAt:
                    self._aggiorna(db, "segnalatori", {"nome": _s(js.get("nome")), "telefono": _s(js.get("telefono")),
                                                       "note": _s(js.get("note")), "updatedAt": up}, l.id)
                else:
                    stato["rimanda"] = True
            uid_seg_remoti = {_s(js.get("id")) for js in segn_r}
            for l in loc_seg.values():
                if l.uid not in uid_seg_remoti and l.updatedAt <= inizio:
                    db.execute("DELETE FROM segnalatori WHERE id = ?", (l.id,))
            loc_seg = seg_locali()

            # clienti
            loc_clienti = {_s(r["uid"]): Cliente.da_riga(r) for r in self._righe(db, "SELECT * FROM clienti")}
            id_cliente = {}
            for jc in clienti_r:
                uid = _s(jc.get("id"))
                if not uid.strip():
                    continue
                if eliminato_dopo("cliente", uid):
                    stato["rimanda"] = True
                    continue
                l = loc_clienti.get(uid)
                up = _int(jc.get("updatedAt"))
                valori = {"nome": _s(jc.get("nome")), "nomeWA": _s(jc.get("nomeWA")),
                          "telefono": _s(jc.get("telefono")), "email": _s(jc.get("email")),
                          "note": _s(jc.get("note")), "daSaldare": 1 if _bool(jc.get("daSaldare")) else 0,
                          "updatedAt": up}
                if l is None:
                    id_cliente[uid] = self._inserisci(db, "clienti", {**valori, "uid": uid, "createdAt": ora})
                elif up >= l.updatedAt:
                    self._aggiorna(db, "clienti", valori, l.id)
                    id_cliente[uid] = l.id
                else:
                    stato["rimanda"] = True
                    id_cliente[uid] = l.id

            # progetti (nel documento si chiamano «siti», come nel plugin di una volta)
            loc_progetti = {_s(r["uid"]): Progetto.da_riga(r) for r in self._righe(db, "SELECT * FROM progetti")}
            id_progetto = {}
            for jc in clienti_r:
                cliente_id = id_cliente.get(_s(jc.get("id")))
                if cliente_id is None:
                    continue
                for js in _lista(jc.get("siti")):
                    uid = _s(js.get("id"))
                    if not uid.strip():
                        continue
                    if eliminato_dopo("sito", uid):
                        stato["rimanda"] = True
                        continue
                    seg = loc_seg.get(_s(js.get("segnalatoreId")))
                    up = _int(js.get("updatedAt"))
                    valori = {
                        "clienteId": cliente_id, "nome": _s(js.get("nome")), "url": _s(js.get("url")),
                        "totale": _num(js.get("totale")), "dataInizio": da_iso(_s(js.get("dataInizio"))),
                        "dataFine": da_iso(_s(js.get("dataFine"))), "note": _s(js.get("note")),
                        "presentatore": seg.nome if seg else "", "presentatoreTel": seg.telefono if seg else "",
                        "provvigione": _num(js.get("provvigione")),
                        "provvigionePagata": 1 if _bool(js.get("provvigionePagata")) else 0,
                        "segnalatoreId": seg.id if seg else 0,
                        "lavoroFinito": 1 if _bool(js.get("lavoroFinito")) else 0,
                        "provvigionePagataIl": da_iso(_s(js.get("provvigionePagataIl"))), "updatedAt": up,
                    }
                    l = loc_progetti.get(uid)
                    if l is None:
                        id_progetto[uid] = self._inserisci(db, "progetti", {**valori, "uid": uid, "createdAt": ora})
                    elif up >= l.updatedAt:
                        self._aggiorna(db, "progetti", valori, l.id)
                        id_progetto[uid] = l.id
                    else:
                        stato["rimanda"] = True
                        id_progetto[uid] = l.id

            # acconti
            loc_acconti = {_s(r["uid"]): Acconto.da_riga(r) for r in self._righe(db, "SELECT * FROM acconti")}
            uid_acconti_remoti = set()
            for jc in clienti_r:
                for js in _lista(jc.get("siti")):
                    progetto_id = id_progetto.get(_s(js.get("id")))
                    for ja in _lista(js.get("acconti")):
                        uid_acconti_remoti.add(_s(ja.get("id")))
                        if progetto_id is None:
                            continue
                        uid = _s(ja.get("id"))
                        if not uid.strip():
                            continue
                        if eliminato_dopo("acconto", uid):
                            stato["rimanda"] = True
                            continue
                        up = _int(ja.get("updatedAt"))
                        valori = {"progettoId": progetto_id, "importo": _num(ja.get("importo")),
                                  "data": da_iso(_s(ja.get("data"))), "note": _s(ja.get("note")), "updatedAt": up}
                        l = loc_acconti.get(uid)
                        if l is None:
                            self._inserisci(db, "acconti", {**valori, "uid": uid, "createdAt": ora})
                        elif up >= l.updatedAt:
                            self._aggiorna(db, "acconti", valori, l.id)
                        else:
                            stato["rimanda"] = True

            # record che nell'unione non ci sono più (eliminati altrove) e che qui non sono stati toccati dopo l'invio
            for r in self._righe(db, "SELECT * FROM acconti"):
                a = Acconto.da_riga(r)
                if a.uid not in uid_acconti_remoti and a.updatedAt <= inizio:
                    db.execute("DELETE FROM acconti WHERE id = ?", (a.id,))
            uid_siti_remoti = {_s(js.get("id")) for jc in clienti_r for js in _lista(jc.get("siti"))}
            for r in self._righe(db, "SELECT * FROM progetti"):
                p = Progetto.da_riga(r)
                if p.uid not in uid_siti_remoti and p.updatedAt <= inizio:
                    db.execute("DELETE FROM progetti WHERE id = ?", (p.id,))
            uid_clienti_remoti = {_s(jc.get("id")) for jc in clienti_r}
            for r in self._righe(db, "SELECT * FROM clienti"):
                c = Cliente.da_riga(r)
                if c.uid not in uid_clienti_remoti and c.updatedAt <= inizio:
                    db.execute("DELETE FROM clienti WHERE id = ?", (c.id,))

            # progetti che puntano a un segnalatore che non c'è più
            db.execute("UPDATE progetti SET segnalatoreId = 0, presentatore = '', presentatoreTel = '' "
                       "WHERE segnalatoreId <> 0 AND segnalatoreId NOT IN (SELECT id FROM segnalatori)")
            # le tracce sono quelle unite di tutti i dispositivi, più quelle nate qui durante il giro
            db.execute("DELETE FROM eliminati WHERE at <= ?", (inizio,))
            for e in _lista(d.get("eliminati")):
                if not _s(e.get("id")).strip():
                    continue
                db.execute("INSERT INTO eliminati (tipo, uid, at) VALUES (?, ?, ?)",
                           (_s(e.get("tipo")), _s(e.get("id")), _int(e.get("at"))))

        self._transazione(lavoro)
        self.ricarica()
        return stato["rimanda"]

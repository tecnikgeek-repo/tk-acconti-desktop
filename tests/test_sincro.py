"""Prove della sincronizzazione con Google Drive su uno spazio finto: gli stessi casi di test/drive_test.dart
dell'app per telefono, più il campione scritto dal codice Dart dell'app (tests/campioni/campione-dart.json), che il
computer deve rifare identico: unione, applicazione, file scritto e sua impronta.
Uso: python tests/test_sincro.py (senza rete, senza finestre)."""
import json
import time
from datetime import datetime, timedelta, timezone

from _comune import CAMPIONI, CARTELLA, esempio, fine, nuovo, prova, uguale, vicino

from tkacconti.formati import adesso
from tkacconti.modelli import Acconto, Cliente
from tkacconti.sincro import PREFISSO, FileNuvola, Frase, SincroAcconti, _dart_json, unisci_documenti


class NuvolaFinta:
    def __init__(self):
        self.file = {}
        self.orologio = datetime(2026, 12, 10, tzinfo=timezone.utc)

    def elenco(self):
        return [FileNuvola(k, k, v[1]) for k, v in self.file.items()]

    def leggi_testo(self, f):
        return self.file[f.id][0]

    def carica(self, nome, percorso, esistente=None):
        self.orologio += timedelta(seconds=1)
        with open(percorso, encoding="utf-8") as fh:
            self.file[nome] = (fh.read(), self.orologio)

    def elimina(self, f):
        self.file.pop(f.id, None)


class SoloAcconti(NuvolaFinta):
    """Come il Drive vero: l'elenco mostra solo i file «acconti-dati-»."""

    def __init__(self, d):
        self.d = d

    def elenco(self):
        return [f for f in self.d.elenco() if f.nome.startswith(PREFISSO)]

    def elimina(self, f):
        self.d.elimina(f)


class Memoria:
    def __init__(self):
        self.drive_letti, self.drive_impronta = {}, ""

    def salva_drive_letti(self, letti, impronta):
        self.drive_letti, self.drive_impronta = letti, impronta


class Telefono:
    def __init__(self, d, nome):
        self.a, self.d, self.nome, self.mem = nuovo(), d, nome, Memoria()

    def sincronizza(self):
        return SincroAcconti(self.a, self.mem, self.d, self.nome, CARTELLA).esegui()


def pausa():
    time.sleep(0.005)


@prova
def un_dispositivo_nuovo_riceve_tutto_poi_le_modifiche_vanno_e_vengono():
    d = NuvolaFinta()
    t1, t2 = Telefono(d, "uno"), Telefono(d, "due")
    t1.a.applica(esempio(), adesso())
    t1.sincronizza()
    uguale(list(d.file), [f"{PREFISSO}uno.json"])
    f = json.loads(d.file[f"{PREFISSO}uno.json"][0])
    uguale((f["app"], f["formato"]), ("tk-acconti", 1))
    t2.sincronizza()
    uguale(t2.a.clienti[0].cliente.nome, "Mario Rossi")
    uguale(t2.a.clienti[0].incassato, 1500.5)
    uguale(t2.a.segnalatori[0].segnalatore.nome, "Luca Bianchi")
    uguale(t2.a.clienti[0].progetti[0].progetto.presentatore, "Luca Bianchi")
    pausa()
    t2.a.salva_cliente(t2.a.clienti[0].cliente.copia(nome="Mario Rossi Srl"))
    p1 = t1.a.clienti[0].progetti[0].progetto
    t1.a.salva_acconto(Acconto(progettoId=p1.id, importo=200, data=adesso(), note="saldo"))
    t2.sincronizza()
    t1.sincronizza()
    t2.sincronizza()
    for t in (t1, t2):
        uguale(t.a.clienti[0].cliente.nome, "Mario Rossi Srl", t.nome)
        vicino(t.a.clienti[0].incassato, 1700.5, t.nome)


@prova
def una_cancellazione_non_ricompare():
    d = NuvolaFinta()
    t1, t2 = Telefono(d, "uno"), Telefono(d, "due")
    t1.a.applica(esempio(), adesso())
    t1.sincronizza()
    t2.sincronizza()
    pausa()
    t1.a.elimina_acconto(t1.a.clienti[0].progetti[0].acconti[0])
    t1.sincronizza()
    t2.sincronizza()  # t2 aveva ancora l'acconto
    t1.sincronizza()
    for t in (t1, t2):
        uguale(len(t.a.clienti[0].progetti[0].acconti), 1, t.nome)
    for n in ("uno", "due"):
        dati = json.loads(d.file[f"{PREFISSO}{n}.json"][0])["dati"]
        uguale(len(dati["eliminati"]), 1, n)
    pausa()
    t2.a.elimina_cliente(t2.a.clienti[0].cliente)
    t2.sincronizza()
    t1.sincronizza()
    uguale(t1.a.clienti, [])
    uguale(t1.a._query("SELECT * FROM acconti"), [])


@prova
def modifica_dopo_la_cancellazione_vale_la_piu_recente():
    d = NuvolaFinta()
    t1, t2 = Telefono(d, "uno"), Telefono(d, "due")
    t1.a.applica(esempio(), adesso())
    t1.sincronizza()
    t2.sincronizza()
    pausa()
    t1.a.elimina_segnalatore(t1.a.segnalatori[0].segnalatore)
    pausa()
    t2.a.salva_segnalatore(t2.a.segnalatori[0].segnalatore.copia(telefono="3470000000"))
    t1.sincronizza()
    t2.sincronizza()
    t1.sincronizza()
    for t in (t1, t2):
        uguale(t.a.segnalatori[0].segnalatore.telefono, "3470000000", t.nome)


@prova
def primo_allineamento_stessi_clienti_diventano_uno():
    d = NuvolaFinta()
    t1, t2 = Telefono(d, "uno"), Telefono(d, "due")
    backup = nuovo()
    backup.applica(esempio(), adesso())
    pausa()
    testo = backup.esporta_backup()
    t1.a.importa_backup(testo)
    t2.a.importa_backup(testo)
    p2 = t2.a.clienti[0].progetti[0].progetto
    t2.a.salva_acconto(Acconto(progettoId=p2.id, importo=50, data=adesso(), note=""))
    uguale(t1.a.clienti[0].cliente.uid != t2.a.clienti[0].cliente.uid, True)
    t1.sincronizza()
    t2.sincronizza()
    t1.sincronizza()
    for t in (t1, t2):
        uguale(len(t.a.clienti), 1, t.nome)
        uguale(len(t.a.segnalatori), 1, t.nome)
        pc = t.a.clienti[0].progetti[0]
        uguale(len(pc.acconti), 3, t.nome)
        uguale(pc.progetto.presentatore, "Luca Bianchi", t.nome)
    uguale(t1.a.clienti[0].cliente.uid, t2.a.clienti[0].cliente.uid)
    uguale(t1.a.segnalatori[0].segnalatore.uid, t2.a.segnalatori[0].segnalatore.uid)


@prova
def due_clienti_con_lo_stesso_nome_restano_due():
    d = NuvolaFinta()
    t1, t2 = Telefono(d, "uno"), Telefono(d, "due")
    t1.a.salva_cliente(Cliente(nome="Anna Verdi"))
    t1.a.salva_cliente(Cliente(nome="Anna Verdi", telefono="3331"))
    t1.sincronizza()
    t2.sincronizza()
    t1.sincronizza()
    uguale(len(t1.a.clienti), 2)
    uguale(len(t2.a.clienti), 2)


@prova
def tre_dispositivi_l_unione_non_dipende_dall_ordine():
    d = NuvolaFinta()
    t = [Telefono(d, n) for n in "abc"]
    for x, nome in zip(t, ("Uno", "Due", "Tre")):
        x.a.salva_cliente(Cliente(nome=nome))
    for _ in range(2):
        for x in t:
            x.sincronizza()
    uguale({",".join(sorted(c.cliente.nome for c in x.a.clienti)) for x in t}, {"Due,Tre,Uno"})
    docs = [x.a.documento(x.a.tracce()) for x in t]
    uguale(_dart_json(unisci_documenti([docs[0], docs[1], docs[2]])),
           _dart_json(unisci_documenti([docs[2], docs[0], docs[1]])))


@prova
def un_dispositivo_con_una_versione_futura_non_viene_toccato():
    d = NuvolaFinta()
    t1 = Telefono(d, "uno")
    d.file[f"{PREFISSO}futuro.json"] = (json.dumps({"app": "tk-acconti", "formato": 2, "dati": {}}),
                                        datetime(2026, 1, 1, tzinfo=timezone.utc))
    try:
        t1.sincronizza()
        raise AssertionError("doveva fermarsi")
    except Frase as e:
        uguale("Aggiorna tk-acconti" in str(e), True)
    uguale(list(d.file), [f"{PREFISSO}futuro.json"], "niente scritto")


@prova
def senza_novita_non_si_riscrive_il_file():
    d = NuvolaFinta()
    t1 = Telefono(d, "uno")
    t1.a.applica(esempio(), adesso())
    t1.sincronizza()
    prima = d.file[f"{PREFISSO}uno.json"][1]
    t1.sincronizza()
    uguale(d.file[f"{PREFISSO}uno.json"][1], prima)


@prova
def svuota_toglie_solo_i_file_di_tk_acconti():
    d = NuvolaFinta()
    t1 = Telefono(d, "uno")
    t1.sincronizza()
    d.file["clienti-dati-x.json"] = ("{}", datetime(2026, 1, 1, tzinfo=timezone.utc))
    SincroAcconti(t1.a, t1.mem, SoloAcconti(d), "uno", CARTELLA).svuota()
    uguale(list(d.file), ["clienti-dati-x.json"])


@prova
def il_telefono_legge_il_file_del_computer_e_viceversa():
    """Un file scritto dal computer e uno nel formato del telefono (campione Dart) si uniscono senza perdite."""
    camp = json.load(open(f"{CAMPIONI}/campione-dart.json", encoding="utf-8"))
    d = NuvolaFinta()
    d.file[f"{PREFISSO}telefono.json"] = (camp["testo_file"], datetime(2026, 12, 1, tzinfo=timezone.utc))
    pc = Telefono(d, "computer")
    pc.sincronizza()
    uguale(_dart_json(pc.a.documento(pc.a.tracce())), _dart_json(camp["documento_dopo_applica"]),
           "il computer ha gli stessi dati del telefono")


# ── campione del codice Dart: stesso risultato, carattere per carattere ──
CAMP = json.load(open(f"{CAMPIONI}/campione-dart.json", encoding="utf-8"))


@prova
def campione_dart_unione_in_ogni_ordine():
    for ordine, atteso in CAMP["ordini"].items():
        docs = [json.loads(json.dumps(CAMP["documenti"][int(i)])) for i in ordine]
        uguale(_dart_json(unisci_documenti(docs, ora=CAMP["ora"])), _dart_json(atteso), f"ordine {ordine}")


@prova
def campione_dart_applica_documento_file_e_impronta():
    import hashlib
    a = nuovo()
    unito = unisci_documenti(json.loads(json.dumps(CAMP["documenti"])), ora=CAMP["ora"])
    uguale(a.applica(unito, CAMP["ora"]), CAMP["rimanda"], "rimanda")
    doc = a.documento(a.tracce())
    uguale(_dart_json(doc), _dart_json(CAMP["documento_dopo_applica"]), "documento")
    testo = _dart_json({"app": "tk-acconti", "formato": 1, "dati": doc})
    uguale(testo, CAMP["testo_file"], "testo del file")
    uguale(hashlib.sha256(testo.encode("utf-8")).hexdigest(), CAMP["impronta"], "impronta")
    uguale(a.esporta_backup(), CAMP["esporta_backup"], "backup esportato")


if __name__ == "__main__":
    fine()

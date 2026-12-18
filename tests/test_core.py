"""Prove dello strato dati di tk-acconti per computer: gli stessi casi di test/dati_test.dart dell'app (formati,
unione col documento, rimandi, eliminazioni, backup compatibile col plugin) e i messaggi WhatsApp.
Uso: python tests/test_core.py"""
import json
import time

from _comune import esempio, fine, nuovo, prova, uguale, vicino

from tkacconti.archivio import Avviso, apri_database, Archivio
from tkacconti.formati import adesso, da_iso, data_breve, data_iso, euro, leggi_importo, per_campo
from tkacconti.modelli import Acconto, Cliente, CONCLUSO, DA_SALDARE, IN_CORSO, LAVORO_FINITO, PAGATA, Progetto, Segnalatore
from tkacconti.whatsapp import (etichetta_whatsapp_segnalatore, messaggio_segnalatore, riepilogo_cliente,
                                url_whatsapp)


@prova
def formati_come_l_app():
    uguale(euro(44750), "44.750 €")
    uguale(euro(1234.56), "1.234,56 €")
    uguale(euro(0), "0 €")
    uguale(euro(-20), "-20 €")
    uguale(leggi_importo("1.234,56"), 1234.56)
    uguale(leggi_importo("1234.5"), 1234.5)
    uguale(leggi_importo("1500 €"), 1500)
    uguale(leggi_importo("1.500 €"), 1500)
    uguale(data_iso(da_iso("2026-03-07")), "2026-03-07")
    uguale(da_iso(""), 0)
    uguale(data_breve(da_iso("2026-05-05")), "5 mag 2026")
    uguale(per_campo(1500), "1500")
    uguale(per_campo(12.5), "12,50")


@prova
def il_documento_riempie_un_computer_vuoto():
    a = nuovo()
    uguale(a.applica(esempio(), adesso()), False, "rimandare")
    uguale(len(a.clienti), 1)
    c = a.clienti[0]
    uguale(len(c.progetti[0].acconti), 2)
    uguale(c.incassato, 1500.5)
    uguale(c.categoria, CONCLUSO)
    uguale(c.progetti[0].stato_provvigione, LAVORO_FINITO)
    uguale(c.progetti[0].progetto.presentatore, "Luca Bianchi")
    uguale(a.segnalatori[0].pronto, 150)


@prova
def modifiche_locali_piu_nuove_si_rimandano():
    a = nuovo()
    a.applica(esempio(), adesso())
    inizio = adesso()
    time.sleep(0.01)
    a.salva_cliente(a.clienti[0].cliente.copia(nome="Mario Rossi Srl"))
    uguale(a.applica(esempio(), inizio), True, "rimandare")
    uguale(a.clienti[0].cliente.nome, "Mario Rossi Srl")


@prova
def eliminazioni_tracce_e_cascata():
    a = nuovo()
    a.applica(esempio(), adesso())
    acc = a.clienti[0].progetti[0].acconti[0]
    a.elimina_acconto(acc)
    doc = a.documento(a.tracce())
    uguale([e["id"] for e in doc["eliminati"]], [acc.uid])
    a.elimina_cliente(a.clienti[0].cliente)
    uguale(a._query("SELECT * FROM acconti"), [])
    uguale(a._query("SELECT * FROM progetti"), [])
    b = nuovo()
    b.applica(esempio(), adesso())
    time.sleep(0.01)
    b.applica({"clienti": [], "segnalatori": [], "eliminati": []}, adesso())
    uguale(b.clienti, [])
    uguale(b.segnalatori, [])


@prova
def backup_esporta_e_reimporta():
    a = nuovo()
    a.applica(esempio(), adesso())
    testo = a.esporta_backup()
    b = nuovo()
    uguale(b.importa_backup(testo), 1)
    uguale(b.clienti[0].incassato, a.clienti[0].incassato)
    uguale(b.segnalatori[0].segnalatore.nome, "Luca Bianchi")
    uguale(b.clienti[0].progetti[0].progetto.segnalatoreId, b.segnalatori[0].segnalatore.id)
    # JSON del plugin senza elenco segnalatori: si ricavano da «presentatore»
    senza = json.loads(testo)
    del senza["segnalatori"]
    c = nuovo()
    c.importa_backup(json.dumps(senza))
    uguale(c.segnalatori[0].segnalatore.nome, "Luca Bianchi")
    for brutto in ('{"altro": 1}', "non è json", "[]"):
        try:
            c.importa_backup(brutto)
            raise AssertionError("doveva rifiutare " + brutto)
        except Avviso:
            pass
    uguale(c.segnalatori[0].segnalatore.nome, "Luca Bianchi", "dati intatti dopo un file sbagliato")


@prova
def backup_del_vecchio_plugin():
    """Il JSON che esportava il plugin WordPress (id numerici, totali come testo, niente segnalatori)."""
    plugin = {"clienti": [{"id": "17", "nome": "Bar Centrale", "nomeWA": "Gino", "telefono": "081 555", "email": "",
                           "note": "", "daSaldare": "true",
                           "siti": [{"id": "33", "nome": "Menu digitale", "url": "barcentrale.it", "totale": "1200.50",
                                     "dataInizio": "2025-11-02", "dataFine": "", "note": "",
                                     "presentatore": " Pino Esposito ", "presentatoreTel": "339 1", "provvigione": "100",
                                     "provvigionePagata": 1, "lavoroFinito": "true", "provvigionePagataIl": "2025-12-01",
                                     "acconti": [{"id": "5", "importo": "600", "data": "2025-11-03", "note": "metà"},
                                                 {"id": "6", "importo": 100.5, "data": "", "note": ""}]},
                                    {"id": "34", "nome": "Volantini", "url": "", "totale": 80,
                                     "presentatore": "pino esposito", "acconti": []}]}]}
    a = nuovo()
    uguale(a.importa_backup(json.dumps(plugin)), 1)
    c = a.clienti[0]
    uguale(c.cliente.daSaldare, True)
    uguale(c.categoria, DA_SALDARE)
    p = c.progetti[0]
    uguale(p.progetto.totale, 1200.5)
    uguale(p.totale_pagato, 700.5)
    uguale(p.stato_provvigione, PAGATA)
    uguale(data_iso(p.progetto.provvigionePagataIl), "2025-12-01")
    uguale(len(a.segnalatori), 1, "stesso nome = stessa scheda")
    uguale(a.segnalatori[0].segnalatore.nome, "Pino Esposito")
    uguale(c.progetti[1].progetto.segnalatoreId, a.segnalatori[0].segnalatore.id)
    vicino(a.segnalatori[0].totale_provvigioni, 100)


@prova
def stati_e_categorie():
    a = nuovo()
    cid = a.salva_cliente(Cliente(nome="Anna Verdi"))
    uguale(a.cliente(cid).categoria, IN_CORSO)
    sid = a.salva_segnalatore(Segnalatore(nome="Sara Neri", telefono="320"))
    pid = a.salva_progetto(Progetto(clienteId=cid, nome="Logo", totale=400, segnalatoreId=sid, provvigione=40))
    uguale(a.progetto(pid).progetto.presentatore, "Sara Neri")
    a.salva_acconto(Acconto(progettoId=pid, importo=400))
    uguale(a.cliente(cid).categoria, CONCLUSO)
    uguale(a.segnalatore(sid).pronto, 40)
    a.cambia_provvigione_pagata(a.progetto(pid).progetto)
    uguale(a.segnalatore(sid).pagato, 40)
    uguale(a.progetto(pid).progetto.provvigionePagataIl > 0, True)
    a.salva_segnalatore(a.segnalatore(sid).segnalatore.copia(nome="Sara Neri Rossi"))
    uguale(a.progetto(pid).progetto.presentatore, "Sara Neri Rossi", "nome copiato nei progetti")
    a.cambia_da_saldare(a.cliente(cid).cliente)
    uguale(a.cliente(cid).categoria, DA_SALDARE)
    a.elimina_segnalatore(a.segnalatore(sid).segnalatore)
    uguale(a.progetto(pid).progetto.segnalatoreId, 0)
    uguale(a.progetto(pid).progetto.presentatore, "")
    uguale(len(a.tracce()), 1)


@prova
def database_esistente_si_riapre():
    a = nuovo()
    a.applica(esempio(), adesso())
    percorso = a.db.execute("PRAGMA database_list").fetchone()[2]
    a.db.close()
    b = Archivio(apri_database(percorso))
    b.ricarica()
    uguale(b.clienti[0].incassato, 1500.5)
    uguale(b.db.execute("PRAGMA user_version").fetchone()[0], 4)


@prova
def messaggi_whatsapp():
    a = nuovo()
    a.applica(esempio(), adesso())
    c = a.clienti[0]
    t = riepilogo_cliente(c.cliente, c.progetti[0])
    uguale(t.splitlines()[0], "Ciao Mario! 👋")
    uguale("• 10 gen 2026: *500 €* — anticipo" in t, True, "acconto in elenco")
    uguale("⏳ *Residuo:* -0,50 €" in t, True, "residuo")
    uguale("Luca" in t, False, "il segnalatore non compare al cliente")
    uguale(t.endswith("Grazie per la fiducia! 🙏"), True)
    uguale(etichetta_whatsapp_segnalatore(LAVORO_FINITO), "Avvisa: compenso pronto")
    visti = set()
    ultimo = None
    for _ in range(60):
        m = messaggio_segnalatore(LAVORO_FINITO, "Luca Bianchi", "Sito vetrina", "Mario Rossi", 150)
        uguale(m != ultimo, True, "mai lo stesso due volte di fila")
        ultimo = m
        visti.add(m)
        uguale(m.startswith(("Ciao Luca", "Ehi Luca")), True)
        uguale("150 €" in m, True)
    uguale(len(visti), 5, "5 varianti")
    m = messaggio_segnalatore("daMaturare", "Luca", "Logo", None, 0)
    uguale("compenso:" in m, False, "senza provvigione niente blocco del compenso")
    uguale(url_whatsapp("333 123 4567", "Ciao è"), "https://wa.me/393331234567?text=Ciao%20%C3%A8")
    uguale(url_whatsapp("", "x"), "https://wa.me/?text=x")


if __name__ == "__main__":
    fine()

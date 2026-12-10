"""Dati d'esempio e foto delle schermate per la prova del pacchetto (--selftest <base.png>): una foto per pagina e
un file «<base>-esito.txt» con OK o gli errori trovati."""
import os
from datetime import datetime, timedelta

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from tkacconti.modelli import Acconto, Cliente, Progetto, Segnalatore


def _ms(giorni_fa):
    d = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=giorni_fa)
    return int(d.timestamp() * 1000)


def riempi(archivio, impostazioni):
    a = archivio
    luca = a.salva_segnalatore(Segnalatore(nome="Luca Bianchi", telefono="347 1112222", note="Commercialista"))
    sara = a.salva_segnalatore(Segnalatore(nome="Sara Neri", telefono="320 9998887"))
    a.salva_segnalatore(Segnalatore(nome="Paolo Russo"))
    clienti = [
        ("Mario Rossi", "Mario", "333 1234567", "mario.rossi@esempio.it", False,
         [("Sito vetrina", "rossi.it", 1500, 60, 0, luca, 150, False, False, [(500, 55, "anticipo"), (500, 20, "")]),
          ("Logo e biglietti", "", 400, 90, 70, 0, 0, False, False, [(400, 70, "saldo")])]),
        ("Bar Centrale", "Gino", "081 4443322", "", True,
         [("Menu digitale", "barcentrale.it", 1200, 120, 30, sara, 120, True, False, [(600, 110, "metà")])]),
        ("Edilizia Verde srl", "Anna", "081 5550000", "info@ediliziaverde.it", False,
         [("E-commerce", "ediliziaverde.it", 4800, 45, -30, luca, 480, False, False,
           [(1500, 40, "primo acconto"), (1000, 10, "")])]),
        ("Giuseppe Esposito", "Giuseppe", "320 1112233", "", False,
         [("Gestionale su misura", "", 3200, 200, 100, sara, 300, True, True, [(1600, 190, ""), (1600, 100, "saldo")])]),
        ("Laura Romano", "Laura", "339 9988776", "laura.romano@esempio.it", False, []),
    ]
    for nome, nome_wa, tel, email, da_saldare, progetti in clienti:
        cid = a.salva_cliente(Cliente(nome=nome, nomeWA=nome_wa, telefono=tel, email=email, daSaldare=da_saldare,
                                      note="Preferisce essere contattato la mattina." if nome == "Mario Rossi" else ""))
        for (pn, url, tot, inizio, fine, sid, provv, finito, pagata, acconti) in progetti:
            pid = a.salva_progetto(Progetto(clienteId=cid, nome=pn, url=url, totale=tot, dataInizio=_ms(inizio),
                                            dataFine=_ms(fine) if fine else 0, segnalatoreId=sid, provvigione=provv,
                                            lavoroFinito=finito, provvigionePagata=pagata,
                                            provvigionePagataIl=_ms(90) if pagata else 0,
                                            note="Hosting compreso per il primo anno." if pn == "Sito vetrina" else ""))
            for imp, giorni, nota in acconti:
                a.salva_acconto(Acconto(progettoId=pid, importo=imp, data=_ms(giorni), note=nota))
    a.ricarica()


def foto(app, win, base):
    """Una foto per schermata: base-home.png, base-cliente.png, …"""
    radice, est = os.path.splitext(base)
    win.resize(1360, 860)
    win.show()
    a = win.archivio
    rossi = next(c for c in a.clienti if c.cliente.nome == "Mario Rossi")
    sito = rossi.progetti[0]
    luca = next(s for s in a.segnalatori if s.segnalatore.nome == "Luca Bianchi")
    passi = []
    errori = []

    def passo(f, nome):
        passi.append((f, nome))

    def controlla_backup():
        testo = a.esporta_backup()
        from tkacconti.archivio import Archivio, apri_database
        import tempfile
        b = Archivio(apri_database(os.path.join(tempfile.mkdtemp(prefix="tkacconti-bk-"), "b.db")))
        b.ricarica()
        if b.importa_backup(testo) != len(a.clienti) or abs(sum(c.incassato for c in b.clienti) -
                                                            sum(c.incassato for c in a.clienti)) > .001:
            errori.append("backup esportato e reimportato diverso")

    passo(lambda: win.sezione("home"), "home")
    passo(lambda: win.radici["home"]._filtra("tutti"), "home-tutti")
    passo(lambda: win.apri_cliente(rossi.cliente.id), "cliente")
    passo(lambda: win.modifica_cliente(rossi.cliente), "modifica-cliente")
    passo(lambda: win.apri_progetto(sito.progetto.id), "progetto")

    def gira():
        from tkacconti.pagine import CardSegnalatore
        c = win._pagina_attuale().findChildren(CardSegnalatore)
        if not c:
            errori.append("card del segnalatore mancante")
        else:
            c[0]._gira()
    passo(gira, "progetto-segnalatore")
    passo(lambda: win.modifica_progetto(rossi.cliente.id, sito.progetto), "modulo-progetto")
    passo(lambda: win.sezione("segnalatori"), "segnalatori")
    passo(lambda: win.apri_segnalatore(luca.segnalatore.id), "segnalatore")
    passo(lambda: win.modifica_segnalatore(luca.segnalatore), "modifica-segnalatore")
    passo(lambda: win.sezione("impostazioni"), "impostazioni")
    passo(controlla_backup, "impostazioni-backup")
    passo(lambda: (win.sezione("home"), win.avvisa("Acconto salvato")), "avviso")

    def scatta(nome):
        QApplication.processEvents()
        win.grab().save(f"{radice}-{nome}{est}")

    def avanti(i=0):
        if i > 0:
            scatta(passi[i - 1][1])
        if i >= len(passi):
            with open(f"{radice}-esito.txt", "w", encoding="utf-8") as fh:
                fh.write("OK" if not errori else "; ".join(errori))
            app.quit()
            return
        try:
            passi[i][0]()
        except Exception as e:  # noqa: BLE001
            import traceback
            errori.append(f"passo {passi[i][1]}: {e!r} {traceback.format_exc()[-400:]}")
        QTimer.singleShot(700, lambda: avanti(i + 1))
    QTimer.singleShot(500, avanti)
    app.exec()

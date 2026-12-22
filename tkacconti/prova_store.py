"""Collaudo della versione Store dentro il suo pacchetto: run.py --prova-store <prima|dopo> <cartella>.

Scrive <fase>.json nella cartella. Durante la prova dell'accesso a Google lascia in <fase>-accesso.txt l'indirizzo che
aprirebbe nel browser: il collaudo risponde da fuori come farebbe Google quando l'utente dice di no, così si vede che il
ritorno su 127.0.0.1 arriva al programma. Lo usa .github/workflows/store-prova.yml."""
import json
import os
import sys
import traceback


def run(fase, cartella):
    from tkacconti import VERSION, sincro, store, util, vault
    from tkacconti.app import MainWindow, _prepara_app, apri_archivio
    from tkacconti.impostazioni import Impostazioni
    from tkacconti.lingua import LINGUA
    from tkacconti.modelli import Cliente
    esito = {"fase": fase, "versione": VERSION, "lingua": LINGUA}

    def prova(nome, f):
        try:
            esito[nome] = f()
        except Exception:  # noqa: BLE001
            esito[nome] = "ERRORE " + traceback.format_exc()[-700:]

    prova("da_store", store.da_store)
    prova("id_app", store.id_app)

    def icona():
        from tkacconti import tk_icona_store
        if not tk_icona_store.id_app():
            return False
        p = tk_icona_store.crea("tk-acconti-prova", "prova")
        ok = os.path.isfile(p)
        if ok:
            os.remove(p)
        return ok
    prova("icona_desktop", icona)
    prova("cartella_dati", util.data_dir)
    prova("certificati", lambda: len(sincro._contesto_ssl().get_ca_certs()) > 50)
    prova("client_google", lambda: all(sincro._credenziali_client()))
    prova("google_raggiungibile", lambda: sincro._http(
        "GET", "https://www.googleapis.com/discovery/v1/apis/drive/v3/rest?fields=name")[0] == 200)
    app = _prepara_app()
    imp = Impostazioni(util.Settings())
    arch = apri_archivio()
    nomi = [c.cliente.nome for c in arch.clienti]
    esito["clienti"] = len(nomi)

    def finestra():
        w = MainWindow(imp, arch)
        w.show()
        for s in ("home", "segnalatori", "impostazioni"):
            w.sezione(s)
            app.processEvents()
        w.check_updates(False)
        esito["aggiornamenti_interni"] = bool(getattr(w, "check_thread", None))
        w.hide()
        return True
    prova("finestra", finestra)

    if fase == "prima":
        # dati di chi usava già la versione scaricata dal sito: li scrive il collaudo prima di installare
        prova("dati_ripresi", lambda: bool(util.DATI_RIPRESI) and "Mario Rossi" in nomi)
        prova("segreto_ripreso", lambda: vault.get_secret("prova-sito") == "àèìòù-sito")
        prova("nome_dispositivo_nuovo", lambda: imp.value("dispositivo", "") != "vecchio-del-sito")

        def scrivi():
            arch.salva_cliente(Cliente(nome="Cliente dello Store àèì"))
            vault.set_secret("prova-store", "àèìòù-store")
            imp.setValue("prova_store", "si")
            return vault.get_secret("prova-store") == "àèìòù-store"
        prova("scrive_dati", scrivi)
    else:
        prova("dati_conservati", lambda: "Cliente dello Store àèì" in nomi and "Mario Rossi" in nomi
              and vault.get_secret("prova-store") == "àèìòù-store" and imp.value("prova_store", "") == "si")

    def backup():
        p = os.path.join(cartella, fase + "-backup.json")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(arch.esporta_backup())
        return os.path.getsize(p) > 1000
    prova("backup_nei_documenti", backup)

    def accesso():
        def apri(url):
            with open(os.path.join(cartella, fase + "-accesso.tmp"), "w", encoding="utf-8") as fh:
                fh.write(url)
            os.replace(os.path.join(cartella, fase + "-accesso.tmp"), os.path.join(cartella, fase + "-accesso.txt"))
            return True
        try:
            sincro.AccessoGoogle(vault).collega(apri, attesa=60)
        except sincro.Frase as e:
            esito["accesso_risposta"] = str(e)
            from tkacconti.lingua import T
            return str(e) == T("Collegamento annullato.")
        return False
    prova("accesso_google_torna_al_programma", accesso)
    tmp = os.path.join(cartella, fase + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(esito, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(cartella, fase + ".json"))
    os._exit(0)

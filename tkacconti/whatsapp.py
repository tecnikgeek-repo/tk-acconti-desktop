"""Messaggi WhatsApp (whatsapp.dart dell'app, testi identici): riepilogo al cliente (come il plugin) e le 5 varianti
a caso per stato al segnalatore. Sono scritti nella lingua del programma (in italiano come l'app)."""
import random
import re
import urllib.parse
import webbrowser

from tkacconti.formati import data_breve, euro
from tkacconti.lingua import LINGUA, T
from tkacconti.modelli import DA_MATURARE, LAVORO_FINITO, PAGATA


def url_whatsapp(telefono, testo):
    """wa.me verso il numero con il testo già scritto. Un numero con «+» o «00» davanti è già internazionale;
    senza, in italiano si aggiunge il prefisso 39 (come l'app), nelle altre lingue resta com'è scritto."""
    t = (telefono or "").strip()
    internazionale = t.startswith(("+", "00"))
    tel = re.sub(r"\D", "", t)
    if internazionale and tel.startswith("00"):
        tel = tel[2:]
    elif tel and not internazionale and LINGUA == "it" and not tel.startswith("39"):
        tel = "39" + tel
    q = urllib.parse.quote(testo, safe="-_.!~*'()")
    return f"https://wa.me/{tel}?text={q}" if tel else f"https://wa.me/?text={q}"


def apri_whatsapp(telefono, testo):
    try:
        return bool(webbrowser.open(url_whatsapp(telefono, testo)))
    except Exception:  # noqa: BLE001
        return False


def riepilogo_cliente(cliente, pc):
    """Riepilogo del progetto per il cliente: stesso testo della funzione inviaWA() del plugin.
    Il segnalatore e la provvigione non compaiono mai qui."""
    p = pc.progetto
    nome = cliente.nome_breve if cliente else ""
    ordinati = sorted(pc.acconti, key=lambda a: a.data)
    lista = "\n".join(f"• {data_breve(a.data)}: *{euro(a.importo)}*" + (f" — {a.note}" if a.note.strip() else "")
                      for a in ordinati)
    if not lista.strip():
        lista = T("Nessun acconto registrato")
    b = T("Ciao {0}! 👋\n\n"
          "Ecco il riepilogo per *{1}*:\n\n"
          "💰 *Totale progetto:* {2}\n"
          "✅ *Totale pagato:* {3}\n"
          "⏳ *Residuo:* {4}\n\n"
          "📋 *Acconti ricevuti:*\n{5}\n\n", nome, p.nome, euro(p.totale), euro(pc.totale_pagato), euro(pc.residuo),
          lista)
    if p.dataInizio > 0:
        b += T("📅 Inizio: {0}", data_breve(p.dataInizio)) + "\n"
    if p.dataFine > 0:
        b += T("🏁 Fine: {0}", data_breve(p.dataFine)) + "\n"
    return b + "\n" + T("Grazie per la fiducia! 🙏")


def etichetta_whatsapp_segnalatore(stato):
    """Testo del tasto WhatsApp nella scheda segnalatore, in base allo stato."""
    return {DA_MATURARE: T("Ringrazia"), LAVORO_FINITO: T("Avvisa: compenso pronto"),
            PAGATA: T("Conferma pagamento")}[stato]


_ultima_variante = -1


def messaggio_segnalatore(stato, nome_segnalatore, nome_lavoro, nome_cliente, provvigione):
    """Messaggio per il segnalatore, a caso tra 5 varianti per stato (mai la stessa due volte di fila).
    Nei modelli: {0} il nome, {1} il cliente, {2} il lavoro, {3} il compenso («di *150 €*» o il blocco col compenso)."""
    global _ultima_variante
    nome = nome_segnalatore.strip().split(" ")[0]
    lavoro = f"*{nome_lavoro}*"
    compenso = euro(provvigione) if provvigione > 0 else None
    di = T(" di *{0}*", compenso) if compenso is not None else ""
    chi = f"*{nome_cliente}*" if nome_cliente and nome_cliente.strip() else T("questo cliente")

    def blocco(etichetta, riga):
        return f"💶 *{etichetta}* {compenso}\n{riga}\n\n" if compenso is not None else ""

    if stato == DA_MATURARE:
        varianti = [
            T("Ciao {0}! 👋\n\n"
              "Volevo ringraziarti per avermi presentato {1}: lavoro {2} preso 🙏\n\n"
              "{3}"
              "Per altri lavori sono a disposizione, pensa pure a me 😉\n\n"
              "Grazie ancora, a presto!", nome, chi, lavoro,
              blocco(T("Il tuo compenso:"), T("Lo riceverai alla fine del lavoro, quando il progetto sarà concluso e "
                                              "saldato. Ti aggiorno io appena è tutto pronto."))),
            T("Ciao {0}! 😊\n\n"
              "Grazie mille per avermi messo in contatto con {1}: il lavoro {2} è partito 🚀\n\n"
              "{3}"
              "Se ti capita qualcun altro, io ci sono 💪\n\n"
              "A presto!", nome, chi, lavoro,
              blocco(T("Il tuo compenso:"), T("Te lo giro a fine lavoro, appena il progetto è chiuso e saldato. Ti "
                                              "tengo aggiornato!"))),
            T("Ehi {0}! 👋\n\n"
              "Ti scrivo per dirti grazie: {1} mi ha affidato il lavoro {2} e il merito è tuo 🙌\n\n"
              "{3}"
              "Se hai altri contatti, pensa pure a me 😉\n\n"
              "Grazie ancora!", nome, chi, lavoro,
              blocco(T("Per te:"), T("Ti arriverà a fine lavoro, quando tutto sarà concluso e saldato."))),
            T("Ciao {0}! 🙂\n\n"
              "Volevo farti sapere che il lavoro {2} con {1} è confermato ✅ Grazie per la presentazione!\n\n"
              "{3}"
              "Per qualsiasi altro lavoro sono a disposizione 🤝\n\n"
              "Un saluto!", nome, chi, lavoro,
              blocco(T("Il tuo compenso:"), T("Lo riceverai a lavoro concluso e saldato, ti avviso io."))),
            T("Ciao {0}, come va? ☺️\n\n"
              "Grazie di cuore per avermi presentato {1}: abbiamo avviato il lavoro {2} 🙏\n\n"
              "{3}"
              "Se conosci qualcuno a cui serve un lavoro simile, fai pure il mio nome 😉\n\n"
              "Grazie ancora, a presto!", nome, chi, lavoro,
              blocco(T("Il tuo compenso:"), T("Te lo riconosco a fine lavoro, quando il progetto sarà concluso e "
                                              "saldato."))),
        ]
    elif stato == LAVORO_FINITO:
        varianti = [
            T("Ciao {0}! 👋\n\n"
              "Il lavoro {2} è concluso ✅\n\n"
              "Il tuo compenso{3} 💶 è pronto\nContattami appena puoi.\n\n"
              "Grazie ancora per la fiducia: se ti capita qualcun altro a cui serve una mano, sai dove trovarmi 🤝\n\n"
              "A presto!", nome, chi, lavoro, di),
            T("Ciao {0}! 😊\n\n"
              "Ti aggiorno: il lavoro {2} è finito ✅\n\n"
              "Il tuo compenso{3} 💶 è pronto.\nSentiamoci quando puoi così ci organizziamo.\n\n"
              "Grazie ancora per avermi presentato {1} 🙏\n\n"
              "A presto!", nome, chi, lavoro, di),
            T("Ehi {0}! 👋\n\n"
              "Buone notizie: il lavoro {2} è concluso 🎉\n\n"
              "Il tuo compenso{3} 💶 ti aspetta!\nFammi sapere quando ci possiamo sentire.\n\n"
              "Se ti capita qualcun altro a cui serve una mano, io ci sono 🤝\n\n"
              "A presto!", nome, chi, lavoro, di),
            T("Ciao {0}! 🙂\n\n"
              "Abbiamo chiuso il lavoro {2} ✅\n\n"
              "Il tuo compenso{3} 💶 è pronto, contattami appena puoi.\n\n"
              "Grazie ancora per la fiducia e per la presentazione 🙏\n\n"
              "Un saluto!", nome, chi, lavoro, di),
            T("Ciao {0}, come va? ☺️\n\n"
              "Il lavoro {2} è concluso ✅ e come promesso il tuo compenso{3} 💶 è pronto.\n"
              "Scrivimi o chiamami appena puoi.\n\n"
              "Per altri lavori sono sempre a disposizione, pensa pure a me 😉\n\n"
              "A presto!", nome, chi, lavoro, di),
        ]
    else:
        varianti = [
            T("Ciao {0}! 👋\n\n"
              "Ti ho appena pagato il compenso{3} per il lavoro {2} 💶✅\n"
              "Quando puoi controlla e fammi sapere se è tutto a posto.\n\n"
              "Grazie ancora per la fiducia, per altri lavori pensa pure a me 😉\n\n"
              "A presto!", nome, chi, lavoro, di),
            T("Ciao {0}! 😊\n\n"
              "Fatto! Il tuo compenso{3} per il lavoro {2} è stato pagato 💶\n"
              "Fammi sapere quando lo ricevi.\n\n"
              "Grazie ancora per avermi presentato {1} 🙏\n\n"
              "A presto!", nome, chi, lavoro, di),
            T("Ehi {0}! 👋\n\n"
              "Ti confermo il pagamento del tuo compenso{3} per il lavoro {2} ✅\n\n"
              "È stato un piacere lavorare grazie a te: se ti capita qualcun altro, io ci sono 🤝\n\n"
              "Un saluto!", nome, chi, lavoro, di),
            T("Ciao {0}! 🙂\n\n"
              "Come promesso ti ho pagato il compenso{3} per il lavoro {2} 💶\n"
              "Controlla quando puoi e dimmi se è tutto ok.\n\n"
              "Per altri lavori sono a disposizione 😉\n\n"
              "Grazie ancora!", nome, chi, lavoro, di),
            T("Ciao {0}, come va? ☺️\n\n"
              "Ti scrivo per dirti che il tuo compenso{3} per il lavoro {2} è stato pagato ✅\n\n"
              "Grazie di cuore per la fiducia, alla prossima! 🤝", nome, chi, lavoro, di),
        ]
    indice = random.randrange(len(varianti))
    if indice == _ultima_variante:
        indice = (indice + 1) % len(varianti)
    _ultima_variante = indice
    return varianti[indice]

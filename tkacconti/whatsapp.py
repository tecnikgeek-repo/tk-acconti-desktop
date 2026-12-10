"""Messaggi WhatsApp (whatsapp.dart dell'app, testi identici): riepilogo al cliente (come il plugin) e le 5 varianti
a caso per stato al segnalatore."""
import random
import re
import urllib.parse
import webbrowser

from tkacconti.formati import data_breve, euro
from tkacconti.modelli import DA_MATURARE, LAVORO_FINITO, PAGATA


def url_whatsapp(telefono, testo):
    """wa.me verso il numero (prefisso 39 se manca) con il testo già scritto."""
    tel = re.sub(r"\D", "", telefono or "")
    if tel and not tel.startswith("39"):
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
        lista = "Nessun acconto registrato"
    b = (f"Ciao {nome}! 👋\n\n"
         f"Ecco il riepilogo per *{p.nome}*:\n\n"
         f"💰 *Totale progetto:* {euro(p.totale)}\n"
         f"✅ *Totale pagato:* {euro(pc.totale_pagato)}\n"
         f"⏳ *Residuo:* {euro(pc.residuo)}\n\n"
         f"📋 *Acconti ricevuti:*\n{lista}\n\n")
    if p.dataInizio > 0:
        b += f"📅 Inizio: {data_breve(p.dataInizio)}\n"
    if p.dataFine > 0:
        b += f"🏁 Fine: {data_breve(p.dataFine)}\n"
    return b + "\nGrazie per la fiducia! 🙏"


def etichetta_whatsapp_segnalatore(stato):
    """Testo del tasto WhatsApp nella scheda segnalatore, in base allo stato."""
    return {DA_MATURARE: "Ringrazia", LAVORO_FINITO: "Avvisa: compenso pronto", PAGATA: "Conferma pagamento"}[stato]


_ultima_variante = -1


def messaggio_segnalatore(stato, nome_segnalatore, nome_lavoro, nome_cliente, provvigione):
    """Messaggio per il segnalatore, a caso tra 5 varianti per stato (mai la stessa due volte di fila)."""
    global _ultima_variante
    nome = nome_segnalatore.strip().split(" ")[0]
    lavoro = f"*{nome_lavoro}*"
    compenso = euro(provvigione) if provvigione > 0 else None
    di = f" di *{compenso}*" if compenso is not None else ""
    chi = f"*{nome_cliente}*" if nome_cliente and nome_cliente.strip() else "questo cliente"

    def blocco(etichetta, riga):
        return f"💶 *{etichetta}* {compenso}\n{riga}\n\n" if compenso is not None else ""

    if stato == DA_MATURARE:
        varianti = [
            f"Ciao {nome}! 👋\n\n"
            f"Volevo ringraziarti per avermi presentato {chi}: lavoro {lavoro} preso 🙏\n\n"
            f"{blocco('Il tuo compenso:', 'Lo riceverai alla fine del lavoro, quando il progetto sarà concluso e saldato. Ti aggiorno io appena è tutto pronto.')}"
            "Per altri lavori sono a disposizione, pensa pure a me 😉\n\n"
            "Grazie ancora, a presto!",
            f"Ciao {nome}! 😊\n\n"
            f"Grazie mille per avermi messo in contatto con {chi}: il lavoro {lavoro} è partito 🚀\n\n"
            f"{blocco('Il tuo compenso:', 'Te lo giro a fine lavoro, appena il progetto è chiuso e saldato. Ti tengo aggiornato!')}"
            "Se ti capita qualcun altro, io ci sono 💪\n\n"
            "A presto!",
            f"Ehi {nome}! 👋\n\n"
            f"Ti scrivo per dirti grazie: {chi} mi ha affidato il lavoro {lavoro} e il merito è tuo 🙌\n\n"
            f"{blocco('Per te:', 'Ti arriverà a fine lavoro, quando tutto sarà concluso e saldato.')}"
            "Se hai altri contatti, pensa pure a me 😉\n\n"
            "Grazie ancora!",
            f"Ciao {nome}! 🙂\n\n"
            f"Volevo farti sapere che il lavoro {lavoro} con {chi} è confermato ✅ Grazie per la presentazione!\n\n"
            f"{blocco('Il tuo compenso:', 'Lo riceverai a lavoro concluso e saldato, ti avviso io.')}"
            "Per qualsiasi altro lavoro sono a disposizione 🤝\n\n"
            "Un saluto!",
            f"Ciao {nome}, come va? ☺️\n\n"
            f"Grazie di cuore per avermi presentato {chi}: abbiamo avviato il lavoro {lavoro} 🙏\n\n"
            f"{blocco('Il tuo compenso:', 'Te lo riconosco a fine lavoro, quando il progetto sarà concluso e saldato.')}"
            "Se conosci qualcuno a cui serve un lavoro simile, fai pure il mio nome 😉\n\n"
            "Grazie ancora, a presto!",
        ]
    elif stato == LAVORO_FINITO:
        varianti = [
            f"Ciao {nome}! 👋\n\n"
            f"Il lavoro {lavoro} è concluso ✅\n\n"
            f"Il tuo compenso{di} 💶 è pronto\nContattami appena puoi.\n\n"
            "Grazie ancora per la fiducia: se ti capita qualcun altro a cui serve una mano, sai dove trovarmi 🤝\n\n"
            "A presto!",
            f"Ciao {nome}! 😊\n\n"
            f"Ti aggiorno: il lavoro {lavoro} è finito ✅\n\n"
            f"Il tuo compenso{di} 💶 è pronto.\nSentiamoci quando puoi così ci organizziamo.\n\n"
            f"Grazie ancora per avermi presentato {chi} 🙏\n\n"
            "A presto!",
            f"Ehi {nome}! 👋\n\n"
            f"Buone notizie: il lavoro {lavoro} è concluso 🎉\n\n"
            f"Il tuo compenso{di} 💶 ti aspetta!\nFammi sapere quando ci possiamo sentire.\n\n"
            "Se ti capita qualcun altro a cui serve una mano, io ci sono 🤝\n\n"
            "A presto!",
            f"Ciao {nome}! 🙂\n\n"
            f"Abbiamo chiuso il lavoro {lavoro} ✅\n\n"
            f"Il tuo compenso{di} 💶 è pronto, contattami appena puoi.\n\n"
            "Grazie ancora per la fiducia e per la presentazione 🙏\n\n"
            "Un saluto!",
            f"Ciao {nome}, come va? ☺️\n\n"
            f"Il lavoro {lavoro} è concluso ✅ e come promesso il tuo compenso{di} 💶 è pronto.\n"
            "Scrivimi o chiamami appena puoi.\n\n"
            "Per altri lavori sono sempre a disposizione, pensa pure a me 😉\n\n"
            "A presto!",
        ]
    else:
        varianti = [
            f"Ciao {nome}! 👋\n\n"
            f"Ti ho appena pagato il compenso{di} per il lavoro {lavoro} 💶✅\n"
            "Quando puoi controlla e fammi sapere se è tutto a posto.\n\n"
            "Grazie ancora per la fiducia, per altri lavori pensa pure a me 😉\n\n"
            "A presto!",
            f"Ciao {nome}! 😊\n\n"
            f"Fatto! Il tuo compenso{di} per il lavoro {lavoro} è stato pagato 💶\n"
            "Fammi sapere quando lo ricevi.\n\n"
            f"Grazie ancora per avermi presentato {chi} 🙏\n\n"
            "A presto!",
            f"Ehi {nome}! 👋\n\n"
            f"Ti confermo il pagamento del tuo compenso{di} per il lavoro {lavoro} ✅\n\n"
            "È stato un piacere lavorare grazie a te: se ti capita qualcun altro, io ci sono 🤝\n\n"
            "Un saluto!",
            f"Ciao {nome}! 🙂\n\n"
            f"Come promesso ti ho pagato il compenso{di} per il lavoro {lavoro} 💶\n"
            "Controlla quando puoi e dimmi se è tutto ok.\n\n"
            "Per altri lavori sono a disposizione 😉\n\n"
            "Grazie ancora!",
            f"Ciao {nome}, come va? ☺️\n\n"
            f"Ti scrivo per dirti che il tuo compenso{di} per il lavoro {lavoro} è stato pagato ✅\n\n"
            "Grazie di cuore per la fiducia, alla prossima! 🤝",
        ]
    indice = random.randrange(len(varianti))
    if indice == _ultima_variante:
        indice = (indice + 1) % len(varianti)
    _ultima_variante = indice
    return varianti[indice]

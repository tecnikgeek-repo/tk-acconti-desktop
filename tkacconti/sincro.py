"""Sincronizzazione con Google Drive, IDENTICA all'app per telefono (lib/dati/sincro_drive.dart e drive.dart):
ogni modifica al motore va fatta in tutti e due.

Ogni dispositivo scrive il SUO file («acconti-dati-<dispositivo>.json») con tutti i dati e legge quelli degli altri,
così due dispositivi non si cancellano a vicenda. Di ogni cliente, progetto, acconto e segnalatore vale l'ultima
modifica (updatedAt), cosa per cosa. Le cancellazioni restano fra gli «eliminati» per un anno, così un altro
dispositivo non le fa ricomparire. Il formato è quello che usava il sito (clienti con dentro «siti» e «acconti»).
Tutto nello spazio riservato alle app (appDataFolder) del progetto Google tk-acconti (suo, separato da tk-note e tk-clienti), o nella
cartella scelta: si leggono e si cancellano SOLO i file «acconti-dati-».

Accesso: client OAuth «Applicazione desktop» con PKCE e indirizzo di ritorno su 127.0.0.1 (il browser dell'utente),
il codice di aggiornamento (refresh token) nel portachiavi del sistema.
"""
import base64
import hashlib
import http.server
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone

from tkacconti import VERSION
from tkacconti.formati import adesso
from tkacconti.lingua import T

PERMESSO = "https://www.googleapis.com/auth/drive.appdata"
# in più, per la cartella scelta nel Drive: il permesso leggero vede solo i file e le cartelle create da tk-acconti
# (telefoni e computer, stesso progetto Google), mai gli altri file dell'utente
PERMESSO_CARTELLA = "https://www.googleapis.com/auth/drive.file"
TIPO_CARTELLA = "application/vnd.google-apps.folder"
PREFISSO = "acconti-dati-"
_APP, _FORMATO = "tk-acconti", 1
_API = "https://www.googleapis.com/drive/v3/files"
_INVIO = "https://www.googleapis.com/upload/drive/v3/files"
_AGENTE = f"tk-acconti/{VERSION} (computer)"


def _credenziali_client():
    """ID e segreto del client desktop: entrano nel programma solo alla compilazione (tkacconti/_oauth.py, fuori dal
    repository) o dalla variabile TKACCONTI_OAUTH nelle prove. Il segreto di un'app desktop non protegge niente da solo
    (Google lo sa): l'accesso lo dà l'utente nel suo browser."""
    try:
        from tkacconti import _oauth
        return _oauth.CLIENT_ID, _oauth.CLIENT_SECRET
    except ImportError:
        pass
    v = os.environ.get("TKACCONTI_OAUTH", "")
    if v:
        try:
            j = json.load(open(v, encoding="utf-8")) if os.path.isfile(v) else json.loads(v)
            return j["client_id"], j["client_secret"]
        except Exception:
            pass
    return "", ""


def _contesto_ssl():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL = _contesto_ssl()


class Frase(Exception):
    """Errore da mostrare così com'è all'utente (già scritto in italiano semplice)."""


class ErroreRete(Exception):
    """Internet assente o lento: si riprova più tardi."""


def _http(metodo, url, dati=None, intestazioni=None, tempo=60):
    req = urllib.request.Request(url, data=dati, method=metodo, headers={"User-Agent": _AGENTE, **(intestazioni or {})})
    try:
        with urllib.request.urlopen(req, timeout=tempo, context=_SSL) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, ssl.SSLError) as e:
        raise ErroreRete(str(e))


# ───────────────────────── accesso a Google ─────────────────────────

class AccessoGoogle:
    """Collegamento all'account Google: il refresh token sta nel portachiavi, la chiave del momento in memoria."""

    VOCE = "google-drive"

    def __init__(self, vault):
        self.vault = vault
        self._chiave = None
        self._scade = 0
        self._lock = threading.Lock()
        self.permessi = ""

    def collegato(self):
        try:
            return bool(self.vault.get_secret(self.VOCE))
        except Exception:
            return False

    def collega(self, apri_browser=webbrowser.open, annullato=lambda: False, attesa=300):
        """Apre il browser sulla pagina di Google e aspetta la risposta su 127.0.0.1. Ritorna l'email collegata.
        Lancia Frase se l'utente rifiuta o il tempo scade."""
        cid, segreto = _credenziali_client()
        if not cid:
            raise Frase(T("Questa versione di tk-acconti non può collegarsi a Google Drive."))
        verificatore = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
        sfida = base64.urlsafe_b64encode(hashlib.sha256(verificatore.encode()).digest()).rstrip(b"=").decode()
        stato = secrets.token_urlsafe(24)
        risposta = {}

        class Gestore(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                if "code" not in q and "error" not in q:
                    self.send_response(404)
                    self.end_headers()
                    return
                risposta.update({k: v[0] for k, v in q.items()})
                ok = "code" in q and q.get("state", [""])[0] == stato
                testo = (T("Google Drive collegato a tk-acconti. Puoi chiudere questa scheda e tornare al programma.")
                         if ok else T("Collegamento annullato. Puoi chiudere questa scheda e tornare a tk-acconti."))
                pagina = (f"<!doctype html><meta charset='utf-8'><title>tk-acconti</title>"
                          f"<body style='font-family:Segoe UI,Arial,sans-serif;background:#0f172a;color:#fff;"
                          f"display:flex;align-items:center;justify-content:center;height:100vh;margin:0'>"
                          f"<div style='background:#1e293b;padding:32px 40px;border-radius:20px;max-width:440px;"
                          f"text-align:center'><div style='color:#009BDF;font-weight:800;letter-spacing:2px;"
                          f"font-size:12px'>TK-ACCONTI</div><p style='font-size:17px;line-height:1.5'>{testo}</p>"
                          f"</div></body>").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(pagina)))
                self.end_headers()
                self.wfile.write(pagina)

            def log_message(self, *a):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Gestore)
        server.timeout = 0.5
        ritorno = f"http://127.0.0.1:{server.server_address[1]}"
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": cid, "redirect_uri": ritorno, "response_type": "code",
            "scope": f"{PERMESSO} {PERMESSO_CARTELLA} openid email", "code_challenge": sfida, "code_challenge_method": "S256",
            "state": stato, "access_type": "offline", "prompt": "consent select_account"})
        try:
            if not apri_browser(url):
                raise Frase(T("Non riesco ad aprire il browser per collegare Google Drive."))
            fine = time.time() + attesa
            while not risposta and time.time() < fine and not annullato():
                server.handle_request()
        finally:
            server.server_close()
        if not risposta:
            raise Frase(T("Collegamento non completato: riprova."))
        if risposta.get("state") != stato or "code" not in risposta:
            raise Frase(T("Collegamento annullato."))
        stato_http, _, corpo = _http("POST", "https://oauth2.googleapis.com/token", urllib.parse.urlencode({
            "code": risposta["code"], "client_id": cid, "client_secret": segreto, "redirect_uri": ritorno,
            "grant_type": "authorization_code", "code_verifier": verificatore}).encode(),
            {"Content-Type": "application/x-www-form-urlencoded"})
        j = json.loads(corpo or b"{}")
        if stato_http != 200 or not j.get("refresh_token"):
            raise Frase(T("Google non ha dato l'accesso: riprova."))
        if PERMESSO not in j.get("scope", ""):
            raise Frase(T("Per sincronizzare serve il permesso su Google Drive: riprova e lascia la casella spuntata."))
        self.vault.set_secret(self.VOCE, j["refresh_token"])
        with self._lock:
            self._chiave, self._scade = j["access_token"], time.time() + int(j.get("expires_in", 3600)) - 60
            self.permessi = j.get("scope", "")
        return _email_da_id_token(j.get("id_token", ""))

    def scollega(self):
        tok = None
        try:
            tok = self.vault.get_secret(self.VOCE)
        except Exception:
            pass
        if tok:
            try:
                _http("POST", "https://oauth2.googleapis.com/revoke", urllib.parse.urlencode({"token": tok}).encode(),
                      {"Content-Type": "application/x-www-form-urlencoded"}, tempo=15)
            except Exception:
                pass
        try:
            self.vault.delete_secret(self.VOCE)
        except Exception:
            pass
        with self._lock:
            self._chiave, self._scade = None, 0

    def chiave(self, scaduta=None):
        """Chiave del momento, senza finestre. Lancia Frase se bisogna ricollegarsi."""
        with self._lock:
            if scaduta is not None and scaduta == self._chiave:
                self._chiave = None
            if self._chiave and time.time() < self._scade:
                return self._chiave
            try:
                tok = self.vault.get_secret(self.VOCE)
            except Exception:
                tok = None
            if not tok:
                raise Frase(T("Ricollega Google Drive dalle Impostazioni."))
            cid, segreto = _credenziali_client()
            stato, _, corpo = _http("POST", "https://oauth2.googleapis.com/token", urllib.parse.urlencode({
                "refresh_token": tok, "client_id": cid, "client_secret": segreto,
                "grant_type": "refresh_token"}).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
            j = json.loads(corpo or b"{}")
            if stato in (400, 401) and j.get("error") in ("invalid_grant", "unauthorized_client", "invalid_client"):
                raise Frase(T("Ricollega Google Drive dalle Impostazioni."))
            if stato != 200:
                raise ErroreRete(f"token {stato}")
            self._chiave, self._scade = j["access_token"], time.time() + int(j.get("expires_in", 3600)) - 60
            self.permessi = j.get("scope", "")
            return self._chiave


def ha_permesso_cartella(accesso):
    """Se il collegamento ha già il permesso per le cartelle (i collegamenti fatti con altre app potrebbero non averlo)."""
    accesso.chiave()
    if not accesso.permessi:  # chiave presa prima di sapere i permessi: se ne prende una nuova
        accesso.chiave(scaduta=accesso._chiave)
    return PERMESSO_CARTELLA in accesso.permessi


def _email_da_id_token(t):
    try:
        corpo = t.split(".")[1]
        corpo += "=" * (-len(corpo) % 4)
        return json.loads(base64.urlsafe_b64decode(corpo)).get("email", "")
    except Exception:
        return ""


# ───────────────────────── Google Drive ─────────────────────────

class FileNuvola:
    def __init__(self, id, nome, cambiato):
        self.id, self.nome, self.cambiato = id, nome, cambiato


class Drive:
    """Lo spazio di tk-acconti su Google Drive (appDataFolder del progetto tk-acconti: si elencano solo i file «acconti-dati-»)."""

    def __init__(self, accesso, cartella=None, per_cartelle=False):
        """cartella = id della cartella scelta per i dati (None = lo spazio nascosto delle app); per_cartelle =
        serve il permesso delle cartelle anche senza una cartella scelta (per sceglierla)."""
        self.accesso = accesso
        self.cartella = cartella or None
        self.per_cartelle = per_cartelle
        self._chiave = None

    def _manda(self, metodo, url, dati=None, intestazioni=None, tempo=300):
        """Una richiesta; se la chiave è scaduta ne prende un'altra e riprova una volta."""
        for volta in range(2):
            if self._chiave is None:
                self._chiave = self.accesso.chiave()
                if (self.cartella or self.per_cartelle) and not ha_permesso_cartella(self.accesso):
                    raise Frase(T("Ricollega Google Drive dalle Impostazioni: serve il permesso per la cartella scelta."))
                self._chiave = self.accesso.chiave()
            stato, testa, corpo = _http(metodo, url, dati, {"Authorization": f"Bearer {self._chiave}",
                                                             **(intestazioni or {})}, tempo)
            if stato < 300:
                return testa, corpo
            if stato == 401 and volta == 0:
                self._chiave = self.accesso.chiave(scaduta=self._chiave)
                continue
            if b"storageQuotaExceeded" in (corpo or b""):
                raise Frase(T("Lo spazio su Google Drive è finito."))
            raise ErroreRete(f"Drive {stato}")

    def account(self):
        _, corpo = self._manda("GET", "https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)")
        return (json.loads(corpo).get("user") or {}).get("emailAddress", "")

    def elenco(self):
        out, pagina = [], None
        while True:
            q = {"spaces": "drive" if self.cartella else "appDataFolder", "pageSize": "1000",
                 "q": f"name contains '{PREFISSO}'" + (f" and '{self.cartella}' in parents and trashed = false"
                                                       if self.cartella else ""),
                 "fields": "nextPageToken,files(id,name,modifiedTime)"}
            if pagina:
                q["pageToken"] = pagina
            _, corpo = self._manda("GET", _API + "?" + urllib.parse.urlencode(q))
            j = json.loads(corpo)
            for f in j.get("files", []):
                out.append(FileNuvola(f["id"], f["name"], _data_drive(f["modifiedTime"])))
            pagina = j.get("nextPageToken")
            if not pagina:
                return out

    def leggi_testo(self, f):
        _, corpo = self._manda("GET", f"{_API}/{f.id}?alt=media")
        return corpo.decode("utf-8")

    def scarica(self, f, dest):
        _, corpo = self._manda("GET", f"{_API}/{f.id}?alt=media")
        with open(dest, "wb") as fh:
            fh.write(corpo)

    def carica(self, nome, percorso, esistente=None, genitore=None):
        """I dati nella cartella scelta (o nello spazio delle app); la coppia passa genitore="appDataFolder"."""
        peso = os.path.getsize(percorso)
        url = f"{_INVIO}/{esistente.id}?uploadType=resumable" if esistente else f"{_INVIO}?uploadType=resumable"
        meta = {"name": nome}
        if esistente is None:
            meta["parents"] = [genitore or self.cartella or "appDataFolder"]
        testa, _ = self._manda("PATCH" if esistente else "POST", url, json.dumps(meta).encode(),
                               {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(peso)})
        dove = testa.get("Location") or testa.get("location")
        if not dove:
            raise ErroreRete("Drive: invio non iniziato")
        with open(percorso, "rb") as fh:
            self._manda("PUT", dove, fh.read(), {"Content-Length": str(peso)})

    def elimina(self, f):
        self._manda("DELETE", f"{_API}/{f.id}")

    # ── file di servizio nello spazio delle app (coppia-cartella-<app>.json: la cartella scelta) ──
    def elenco_coppia(self):
        out, pagina = [], None
        while True:
            q = {"spaces": "appDataFolder", "pageSize": "1000",
                 "q": "name contains 'presenza-' or name contains 'coppia-'",
                 "fields": "nextPageToken,files(id,name,modifiedTime)"}
            if pagina:
                q["pageToken"] = pagina
            _, corpo = self._manda("GET", _API + "?" + urllib.parse.urlencode(q))
            j = json.loads(corpo)
            out += [f for f in j.get("files", []) if f["name"].startswith(("presenza-", "coppia-"))]
            pagina = j.get("nextPageToken")
            if not pagina:
                return out

    def leggi_coppia(self, f):
        return self._manda("GET", f"{_API}/{f['id']}?alt=media")[1]

    def carica_coppia(self, nome, dati, esistente=None):
        import tempfile
        fd, t = tempfile.mkstemp(prefix="tka-invio-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(dati)
            self.carica(nome, t, FileNuvola(esistente["id"], nome, None) if esistente else None, "appDataFolder")
        finally:
            try:
                os.remove(t)
            except OSError:
                pass

    def elimina_coppia(self, f):
        try:
            self._manda("DELETE", f"{_API}/{f['id']}")
            return True
        except ErroreRete as e:
            if str(e).endswith("404"):
                return False
            raise

    # ── la cartella dei dati nel Drive dell'utente (come drive.dart delle app) ──
    def cartelle(self):
        """Le cartelle create da tk-acconti (col permesso leggero si vedono solo quelle): [(id, nome)]."""
        out, pagina = [], None
        while True:
            q = {"spaces": "drive", "pageSize": "1000", "orderBy": "name",
                 "q": f"mimeType = '{TIPO_CARTELLA}' and trashed = false", "fields": "nextPageToken,files(id,name)"}
            if pagina:
                q["pageToken"] = pagina
            _, corpo = self._manda("GET", _API + "?" + urllib.parse.urlencode(q))
            j = json.loads(corpo)
            out += [(f["id"], f["name"]) for f in j.get("files", [])]
            pagina = j.get("nextPageToken")
            if not pagina:
                return out

    def crea_cartella(self, nome):
        """Una cartella nuova in «Il mio Drive»: (id, nome)."""
        _, corpo = self._manda("POST", _API + "?fields=id,name",
                               json.dumps({"name": nome, "mimeType": TIPO_CARTELLA}).encode(),
                               {"Content-Type": "application/json; charset=UTF-8"})
        j = json.loads(corpo)
        return j["id"], j["name"]

    def leggi_scelta(self, app):
        """La cartella scelta per app (coppia-cartella-<app>.json nello spazio delle app, la leggono tutti i suoi
        dispositivi, telefoni e computer): (id, nome) oppure None."""
        f = next((f for f in self.elenco_coppia() if f["name"] == f"coppia-cartella-{app}.json"), None)
        if f is None:
            return None
        try:
            j = json.loads(self.leggi_coppia(f).decode("utf-8"))
            return str(j.get("id") or ""), str(j.get("nome") or "")
        except (ValueError, AttributeError):
            return None

    def scrivi_scelta(self, app, cid, nome):
        f = next((f for f in self.elenco_coppia() if f["name"] == f"coppia-cartella-{app}.json"), None)
        self.carica_coppia(f"coppia-cartella-{app}.json", json.dumps(
            {"formato": 1, "id": cid, "nome": nome, "quando": int(time.time() * 1000)}, ensure_ascii=False).encode("utf-8"), f)


def _data_drive(t):
    t = t.replace("Z", "+00:00")
    t = re.sub(r"\.(\d{1,6})\d*", lambda m: "." + m.group(1).ljust(6, "0"), t)
    return datetime.fromisoformat(t)


# ───────────────────────── sincronizzatore ─────────────────────────

# Le cancellazioni si ricordano per un anno, poi si dimenticano (come durataEliminati dell'app).
DURATA_ELIMINATI = 365 * 24 * 3600 * 1000


def _dart_testo(v):
    """'$v' di Dart: null → '', true → 'true', 5.0 → '5.0'."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return _dart_double(v)
    return str(v)


def _dart_double(v):
    """toString() di un double Dart: 1500.0 → «1500.0», 0.1 → «0.1», 1e21 → «1e+21»."""
    if v != v:
        return "NaN"
    if v in (float("inf"), float("-inf")):
        return "Infinity" if v > 0 else "-Infinity"
    if v == int(v) and abs(v) < 1e21:
        return f"{int(v)}.0"
    t = repr(v)
    if "e" in t:
        m, e = t.split("e")
        e = int(e)
        t = f"{m}e{'+' if e >= 0 else '-'}{abs(e)}"
    return t


def _dart_json(v):
    """jsonEncode di Dart (compatto, caratteri non ASCII così come sono, double sempre col punto)."""
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(str(k), ensure_ascii=False) + ":" + _dart_json(x) for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_dart_json(x) for x in v) + "]"
    if isinstance(v, float):
        return _dart_double(v)
    return json.dumps(v, ensure_ascii=False)


def _confronta(a, b):
    """compareTo di Dart sulle stringhe (unità UTF-16)."""
    x, y = a.encode("utf-16-be"), b.encode("utf-16-be")
    return (x > y) - (x < y)


def _n(v):
    """_n dell'app: numero → intero, altrimenti int.tryParse del testo (0 se non è un intero)."""
    if isinstance(v, bool):
        return 0
    if isinstance(v, (int, float)):
        return int(v)
    t = _dart_testo(v).strip()
    return int(t) if re.fullmatch(r"[+-]?\d+", t) else 0


_s = _dart_testo


def _lista(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _nome(v):
    return re.sub(r"\s+", " ", _s(v).strip().lower())


def _vincente(x, y):
    """Il più recente dei due; a parità di data vince sempre lo stesso su tutti i dispositivi."""
    ux, uy = _n(x.get("updatedAt")), _n(y.get("updatedAt"))
    if ux != uy:
        return x if ux > uy else y
    return x if _confronta(_dart_json(x), _dart_json(y)) >= 0 else y


def _unisci_lista(a, b, somiglia, figli=None, alias=None):
    """Due elenchi di schede: stesso id = stessa scheda. Al primo allineamento due schede con id diversi sono la stessa
    se somiglia() dà lo stesso risultato e nessuno dei due id compare dall'altra parte: resta l'id più piccolo."""
    ids_a = {_s(r.get("id")) for r in a}
    ids_b = {_s(r.get("id")) for r in b}
    out = [dict(r) for r in a]
    indice = {}
    for i, r in enumerate(out):
        indice[_s(r.get("id"))] = i
    abbinati = set()
    for y in b:
        id_ = _s(y.get("id"))
        if not id_:
            continue
        i = indice.get(id_)
        if i is None:
            s = somiglia(y)
            if s:
                for j, xr in enumerate(out):
                    xid = _s(xr.get("id"))
                    if j in abbinati or xid not in ids_a or xid in ids_b:
                        continue
                    if somiglia(xr) == s:
                        i = j
                        break
        if i is None:
            out.append(dict(y))
            indice[id_] = len(out) - 1
            continue
        x = out[i]
        xid = _s(x.get("id"))
        canonico = xid if _confronta(xid, id_) <= 0 else id_
        if xid != id_:
            abbinati.add(i)
            if alias is not None:
                alias[id_ if xid == canonico else xid] = canonico
        r = {**_vincente(x, y), "id": canonico}
        if figli is not None:
            r = figli(r, x, y)
        out[i] = r
        indice[canonico] = i
        indice[id_] = i
    return out


def _somiglia_acconto(r):
    v = r.get("importo")
    v = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
    return f"{_dart_double(v)}|{_s(r.get('data'))}"


def _unisci_due(a, b):
    alias = {}
    segnalatori = _unisci_lista(_lista(a.get("segnalatori")), _lista(b.get("segnalatori")),
                                somiglia=lambda r: _nome(r.get("nome")), alias=alias)

    def segnalatore(id_):
        s = _s(id_)
        giri = 0
        while s in alias and giri < 20:
            s = alias[s]
            giri += 1
        return s

    def acconti(unito, x, y):
        unito["acconti"] = _unisci_lista(_lista(x.get("acconti")), _lista(y.get("acconti")), somiglia=_somiglia_acconto)
        return unito

    def siti(unito, x, y):
        unito["siti"] = _unisci_lista(_lista(x.get("siti")), _lista(y.get("siti")),
                                      somiglia=lambda r: f"{_nome(r.get('nome'))}|{_nome(r.get('url'))}", figli=acconti)
        return unito

    clienti = _unisci_lista(_lista(a.get("clienti")), _lista(b.get("clienti")),
                            somiglia=lambda r: _nome(r.get("nome")), figli=siti)
    for c in clienti:
        for s in _lista(c.get("siti")):
            if _s(s.get("segnalatoreId")):
                s["segnalatoreId"] = segnalatore(s.get("segnalatoreId"))
    eliminati = {}
    for e in _lista(a.get("eliminati")) + _lista(b.get("eliminati")):
        k = f"{_s(e.get('tipo'))}:{_s(e.get('id'))}"
        if _n(e.get("at")) > _n((eliminati.get(k) or {}).get("at")):
            eliminati[k] = {"tipo": _s(e.get("tipo")), "id": _s(e.get("id")), "at": _n(e.get("at"))}
    return {"clienti": clienti, "segnalatori": segnalatori, "eliminati": list(eliminati.values())}


def _ordina(lista, chiave):
    import functools
    return sorted(lista, key=functools.cmp_to_key(lambda x, y: _confronta(chiave(x), chiave(y))))


def unisci_documenti(documenti, ora=None):
    """Unisce i documenti di più dispositivi e toglie quello che è stato eliminato dopo la sua ultima modifica.
    Il risultato non dipende dall'ordine dei documenti (unisciDocumenti dell'app)."""
    unito = {"clienti": [], "segnalatori": [], "eliminati": []}
    for d in json.loads(json.dumps(documenti)):  # copie: l'unione modifica le schede
        unito = _unisci_due(unito, d)
    limite = (ora if ora is not None else adesso()) - DURATA_ELIMINATI
    eliminati = _ordina([e for e in _lista(unito["eliminati"]) if _n(e.get("at")) >= limite and _s(e.get("id"))],
                        lambda e: f"{_s(e.get('tipo'))}:{_s(e.get('id'))}")
    quando = {f"{_s(e.get('tipo'))}:{_s(e.get('id'))}": _n(e.get("at")) for e in eliminati}

    def vivo(tipo, r):
        return quando.get(f"{tipo}:{_s(r.get('id'))}", -1) < _n(r.get("updatedAt"))

    segnalatori = _ordina([s for s in _lista(unito["segnalatori"]) if vivo("segnalatore", s)], lambda r: _s(r.get("id")))
    clienti = []
    for c in _lista(unito["clienti"]):
        if not vivo("cliente", c):
            continue
        nuovi = []
        for s in _lista(c.get("siti")):
            if vivo("sito", s):
                s["acconti"] = [x for x in _lista(s.get("acconti")) if vivo("acconto", x)]
                nuovi.append(s)
        c["siti"] = nuovi
        clienti.append(c)
    clienti = _ordina(clienti, lambda r: _s(r.get("id")))
    return {"clienti": clienti, "segnalatori": segnalatori, "eliminati": eliminati}


class SincroAcconti:
    """Un giro di sincronizzazione (SincroAcconti dell'app). nuvola: Drive o, nelle prove, una finta; mem: le
    Impostazioni (drive_letti, drive_impronta, salva_drive_letti)."""

    def __init__(self, archivio, mem, nuvola, dispositivo, temp):
        self.a, self.mem, self.nuvola, self.dispositivo, self.temp = archivio, mem, nuvola, dispositivo, temp
        self.altri = 0
        self.ultimo_altri = None

    @property
    def mio_file(self):
        return f"{PREFISSO}{self.dispositivo}.json"

    def esegui(self):
        """Un giro completo. Restituisce True se qui è cambiato qualcosa durante il giro (va rimandato)."""
        inizio = adesso()
        files = self.nuvola.elenco()
        degli_altri = [f for f in files if f.nome.startswith(PREFISSO) and f.nome != self.mio_file]
        self.altri = len(degli_altri)
        self.ultimo_altri = max((f.cambiato for f in degli_altri), default=None)
        letti = self.mem.drive_letti
        remoti = []
        for f in degli_altri:
            if letti.get(f.nome) == _ms(f.cambiato):  # già unito così com'è
                continue
            m = json.loads(self.nuvola.leggi_testo(f))
            # una versione futura dell'app: non la capisco, quindi non tocco niente
            if not isinstance(m, dict) or m.get("app") != _APP or m.get("formato") != _FORMATO \
                    or isinstance(m.get("formato"), bool):
                raise Frase(T("Aggiorna tk-acconti: un altro dispositivo ha una versione più nuova."))
            remoti.append(dict(m.get("dati") or {}))
        ancora = False
        if remoti:
            unito = unisci_documenti([self.a.documento(self.a.tracce())] + remoti, ora=inizio)
            ancora = self.a.applica(unito, inizio)

        testo = _dart_json({"app": _APP, "formato": _FORMATO, "dati": self.a.documento(self.a.tracce())})
        impronta = hashlib.sha256(testo.encode("utf-8")).hexdigest()
        esistente = next((f for f in files if f.nome == self.mio_file), None)
        if esistente is None or impronta != self.mem.drive_impronta:
            mio = os.path.join(self.temp, self.mio_file)
            with open(mio, "w", encoding="utf-8", newline="") as fh:
                fh.write(testo)
            try:
                self.nuvola.carica(self.mio_file, mio, esistente=esistente)
            finally:
                try:
                    os.remove(mio)
                except OSError:
                    pass
        self.mem.salva_drive_letti({f.nome: _ms(f.cambiato) for f in degli_altri}, impronta)
        return ancora

    def svuota(self):
        """Elimina quello che tk-acconti tiene online (solo i suoi file: lo spazio è quello di tk-acconti su telefoni e computer)."""
        for f in self.nuvola.elenco():
            if f.nome.startswith(PREFISSO):
                self.nuvola.elimina(f)
        self.mem.salva_drive_letti({}, "")


def _ms(d):
    return int(d.timestamp() * 1000) if d is not None else 0

"""Percorsi, impostazioni e piccole utilità di sistema (Windows, Mac e Linux)."""
import json
import os
import sys

from tkacconti import APP_TITLE
from tkacconti import tk_linux  # libreria comune dei software TK (su Windows e Mac non fa niente)

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")
LINUX_DESKTOP_ID = "tk-acconti"  # nome del file .desktop = app_id della finestra su Wayland (icona nella barra)


def mac_bundle_path():
    """Percorso di «tk-acconti.app» se il programma gira dal bundle macOS."""
    exe = os.path.abspath(sys.executable)
    marker = ".app/Contents/MacOS/"
    i = exe.find(marker)
    return exe[:i + 4] if i >= 0 else None


def is_installed():
    """True se gira dal pacchetto (Windows: cartella «app» con il Python incluso; Mac: bundle .app;
    Linux: file AppImage)."""
    if IS_MAC:
        return bool(getattr(sys, "frozen", False) and mac_bundle_path())
    if IS_LINUX:
        return bool(tk_linux.appimage_path())
    bundled = os.path.join(APP_ROOT, "python")
    return os.path.isfile(os.path.join(bundled, "pythonw.exe")) and \
        os.path.normcase(os.path.abspath(sys.base_prefix)) == os.path.normcase(bundled)


def _writable_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".prova")
        open(probe, "w").close()
        os.remove(probe)
        return True
    except OSError:
        return False


# versione del Microsoft Store: cartella dei dati ripresa dalla versione del sito al primo avvio («» = nessuna)
DATI_RIPRESI = ""


def _dati_del_sito():
    """Cartelle «Dati» della versione scaricata dal sito (installata o portatile nel posto di riserva)."""
    candidati = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-acconti") as k:
            candidati.append(os.path.join(winreg.QueryValueEx(k, "InstallLocation")[0], "Dati"))
    except OSError:
        pass
    locale = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    candidati.append(os.path.join(locale, "Programs", APP_TITLE, "Dati"))
    candidati.append(os.path.join(os.path.expanduser("~"), "Documents", APP_TITLE))
    return candidati


def _riprendi_dal_sito(dove):
    """Primo avvio della versione dello Store: copia i dati di quella del sito (che restano dove sono). Il computer
    prende un nome nuovo per Google Drive, così le due versioni non si pestano i piedi se restano installate tutte e
    due."""
    global DATI_RIPRESI
    import shutil
    if os.path.exists(os.path.join(dove, "tk_acconti.db")):
        return
    for c in _dati_del_sito():
        if not os.path.isfile(os.path.join(c, "tk_acconti.db")):
            continue
        try:
            shutil.copytree(c, dove, dirs_exist_ok=True, ignore=shutil.ignore_patterns("tmp", "*.log", "*.nuovo"))
            f = os.path.join(dove, "impostazioni.json")
            if os.path.isfile(f):
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
                for k in ("dispositivo", "drive_letti", "drive_impronta", "available", "last_check", "skip_version"):
                    d.pop(k, None)
                with open(f, "w", encoding="utf-8") as fh:
                    json.dump(d, fh, ensure_ascii=False, indent=1)
            DATI_RIPRESI = c
        except (OSError, ValueError):
            pass
        return


_STORE = []


def _cartella_store():
    """Versione del Microsoft Store: i dati nella cartella dell'app che Windows le riserva
    (%LOCALAPPDATA%\\Packages\\<pacchetto>\\LocalState\\Dati): vera, apribile da Esplora file, mai virtualizzata."""
    if not _STORE:
        from tkacconti.store import da_store, famiglia
        path = ""
        if IS_WIN and da_store() and famiglia():
            locale = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
            path = os.path.join(locale, "Packages", famiglia(), "LocalState", "Dati")
            os.makedirs(path, exist_ok=True)
            _riprendi_dal_sito(path)
        _STORE.append(path)
    return _STORE[0]


def data_dir():
    """Clienti, progetti, acconti, segnalatori e impostazioni. Windows: «Dati» accanto ad «app». Mac: Application Support.
    Linux: ~/.local/share/tk-acconti. Gli aggiornamenti non la toccano. TKACCONTI_DATA la sostituisce (test).
    Microsoft Store: la cartella privata dell'app (vedi _cartella_store)."""
    if os.environ.get("TKACCONTI_DATA"):
        path = os.environ["TKACCONTI_DATA"]
    elif IS_WIN and _cartella_store():
        path = _cartella_store()
    elif IS_MAC:
        path = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_TITLE)
    elif IS_LINUX:
        path = tk_linux.cartella_dati(APP_TITLE)
    else:
        base = os.path.dirname(APP_ROOT) if is_installed() else APP_ROOT
        path = os.path.join(base, "Dati")
    if not _writable_dir(path):
        path = os.path.join(os.path.expanduser("~"), "Documents", APP_TITLE)
        os.makedirs(path, exist_ok=True)
    return path


def log_dir():
    return data_dir()


def cartella_licenze():
    """Cartella «licenze» del pacchetto: Windows accanto a run.py (cartella «app»), Mac in
    Contents/Resources/licenze, Linux dentro l'AppImage (_internal/licenze); da sorgente quella del repo."""
    candidati = [os.path.join(APP_ROOT, "licenze")]
    if getattr(sys, "_MEIPASS", None):
        candidati.append(os.path.join(sys._MEIPASS, "licenze"))
    bundle = mac_bundle_path()
    if bundle:
        candidati.append(os.path.join(bundle, "Contents", "Resources", "licenze"))
    for c in candidati:
        if os.path.isdir(c):
            return c
    return candidati[0]


def cartella_documenti_utente():
    """Dove proporre il salvataggio delle copie di sicurezza."""
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    if IS_LINUX:
        docs = tk_linux.cartella_utente("DOCUMENTS") or docs  # «Documenti» nella lingua dell'utente
    return docs if os.path.isdir(docs) else os.path.expanduser("~")


def apri_percorso(path):
    """Apre un file o una cartella con il programma del sistema. Falso se non riesce."""
    import subprocess
    try:
        if IS_WIN:
            os.startfile(path)
        elif IS_MAC:
            subprocess.Popen(["open", path])
        else:
            tk_linux.apri(path)  # xdg-open con l'ambiente pulito (senza le librerie del pacchetto)
        return True
    except Exception:
        return False


def install_linux_menu():
    """Linux: voce «tk-acconti» nel menu delle applicazioni con l'icona (si corregge da sola se l'AppImage
    viene spostato, sparisce se viene cancellato)."""
    from tkacconti.lingua import T  # qui: lingua.py legge le impostazioni da questo modulo
    icon = os.path.join(getattr(sys, "_MEIPASS", APP_ROOT), "assets", "tk-acconti-512.png")
    return tk_linux.installa_menu(LINUX_DESKTOP_ID, APP_TITLE,
                                  T("Acconti dei clienti e provvigioni dei segnalatori (TecnikGeek)"), "Office;Finance;", icon,
                                  nome_generico=T("Acconti e incassi"),
                                  parole="acconti;clienti;progetti;incassi;segnalatori;provvigioni;whatsapp;")


class Settings:
    """Impostazioni in un file JSON nella cartella dei dati."""

    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "impostazioni.json")
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                self.data = json.load(fh)
        except Exception:
            self.data = {}

    def value(self, key, default=None):
        return self.data.get(key, default)

    def setValue(self, key, value):
        self.data[key] = value
        tmp = self.path + ".nuovo"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass


def create_desktop_shortcut():
    """Icona «tk-acconti» sul Desktop. Niente PowerShell: con il Controllo intelligente delle app non potrebbe
    creare collegamenti (IShellLink dal processo Python, vedi collegamenti.py)."""
    if not IS_WIN:
        raise RuntimeError("disponibile solo su Windows")
    import ctypes
    from tkacconti import collegamenti
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)  # Desktop dell'utente
    exe = os.path.join(APP_ROOT, "python", "pythonw.exe")
    if not os.path.isfile(exe):
        exe = sys.executable
    lnk = os.path.join(buf.value, APP_TITLE + ".lnk")
    collegamenti.scrivi(lnk, exe, f'"{os.path.join(APP_ROOT, "run.py")}"', APP_ROOT,
                        "Acconti dei clienti e provvigioni dei segnalatori", os.path.join(APP_ROOT, "assets", "tk-acconti.ico"))
    return lnk

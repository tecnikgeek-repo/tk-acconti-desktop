"""Windows, versione scaricata dal sito: rimozione silenziosa dopo il passaggio al Microsoft Store (tk_passa_store).

Toglie solo il programma: cartella «app», collegamenti nel menu Start e sul desktop, voce in «App installate» e
«Disinstalla tk-acconti.cmd». La cartella «Dati» (clienti, progetti, acconti, impostazioni) e %APPDATA%\\tk-acconti
restano dove sono: la versione dello Store li riprende da lì al primo avvio.
"""
import ctypes
import os
import subprocess
from ctypes import byref, wintypes

from tkacconti import APP_TITLE
from tkacconti.util import APP_ROOT, IS_WIN, is_installed

CHIAVE = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + APP_TITLE
SENZA_FINESTRA = 0x08000000
STACCATO = 0x00000008


def _radice():
    """Cartella dell'installazione (quella che contiene «app» e «Dati»)."""
    return os.path.dirname(APP_ROOT)


def installata():
    """True se questa copia è quella installata (voce in «App installate» che punta qui), False se è portatile."""
    if not IS_WIN or not is_installed():
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE) as k:
            dove = winreg.QueryValueEx(k, "InstallLocation")[0]
    except OSError:
        return False
    return bool(dove) and os.path.normcase(os.path.abspath(dove)) == os.path.normcase(os.path.abspath(_radice()))


def _cartella_speciale(csidl):
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
    return buf.value


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def _chiudi_altre_copie(cartella):
    """Chiude le altre finestre di tk-acconti aperte da questa cartella (non questa: si chiude da sola)."""
    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.OpenProcess.restype = wintypes.HANDLE
    prefisso = os.path.normcase(os.path.abspath(cartella)).rstrip("\\") + "\\"
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return
    pids = []
    try:
        e = _PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, byref(e))
        while ok:
            if e.th32ProcessID != os.getpid():
                h = k32.OpenProcess(0x1000, False, e.th32ProcessID)  # PROCESS_QUERY_LIMITED_INFORMATION
                if h:
                    buf = ctypes.create_unicode_buffer(1024)
                    n = wintypes.DWORD(1024)
                    if k32.QueryFullProcessImageNameW(h, 0, buf, byref(n)) and \
                            os.path.normcase(buf.value).startswith(prefisso):
                        pids.append(e.th32ProcessID)
                    k32.CloseHandle(h)
            ok = k32.Process32NextW(snap, byref(e))
    finally:
        k32.CloseHandle(snap)
    for pid in pids:
        h = k32.OpenProcess(0x0001 | 0x00100000, False, pid)  # TERMINATE | SYNCHRONIZE
        if h:
            k32.TerminateProcess(h, 0)
            k32.WaitForSingleObject(h, 4000)
            k32.CloseHandle(h)


def _script(radice):
    app = os.path.join(radice, "app")
    via = os.path.join(radice, "app.via")
    lnk = APP_TITLE + ".lnk"
    righe = [
        "@echo off",
        "rem tk-acconti passa al Microsoft Store: tolgo la versione del sito, i dati in \"Dati\" restano",
        # la cartella «app» si sposta solo quando nessun suo file è più in uso, cioè quando tk-acconti si è chiuso
        # del tutto (anche dopo l'ultima sincronizzazione con Google Drive): niente programma tolto a metà
        f'if exist "{via}" rd /s /q "{via}" 2>nul',  # avanzo di un tentativo precedente
        "set N=0",
        ":aspetta",
        "ping 127.0.0.1 -n 2 >nul",
        f'move "{app}" "{via}" >nul 2>nul',
        "if not errorlevel 1 goto chiuso",
        "set /a N+=1",
        "if %N% LSS 90 goto aspetta",
        "goto fine",  # ancora aperto dopo un minuto e mezzo: non tolgo niente, al prossimo avvio si riprova
        ":chiuso",
        f'rd /s /q "{via}" 2>nul',
        f'del /f /q "{os.path.join(_cartella_speciale(0x0002), lnk)}" 2>nul',  # menu Start dell'utente
        f'del /f /q "{os.path.join(_cartella_speciale(0x0010), lnk)}" 2>nul',  # desktop dell'utente
        f'del /f /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\{lnk}" 2>nul',
        f'del /f /q "%USERPROFILE%\\Desktop\\{lnk}" 2>nul',
        f'del /f /q "{os.path.join(radice, lnk)}" 2>nul',
        f'del /f /q "{os.path.join(radice, "Disinstalla " + APP_TITLE + ".cmd")}" 2>nul',
        f'reg delete "HKCU\\{CHIAVE}" /f >nul 2>nul',
        f'rd "{radice}" 2>nul',  # solo se vuota: con dentro «Dati» resta
        ":fine",
        '(goto) 2>nul & del /f /q "%~f0"',
    ]
    return "\r\n".join(righe) + "\r\n"


def togli_in_silenzio():
    """Passaggio al Microsoft Store: come la disinstallazione, ma senza domande né avvisi. Mai i dati."""
    if not installata():
        return
    radice = _radice()
    _chiudi_altre_copie(os.path.join(radice, "app"))
    testo = _script(radice)
    percorso = os.path.join(os.environ.get("TEMP") or os.path.expanduser("~"), "tk-passa-store-tk-acconti.cmd")
    try:  # cmd legge i file .cmd nella codifica della console (OEM)
        dati = testo.encode("oem")
    except UnicodeEncodeError:
        dati = ("@chcp 65001 >nul\r\n" + testo).encode("utf-8")
    with open(percorso, "wb") as fh:
        fh.write(dati)
    # riga di comando intera (non una lista): con /s cmd toglie solo le virgolette esterne
    subprocess.Popen(f'cmd.exe /d /s /c ""{percorso}""', cwd=os.environ.get("TEMP", "C:\\"),
                     creationflags=SENZA_FINESTRA | STACCATO, close_fds=True)

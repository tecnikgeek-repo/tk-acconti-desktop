@echo off
rem Avvia tk-acconti (nessuna installazione). Note, documenti e impostazioni stanno nella cartella "Dati".
start "" "%~dp0app\python\pythonw.exe" "%~dp0app\run.py" %*

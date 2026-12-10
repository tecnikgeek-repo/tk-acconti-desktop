"""Impostazioni di tk-acconti per computer: solo quello che serve alla sincronizzazione con Google Drive
(come la parte Drive di impostazioni.dart dell'app)."""
import json
import secrets


class Impostazioni:
    def __init__(self, settings):
        self.s = settings

    def value(self, k, predefinito=None):
        return self.s.value(k, predefinito)

    def setValue(self, k, v):
        self.s.setValue(k, v)

    # ── Google Drive ──
    @property
    def dispositivo(self):
        """Nome casuale di questo computer, per il suo file su Drive (come sul telefono)."""
        d = self.s.value("dispositivo", "") or ""
        if not d:
            d = secrets.token_hex(8)
            self.s.setValue("dispositivo", d)
        return d

    @property
    def drive(self):
        v = self.s.value("drive", False)
        return v is True or str(v).lower() == "true"

    @property
    def drive_account(self):
        return self.s.value("drive_account", "") or ""

    def imposta_drive(self, si, account=""):
        self.s.setValue("drive", bool(si))
        self.s.setValue("drive_account", account if si else "")
        self.salva_drive_letti({}, "")
        if not si:
            for k in ("drive_ultima", "drive_altri", "drive_ultimo_altri"):
                self.s.setValue(k, 0)
            for k in ("drive_cartella", "drive_cartella_nome"):  # resta scelta nello spazio Google per gli altri
                self.s.setValue(k, "")

    @property
    def drive_letti(self):
        """File degli altri dispositivi già uniti (nome → data di modifica)."""
        try:
            return {str(k): int(v) for k, v in json.loads(self.s.value("drive_letti", "{}") or "{}").items()}
        except (TypeError, ValueError, AttributeError):
            return {}

    @property
    def drive_impronta(self):
        return self.s.value("drive_impronta", "") or ""

    def salva_drive_letti(self, letti, impronta):
        self.s.setValue("drive_letti", json.dumps(letti))
        self.s.setValue("drive_impronta", impronta)

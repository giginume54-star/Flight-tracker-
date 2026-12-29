"""Cererea de date rulează separat, ca fereastra să nu înghețe.

O cerere pe internet poate dura secunde întregi. Dacă ar rula în firul
principal, butoanele și harta nu ar mai răspunde în acest timp.
"""
from PySide6.QtCore import QThread, Signal

from services.analysis import find_alerts
from services.opensky_source import DataSourceError


class FetchThread(QThread):
    # Semnalele trimit rezultatul înapoi către fereastra principală.
    succeeded = Signal(object, object, object)      # sursa, stările, alertele
    failed = Signal(object, str, int)               # sursa, mesaj, secunde de așteptat

    def __init__(self, source, alert_distance_nm, parent=None):
        super().__init__(parent)
        self.source = source
        self.alert_distance_nm = alert_distance_nm

    def run(self):
        """Apelată automat de start(), în firul separat."""
        try:
            states = self.source.fetch()
            alerts = find_alerts(states, self.alert_distance_nm)
            self.succeeded.emit(self.source, states, alerts)
        except DataSourceError as error:
            self.failed.emit(self.source, str(error), error.retry_after)
        except Exception as error:      # orice altceva: mesaj, nu blocaj
            self.failed.emit(self.source, f"Eroare neașteptată: {error}", 0)

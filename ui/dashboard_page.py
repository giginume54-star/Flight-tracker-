"""Dashboard: situația traficului pe scurt."""
import time

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from models.flight_state import format_value
from services.analysis import flight_phase
from services.reference_data import airline_name
from services.statistics import average
from ui.widgets import Card, Table, make_label


class DashboardPage(QWidget):
    aircraft_chosen = Signal(str)

    def __init__(self):
        super().__init__()
        self.flying = Card("aeronave în aer")
        self.altitude = Card("altitudine medie")
        self.speed = Card("viteză medie")
        self.flights = Card("zboruri în ultimele 24 h")
        self.alerts = Card("alerte active")
        cards = QHBoxLayout()
        for card in (self.flying, self.altitude, self.speed, self.flights, self.alerts):
            cards.addWidget(card)
        self.table = Table(["Callsign", "Companie", "Altitudine", "Viteză", "Direcție", "Fază"])
        self.table.cellDoubleClicked.connect(
            lambda row, column: self.aircraft_chosen.emit(self.table.key_at(row)))
        layout = QVBoxLayout(self)
        layout.addWidget(make_label("Dashboard", "title"))
        layout.addLayout(cards)
        layout.addWidget(make_label("Dublu clic pe un rând pentru a vedea aeronava pe hartă.",
                                    "muted"))
        layout.addWidget(self.table)

    def refresh(self, states, alerts, database):
        flying = [state for state in states if not state.on_ground]
        self.flying.set_value(str(len(flying)))
        self.altitude.set_value(format_value(average([s.altitude_ft for s in flying]), "ft"))
        self.speed.set_value(format_value(average([s.speed_kt for s in flying]), "kt"))
        self.flights.set_value(str(database.count_flights_since(time.time() - 86400)))
        self.alerts.set_value(str(len(alerts)))
        flying.sort(key=lambda state: state.callsign)
        self.table.fill([(s.icao24, [
            s.callsign or s.icao24, airline_name(s.callsign),
            format_value(s.altitude_ft, "ft"), format_value(s.speed_kt, "kt"),
            format_value(s.heading, "°"), flight_phase(s)]) for s in flying])

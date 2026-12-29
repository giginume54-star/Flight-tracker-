"""Alerts: apropieri între aeronave și coduri de urgență."""
from datetime import datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ui.widgets import Table, make_label


class AlertsPage(QWidget):
    aircraft_chosen = Signal(str)
    scenario_requested = Signal()

    def __init__(self):
        super().__init__()
        self.scenario_button = QPushButton("Simulează un incident")
        self.scenario_button.clicked.connect(lambda: self.scenario_requested.emit())
        top = QHBoxLayout()
        top.addWidget(make_label("Alerts", "title"), 1)
        top.addWidget(self.scenario_button)
        self.table = Table(["Început", "Ultima dată", "Tip", "Detalii", "Distanță minimă"])
        self.table.cellDoubleClicked.connect(
            lambda row, column: self.aircraft_chosen.emit(self.table.key_at(row)))
        note = make_label("Calcule cu scop educativ, nu un sistem de siguranță. "
                          "Dublu clic pentru a vedea aeronava pe hartă.", "muted")
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(note)
        layout.addWidget(self.table)

    def refresh(self, database):
        rows = []
        for alert in database.recent_alerts():
            distance = alert["min_distance_km"]
            rows.append((alert["icao24_a"], [
                self.format_time(alert["first_seen"]), self.format_time(alert["last_seen"]),
                alert["kind"], alert["message"],
                "-" if distance is None else f"{distance / 1.852:.1f} NM"]))
        self.table.fill(rows)

    @staticmethod
    def format_time(timestamp):
        return datetime.fromtimestamp(timestamp).strftime("%d.%m %H:%M:%S")

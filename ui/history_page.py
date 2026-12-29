"""Flight History: zborurile salvate, reluarea lor și exportul în CSV."""
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QPushButton,
                               QSlider, QSplitter, QVBoxLayout, QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from models.flight_state import FlightState
from services.export import export_track_csv
from services.replay import position_at
from services.charts import draw_profile
from ui.map_widget import MapWidget
from ui.widgets import Table, make_label

REPLAY_STEPS = 1000         # poziții pe bara de derulare
REPLAY_INTERVAL_MS = 100    # 10 cadre pe secundă
REPLAY_SECONDS = 15         # durata reluării, oricât de lung e zborul


def format_time(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%d.%m %H:%M")


class HistoryPage(QWidget):
    def __init__(self):
        super().__init__()
        self.database = None
        self.track = []
        self.callsign = ""
        self.cursors = []
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Caută callsign, ICAO24, înmatriculare sau cod aeroport")
        self.search_box.textChanged.connect(self.update_table)
        self.table = Table(["Callsign", "Aeronavă", "Rută", "Prima poziție",
                            "Ultima poziție", "Nr. poziții"])
        self.table.cellClicked.connect(self.show_flight)

        self.map = MapWidget()
        self.canvas = FigureCanvasQTAgg(Figure(layout="constrained"))
        self.canvas.setFixedHeight(220)
        self.play_button = QPushButton("Redă")
        self.play_button.clicked.connect(self.toggle_replay)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, REPLAY_STEPS)
        self.slider.valueChanged.connect(self.show_moment)
        self.clock = make_label("--:--")
        export_button = QPushButton("Exportă CSV")
        export_button.clicked.connect(self.export_csv)
        self.timer = QTimer(self)
        self.timer.setInterval(REPLAY_INTERVAL_MS)
        self.timer.timeout.connect(self.advance)

        controls = QHBoxLayout()
        for widget in (self.play_button, self.slider, self.clock, export_button):
            controls.addWidget(widget)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self.map, 1)
        right_layout.addLayout(controls)
        right_layout.addWidget(self.canvas)
        splitter = QSplitter()          # utilizatorul poate trage de separator
        splitter.addWidget(self.table)
        splitter.addWidget(right)
        splitter.setSizes([550, 550])
        layout = QVBoxLayout(self)
        layout.addWidget(make_label("Flight History", "title"))
        layout.addWidget(self.search_box)
        layout.addWidget(make_label("Clic pe un zbor pentru a-l relua.", "muted"))
        layout.addWidget(splitter, 1)

    def refresh(self, database):
        self.database = database
        self.set_track([], "")
        self.update_table()

    def update_table(self):
        if self.database is None:
            return
        rows = []
        for flight in self.database.search_flights(self.search_box.text()):
            route = f"{flight['origin']} → {flight['destination']}" if flight["origin"] else "-"
            rows.append((flight["id"], [
                flight["callsign"] or "-",
                flight["registration"] or flight["aircraft_icao24"].upper(), route,
                format_time(flight["first_seen"]), format_time(flight["last_seen"]),
                flight["positions"]]))
        self.table.fill(rows)

    # ---------- Reluarea ----------

    def show_flight(self, row, column):
        callsign = self.table.item(row, 0).text()
        self.set_track(self.database.flight_track(self.table.key_at(row)), callsign)

    def set_track(self, track, callsign):
        self.stop_replay()
        self.track, self.callsign = track, callsign
        self.cursors = draw_profile(self.canvas.figure, track)
        self.canvas.draw_idle()
        self.map.show_path([(p["latitude"], p["longitude"]) for p in track])
        self.slider.setValue(0)
        self.show_moment()

    def show_moment(self):
        """Mută avionul și cursorul graficului la momentul ales pe bară."""
        if not self.track:
            self.map.set_data([], {})
            self.clock.setText("--:--")
            return
        start, end = self.track[0]["timestamp"], self.track[-1]["timestamp"]
        moment = start + (end - start) * self.slider.value() / REPLAY_STEPS
        point = position_at(self.track, moment)
        plane = FlightState(
            icao24="reluare", callsign=self.callsign,
            latitude=point["latitude"], longitude=point["longitude"],
            altitude_m=point["altitude"], velocity_ms=point["velocity"],
            heading=point["heading"], vertical_rate_ms=None, on_ground=False,
            timestamp=int(moment))
        self.map.set_data([plane], {})
        self.clock.setText(datetime.fromtimestamp(moment).strftime("%H:%M:%S"))
        minutes = (moment - start) / 60
        for cursor in self.cursors:
            cursor.set_xdata([minutes, minutes])
        self.canvas.draw_idle()

    def toggle_replay(self):
        if self.timer.isActive():
            self.stop_replay()
        elif self.track:
            if self.slider.value() == REPLAY_STEPS:
                self.slider.setValue(0)         # reluăm de la început
            self.timer.start()
            self.play_button.setText("Pauză")

    def stop_replay(self):
        self.timer.stop()
        self.play_button.setText("Redă")

    def advance(self):
        step = REPLAY_STEPS * REPLAY_INTERVAL_MS // (REPLAY_SECONDS * 1000)
        self.slider.setValue(min(REPLAY_STEPS, self.slider.value() + step))
        if self.slider.value() == REPLAY_STEPS:
            self.stop_replay()

    def export_csv(self):
        if not self.track:
            QMessageBox.information(self, "Export", "Alege întâi un zbor din tabel.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvează traseul",
                                              f"{self.callsign}.csv", "CSV (*.csv)")
        if path:
            try:
                export_track_csv(path, self.track)
            except OSError as error:
                QMessageBox.warning(self, "Export eșuat", str(error))

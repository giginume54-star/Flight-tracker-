"""Live Map: harta, căutarea și detaliile aeronavei selectate."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QHBoxLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from models.flight_state import format_value
from services.analysis import PHASES, flight_phase
from services.reference_data import airline_name, airport_label
from services.search import search_states
from ui.map_widget import MapWidget
from ui.widgets import make_label

OBSERVED = ["Callsign", "ICAO24", "Altitudine", "Viteză la sol", "Direcție",
            "Viteză verticală", "Faza zborului", "Squawk", "Poziție GPS", "Rută"]
CATALOG = ["Înmatriculare", "Model", "Operator"]


class MapPage(QWidget):
    def __init__(self):
        super().__init__()
        self.states = []
        self.trails = {}
        self.shown_results = []
        self.database = None
        self.map = MapWidget()
        self.map.aircraft_clicked.connect(self.select_aircraft)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Callsign, ICAO24, companie, aeroport (Demo)")
        self.search_box.textChanged.connect(self.update_results)
        self.phase_box = QComboBox()
        self.phase_box.addItems(["Toate fazele"] + PHASES)
        self.phase_box.currentTextChanged.connect(self.apply_filter)
        self.results = QListWidget()
        self.results.itemClicked.connect(
            lambda item: self.select_aircraft(item.data(Qt.ItemDataRole.UserRole), True))

        side = QWidget()
        side.setFixedWidth(310)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(self.search_box)
        side_layout.addWidget(self.phase_box)
        side_layout.addWidget(self.results)
        side_layout.addWidget(self.build_details())
        zoom_buttons = QHBoxLayout()
        for text, step in (("Apropie", 1), ("Depărtează", -1)):
            button = QPushButton(text)
            # step=step păstrează valoarea din acest pas al buclei
            button.clicked.connect(lambda checked=False, step=step: self.map.change_zoom(step))
            zoom_buttons.addWidget(button)
        side_layout.addLayout(zoom_buttons)

        layout = QHBoxLayout(self)
        layout.addWidget(self.map, 1)
        layout.addWidget(side)

    def build_details(self):
        """Panoul de detalii separă datele observate de cele din catalog."""
        frame = QFrame()
        frame.setObjectName("card")
        form = QFormLayout(frame)
        self.fields = {}
        for heading, names in (("Date observate", OBSERVED), ("Din baza de date", CATALOG)):
            form.addRow(make_label(heading, "muted"))
            for name in names:
                self.fields[name] = make_label("-")
                form.addRow(name, self.fields[name])
        return frame

    def refresh(self, states, trails, alerts, database):
        self.states, self.trails, self.database = states, trails, database
        self.map.alerted = {a.icao24_a for a in alerts} | {a.icao24_b for a in alerts}
        self.apply_filter()
        self.update_details()

    def filtered_states(self):
        phase = self.phase_box.currentText()
        if phase == "Toate fazele":
            return self.states
        return [state for state in self.states if flight_phase(state) == phase]

    def apply_filter(self):
        """Arată pe hartă și în listă doar aeronavele din faza aleasă."""
        states = self.filtered_states()
        visible = {state.icao24 for state in states}
        self.map.set_data(states, {code: trail for code, trail in self.trails.items()
                                   if code in visible})
        self.update_results()

    def update_results(self):
        if self.database is None:
            return
        registrations = self.database.registrations_for([s.icao24 for s in self.states])
        found = search_states(self.filtered_states(), self.search_box.text(), registrations)
        found.sort(key=lambda state: state.callsign or state.icao24)
        results = [(state.icao24, state.callsign) for state in found]
        if results == self.shown_results:
            return                  # lista e aceeași, nu o reconstruim degeaba
        self.shown_results = results
        self.results.clear()
        for icao24, callsign in results:
            item = QListWidgetItem(f"{callsign or icao24}   {airline_name(callsign)}")
            item.setData(Qt.ItemDataRole.UserRole, icao24)
            self.results.addItem(item)

    def select_aircraft(self, icao24, center=False):
        self.map.select(icao24)
        self.update_details()
        state = self.selected_state()
        if center and state is not None:
            self.map.center_on(state.latitude, state.longitude)

    def selected_state(self):
        for state in self.states:
            if state.icao24 == self.map.selected:
                return state
        return None

    def update_details(self):
        state = self.selected_state()
        if state is None:
            for label in self.fields.values():
                label.setText("-")
            return
        route = "indisponibilă în Live"
        if state.origin:
            route = f"{airport_label(state.origin)}\n→ {airport_label(state.destination)}"
        aircraft = self.database.get_aircraft(state.icao24)
        model = ""
        if aircraft is not None:
            model = f"{aircraft['manufacturer']} {aircraft['model']}".strip()
        values = {
            "Callsign": state.callsign,
            "ICAO24": state.icao24.upper(),
            "Altitudine": "la sol" if state.on_ground else format_value(state.altitude_ft, "ft"),
            "Viteză la sol": format_value(state.speed_kt, "kt"),
            "Direcție": format_value(state.heading, "°"),
            "Viteză verticală": format_value(state.vertical_rate_fpm, "ft/min"),
            "Faza zborului": flight_phase(state),
            "Squawk": state.squawk,
            "Poziție GPS": f"{state.latitude:.4f}, {state.longitude:.4f}",
            "Rută": route,
            "Înmatriculare": aircraft["registration"] if aircraft is not None else "",
            "Model": model,
            "Operator": aircraft["operator"] if aircraft is not None else "",
        }
        for name, value in values.items():
            self.fields[name].setText(value or "necunoscut")

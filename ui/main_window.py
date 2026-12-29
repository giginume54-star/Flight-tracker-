"""Fereastra principală: leagă sursa de date, baza de date și paginile."""
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QListWidget, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from config import DATA_DIR, REGION_ZOOM, REGIONS, load_settings, save_settings
from database.database import Database
from services.demo_source import SCENARIO_POINT, DemoSource, demo_aircraft, generate_history
from services.opensky_source import OpenSkySource
from ui.aircraft_page import AircraftPage
from ui.alerts_page import AlertsPage
from ui.dashboard_page import DashboardPage
from ui.fetch_thread import FetchThread
from ui.history_page import HistoryPage
from ui.map_page import MapPage
from ui.settings_page import SettingsPage
from ui.statistics_page import StatisticsPage
from ui.widgets import make_label

DEMO_REFRESH_SECONDS = 1
SAVE_EVERY_SECONDS = 10         # în Demo desenăm mai des decât salvăm
KEEP_HISTORY_DAYS = 7
TRAIL_LENGTH = 200
MODES = {"Demo": "demo", "Live": "live"}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Flight Tracker")
        self.resize(1280, 800)
        self.settings = load_settings()
        self.database = None
        self.source = None
        self.fetch_thread = None          # cererea în curs, dacă există
        self.states = []
        self.alerts = []
        self.trails = {}
        self.trail_callsigns = {}
        self.last_save = 0.0
        self.build_interface()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)      # se reprogramează după fiecare răspuns
        self.timer.timeout.connect(self.fetch)
        self.start_source()

    # ---------- Interfața ----------

    def build_interface(self):
        self.dashboard = DashboardPage()
        self.map_page = MapPage()
        self.aircraft_page = AircraftPage()
        self.history_page = HistoryPage()
        self.alerts_page = AlertsPage()
        self.statistics_page = StatisticsPage()
        self.settings_page = SettingsPage(self.settings)
        pages = [("Dashboard", self.dashboard), ("Live Map", self.map_page),
                 ("Aircraft Database", self.aircraft_page),
                 ("Flight History", self.history_page),
                 ("Alerts", self.alerts_page),
                 ("Statistics", self.statistics_page), ("Settings", self.settings_page)]

        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.stack = QStackedWidget()       # arată o singură pagină odată
        for name, page in pages:
            self.menu.addItem(name)
            self.stack.addWidget(page)
        self.menu.currentRowChanged.connect(self.show_page)
        self.dashboard.aircraft_chosen.connect(self.show_on_map)
        self.alerts_page.aircraft_chosen.connect(self.show_on_map)
        self.alerts_page.scenario_requested.connect(self.start_scenario)
        self.settings_page.saved.connect(self.apply_settings)

        self.mode_box = QComboBox()
        self.mode_box.addItems(list(MODES))
        self.mode_box.setCurrentText("Live" if self.settings["mode"] == "live" else "Demo")
        self.mode_box.currentTextChanged.connect(self.change_mode)
        self.status = make_label("", "muted")
        self.status.setWordWrap(True)

        sidebar = QWidget()
        sidebar.setFixedWidth(200)
        side_layout = QVBoxLayout(sidebar)
        side_layout.addWidget(make_label("Flight Tracker", "logo"))
        side_layout.addWidget(self.menu, 1)
        side_layout.addWidget(make_label("Sursa datelor", "muted"))
        side_layout.addWidget(self.mode_box)
        side_layout.addWidget(self.status)

        # Banda de eroare, ascunsă cât timp totul merge bine.
        self.banner = QWidget()
        banner_layout = QHBoxLayout(self.banner)
        self.banner_text = make_label("", "banner")
        demo_button = QPushButton("Treci pe Demo")
        demo_button.clicked.connect(lambda: self.mode_box.setCurrentText("Demo"))
        banner_layout.addWidget(self.banner_text, 1)
        banner_layout.addWidget(demo_button)
        self.banner.hide()

        content = QVBoxLayout()
        content.addWidget(self.banner)
        content.addWidget(self.stack, 1)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.addWidget(sidebar)
        layout.addLayout(content, 1)
        self.setCentralWidget(central)
        self.menu.setCurrentRow(0)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.refresh_page()

    def refresh_page(self, new_data=False):
        """Actualizează doar pagina vizibilă."""
        if self.database is None:
            return
        page = self.stack.currentWidget()
        if page is self.dashboard:
            page.refresh(self.states, self.alerts, self.database)
        elif page is self.map_page:
            page.refresh(self.states, self.trails, self.alerts, self.database)
        elif page is self.alerts_page:
            page.refresh(self.database)
        elif page is not self.settings_page and not new_data:
            page.refresh(self.database)     # tabelele și graficele: la deschidere

    def show_on_map(self, icao24):
        self.menu.setCurrentRow(1)
        self.map_page.select_aircraft(icao24, True)

    def start_scenario(self):
        """Pornește incidentul simulat și deschide harta."""
        self.source.start_scenario()
        self.menu.setCurrentRow(1)
        self.map_page.map.center_on(*SCENARIO_POINT, 7)

    # ---------- Setări și sursa de date ----------

    def change_mode(self, text):
        self.settings["mode"] = MODES[text]
        save_settings(self.settings)
        self.start_source()

    def apply_settings(self, new_settings):
        self.settings.update(new_settings)
        save_settings(self.settings)
        self.start_source()

    def start_source(self):
        """Pornește sursa aleasă. Demo și Live au baze de date separate,
        ca datele simulate să nu ajungă în statisticile reale."""
        self.timer.stop()
        self.banner.hide()
        self.states, self.alerts = [], []
        self.trails, self.trail_callsigns = {}, {}
        self.last_save = 0.0
        if self.database is not None:
            self.database.close()
        live = self.settings["mode"] == "live"
        self.database = Database(DATA_DIR / ("live.db" if live else "demo.db"))
        self.database.delete_older_than(time.time() - KEEP_HISTORY_DAYS * 86400)
        region = REGIONS[self.settings["region"]]
        if live:
            self.source = OpenSkySource(region, self.settings["client_id"],
                                        self.settings["client_secret"])
        else:
            self.source = DemoSource()
            self.database.save_aircraft(demo_aircraft())
            if self.database.count_flights_since(time.time() - 86400) == 0:
                self.database.save_states(generate_history(time.time()))
        self.alerts_page.scenario_button.setVisible(not live)   # doar în Demo
        self.statistics_page.source_name = self.source.name
        for map_widget in (self.map_page.map, self.history_page.map):
            map_widget.online = self.settings["online_map"]
        self.map_page.map.select("")
        if live:
            self.map_page.map.center_on((region[0] + region[1]) / 2,
                                        (region[2] + region[3]) / 2,
                                        REGION_ZOOM[self.settings["region"]])
        self.status.setText("Se încarcă...")
        self.refresh_page()
        self.fetch()

    def fetch(self):
        if self.fetch_thread is not None:     # o singură cerere odată
            return
        self.fetch_thread = FetchThread(self.source, self.settings["alert_distance_nm"], self)
        self.fetch_thread.succeeded.connect(self.on_data)
        self.fetch_thread.failed.connect(self.on_error)
        self.fetch_thread.finished.connect(self.on_thread_finished)
        self.fetch_thread.start()

    def on_thread_finished(self):
        old_source = self.fetch_thread.source
        self.fetch_thread.deleteLater()
        self.fetch_thread = None
        if self.source is not None and old_source is not self.source:
            # sursa s-a schimbat cât timp rula cererea
            self.fetch()

    def on_data(self, source, states, alerts):
        if source is not self.source:
            return                              # răspuns de la sursa veche
        self.banner.hide()
        self.states, self.alerts = states, alerts
        self.update_trails()
        self.database.save_alerts(alerts, time.time())
        if time.time() - self.last_save >= SAVE_EVERY_SECONDS:
            self.database.save_states(states)
            self.last_save = time.time()
        self.status.setText(f"{source.name}: {len(states)} aeronave\n"
                            f"{len(alerts)} alerte active\n"
                            f"Actualizat la {time.strftime('%H:%M:%S')}")
        self.refresh_page(new_data=True)
        live = self.settings["mode"] == "live"
        seconds = self.settings["refresh_seconds"] if live else DEMO_REFRESH_SECONDS
        self.timer.start(seconds * 1000)

    def on_error(self, source, message, retry_after):
        if source is not self.source:
            return
        wait = max(retry_after, self.settings["refresh_seconds"])
        self.banner_text.setText(f"{message} Reîncerc peste {wait} s.")
        self.banner.show()
        self.status.setText("Fără date noi")
        self.timer.start(wait * 1000)

    def update_trails(self):
        """Adaugă poziția nouă la traseul fiecărei aeronave."""
        visible = {state.icao24 for state in self.states}
        for icao24 in list(self.trails):
            if icao24 not in visible:
                del self.trails[icao24]
        for state in self.states:
            if self.trail_callsigns.get(state.icao24) != state.callsign:
                self.trails[state.icao24] = []      # zbor nou, traseu nou
                self.trail_callsigns[state.icao24] = state.callsign
            trail = self.trails.setdefault(state.icao24, [])
            point = (state.latitude, state.longitude)
            if not trail or trail[-1] != point:
                trail.append(point)
            del trail[:-TRAIL_LENGTH]

    def closeEvent(self, event):
        """La închidere așteptăm cererea în curs, apoi închidem baza de date."""
        self.timer.stop()
        self.source = None          # răspunsurile întârziate vor fi ignorate
        if self.fetch_thread is not None:
            self.fetch_thread.wait()
        self.database.close()
        event.accept()

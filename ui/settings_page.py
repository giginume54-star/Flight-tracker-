"""Settings: regiunea, frecvența de actualizare și contul OpenSky."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QLineEdit, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from config import REGIONS
from services.opensky_source import request_cost
from ui.widgets import make_label


class SettingsPage(QWidget):
    saved = Signal(object)      # dicționarul cu noile setări

    def __init__(self, settings):
        super().__init__()
        self.region = QComboBox()
        self.region.addItems(list(REGIONS))
        self.region.setCurrentText(settings["region"])
        self.refresh_seconds = QSpinBox()
        self.refresh_seconds.setRange(10, 600)
        self.refresh_seconds.setSuffix(" s")
        self.refresh_seconds.setValue(settings["refresh_seconds"])
        self.online_map = QCheckBox("Folosește OpenStreetMap ca fundal")
        self.online_map.setChecked(settings["online_map"])
        self.alert_distance = QSpinBox()
        self.alert_distance.setRange(1, 20)
        self.alert_distance.setSuffix(" NM")
        self.alert_distance.setValue(settings["alert_distance_nm"])
        self.client_id = QLineEdit(settings["client_id"])
        self.client_secret = QLineEdit(settings["client_secret"])
        self.client_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.estimate = make_label("", "muted")
        save_button = QPushButton("Salvează")
        save_button.clicked.connect(self.save)

        form = QFormLayout()
        form.addRow("Regiune (Live)", self.region)
        form.addRow("Actualizare (Live)", self.refresh_seconds)
        form.addRow("Hartă", self.online_map)
        form.addRow("Distanță pentru alerte", self.alert_distance)
        form.addRow("OpenSky client ID", self.client_id)
        form.addRow("OpenSky client secret", self.client_secret)
        form.addRow("", self.estimate)
        layout = QVBoxLayout(self)
        layout.addWidget(make_label("Settings", "title"))
        layout.addLayout(form)
        layout.addWidget(save_button)
        layout.addWidget(make_label("Datele contului se salvează necriptat în "
                                    "data/settings.json. Nu trimite nimănui acest fișier.",
                                    "muted"))
        layout.addStretch()
        self.region.currentTextChanged.connect(self.update_estimate)
        self.refresh_seconds.valueChanged.connect(self.update_estimate)
        self.client_id.textChanged.connect(self.update_estimate)
        self.update_estimate()

    def update_estimate(self):
        """Arată cât timp ajung creditele zilnice OpenSky."""
        credits = 4000 if self.client_id.text().strip() else 400
        cost = request_cost(REGIONS[self.region.currentText()])
        minutes = credits // cost * self.refresh_seconds.value() // 60
        self.estimate.setText(f"{cost} credite pe cerere. Cele {credits} de credite zilnice "
                              f"ajung pentru circa {minutes // 60} h {minutes % 60} min.")

    def save(self):
        self.saved.emit({
            "region": self.region.currentText(),
            "refresh_seconds": self.refresh_seconds.value(),
            "online_map": self.online_map.isChecked(),
            "alert_distance_nm": self.alert_distance.value(),
            "client_id": self.client_id.text().strip(),
            "client_secret": self.client_secret.text().strip(),
        })

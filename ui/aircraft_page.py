"""Aircraft Database: catalogul aeronavelor."""
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from ui.widgets import Table, make_label


class AircraftPage(QWidget):
    def __init__(self):
        super().__init__()
        self.database = None
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Caută ICAO24, înmatriculare, model sau operator")
        self.search_box.textChanged.connect(self.update_table)
        import_button = QPushButton("Importă CSV")
        import_button.clicked.connect(self.import_csv)
        self.table = Table(["ICAO24", "Înmatriculare", "Producător", "Model", "Operator"])
        top = QHBoxLayout()
        top.addWidget(self.search_box, 1)
        top.addWidget(import_button)
        layout = QVBoxLayout(self)
        layout.addWidget(make_label("Aircraft Database", "title"))
        layout.addLayout(top)
        layout.addWidget(self.table)
        layout.addWidget(make_label("Se afișează cel mult 500 de rezultate.", "muted"))

    def refresh(self, database):
        self.database = database
        self.update_table()

    def update_table(self):
        if self.database is None:
            return
        rows = self.database.search_aircraft(self.search_box.text())
        self.table.fill([(r["icao24"], [
            r["icao24"].upper(), r["registration"] or "necunoscut",
            r["manufacturer"], r["model"], r["operator"]]) for r in rows])

    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Alege catalogul", "", "CSV (*.csv)")
        if not path:
            return
        try:
            count = self.database.import_aircraft_csv(path)
        except Exception as error:
            QMessageBox.warning(self, "Import eșuat", f"Fișierul nu a putut fi citit: {error}")
            return
        if count:
            QMessageBox.information(self, "Import", f"Am importat {count} aeronave.")
        else:
            QMessageBox.warning(self, "Import", "Fișierul nu are o coloană icao24 validă.")
        self.update_table()

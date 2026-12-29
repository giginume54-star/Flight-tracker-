"""Componente mici, folosite de mai multe pagini."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHeaderView, QLabel,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)


def make_label(text, style_name=""):
    """Etichetă; style_name leagă eticheta de regulile din style.qss."""
    label = QLabel(text)
    label.setObjectName(style_name)
    return label


class Card(QFrame):
    """Un chenar cu o valoare mare și explicația ei."""

    def __init__(self, caption):
        super().__init__()
        self.setObjectName("card")
        self.value_label = make_label("-", "cardValue")
        layout = QVBoxLayout(self)
        layout.addWidget(self.value_label)
        layout.addWidget(make_label(caption, "muted"))

    def set_value(self, text):
        self.value_label.setText(text)


class Table(QTableWidget):
    """Tabel doar pentru citire. Fiecare rând ține minte o cheie (ex. ICAO24)."""

    def __init__(self, headers):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setAlternatingRowColors(True)

    def fill(self, rows):
        """rows: listă de perechi (cheie, [valori de afișat])."""
        self.setRowCount(len(rows))
        for row_number, (key, values) in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, key)
                self.setItem(row_number, column, item)

    def key_at(self, row):
        item = self.item(row, 0)
        return None if item is None else item.data(Qt.ItemDataRole.UserRole)

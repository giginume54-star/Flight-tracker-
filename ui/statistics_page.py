"""Statistics: grafice calculate din baza de date și raportul PDF."""
import time

from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from services.export import export_report_pdf
from services.statistics import build_statistics
from services.charts import draw_statistics
from ui.widgets import make_label


class StatisticsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.database = None
        self.source_name = ""
        self.canvas = FigureCanvasQTAgg(Figure(layout="constrained"))
        export_button = QPushButton("Exportă raport PDF")
        export_button.clicked.connect(self.export_pdf)
        top = QHBoxLayout()
        top.addWidget(make_label("Statistics", "title"), 1)
        top.addWidget(export_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(make_label("Ultimele 24 de ore, din datele salvate de aplicație.",
                                    "muted"))
        layout.addWidget(self.canvas, 1)

    def refresh(self, database):
        self.database = database
        draw_statistics(self.canvas.figure, build_statistics(database, time.time()))
        self.canvas.draw_idle()

    def export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Salvează raportul",
                                              "raport_trafic.pdf", "PDF (*.pdf)")
        if not path:
            return
        now = time.time()
        try:
            export_report_pdf(path, build_statistics(self.database, now),
                              self.database.count_flights_since(now - 86400),
                              self.database.recent_alerts(), self.source_name)
        except OSError as error:
            QMessageBox.warning(self, "Export eșuat", str(error))

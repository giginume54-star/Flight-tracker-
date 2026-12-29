"""Punctul de pornire al aplicației. Rulare: python main.py"""
import sys

from PySide6.QtWidgets import QApplication

from config import BASE_DIR, DATA_DIR
from ui.main_window import MainWindow


def main():
    DATA_DIR.mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    app.setApplicationName("Flight Tracker")
    app.setStyle("Fusion")
    app.setStyleSheet((BASE_DIR / "ui" / "style.qss").read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

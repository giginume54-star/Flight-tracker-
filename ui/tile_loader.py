"""Descarcă fundalul hărții de la OpenStreetMap, pătrat cu pătrat.

Se cer doar pătratele vizibile, iar cele primite se păstrează pe disc,
așa cum cer regulile serverului OpenStreetMap.
"""
import time

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import (QNetworkAccessManager, QNetworkDiskCache,
                               QNetworkReply, QNetworkRequest)

from config import DATA_DIR

TILE_URL = "https://tile.openstreetmap.org/{}/{}/{}.png"
USER_AGENT = "FlightTrackerAtestat/1.0 (proiect scolar)"
MAX_IN_MEMORY = 300
RETRY_AFTER = 60        # după o eroare, așteptăm un minut


class TileLoader(QObject):
    tile_ready = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = QNetworkAccessManager(self)
        cache = QNetworkDiskCache(self)
        cache.setCacheDirectory(str(DATA_DIR / "tiles"))
        self.manager.setCache(cache)
        self.tiles = {}         # (zoom, x, y) -> imagine
        self.loading = {}       # (zoom, x, y) -> cererea în curs
        self.failed_at = {}     # (zoom, x, y) -> momentul erorii

    def get(self, zoom, x, y):
        """Imaginea, dacă o avem; altfel o cere și returnează None."""
        key = (zoom, x, y)
        if key in self.tiles:
            return self.tiles[key]
        recently_failed = time.time() - self.failed_at.get(key, 0) < RETRY_AFTER
        if key not in self.loading and not recently_failed:
            request = QNetworkRequest(QUrl(TILE_URL.format(zoom, x, y)))
            request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, USER_AGENT)
            reply = self.manager.get(request)
            self.loading[key] = reply
            reply.finished.connect(lambda: self.on_finished(key))
        return None

    def on_finished(self, key):
        reply = self.loading.pop(key)
        pixmap = QPixmap()
        no_error = reply.error() == QNetworkReply.NetworkError.NoError
        if no_error and pixmap.loadFromData(reply.readAll()):
            if len(self.tiles) >= MAX_IN_MEMORY:
                self.tiles.pop(next(iter(self.tiles)))      # cel mai vechi
            self.tiles[key] = pixmap
            self.tile_ready.emit()
        else:
            self.failed_at[key] = time.time()
        reply.deleteLater()

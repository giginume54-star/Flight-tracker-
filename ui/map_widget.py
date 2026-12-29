"""Harta interactivă, desenată cu QPainter.

Fiecare coordonată GPS trece prin proiecția Mercator (services/geo.py) și
devine un punct pe ecran. Rotița mouse-ului mărește, iar tragerea mută harta.
"""
import json

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from config import ASSETS_DIR
from services import geo
from services.analysis import predict_position
from services.reference_data import AIRPORTS, ROMANIA_OUTLINE
from ui.tile_loader import TileLoader

MIN_ZOOM, MAX_ZOOM = 3, 13
PREDICTION_SECONDS = 300        # traiectoria estimată: următoarele 5 minute
CLICK_RADIUS = 18       # cât de aproape de avion trebuie dat clic, în pixeli

SEA = QColor("#0c1520")
LAND = QColor("#1c2d40")
BORDER = QColor("#48627f")
PLANE = QColor("#ffb454")
SELECTED = QColor("#ff5d5d")
ALERT = QColor("#ff3b3b")
GROUND = QColor("#8495a8")
# Conturul avionului, cu vârful spre nord.
PLANE_SHAPE = [(0, -11), (2, -3), (11, 4), (11, 6), (2, 3), (1, 8), (4, 11),
               (0, 10), (-4, 11), (-1, 8), (-2, 3), (-11, 6), (-11, 4), (-2, -3)]


def load_outlines():
    """Granițele descărcate sau, în lipsa lor, conturul României."""
    try:
        return json.loads((ASSETS_DIR / "countries.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [ROMANIA_OUTLINE]


class MapWidget(QWidget):
    aircraft_clicked = Signal(str)      # ICAO24-ul aeronavei pe care s-a dat clic

    def __init__(self):
        super().__init__()
        self.setMinimumSize(400, 300)
        self.latitude, self.longitude, self.zoom = 45.9, 25.0, 6
        self.states = []
        self.trails = {}            # ICAO24 -> listă de (latitudine, longitudine)
        self.selected = ""
        self.alerted = set()        # ICAO24 ale aeronavelor aflate în alertă
        self.fixed_path = []        # traseu din istoric
        self.online = True
        self.press_position = None
        self.last_position = None
        self.tile_loader = TileLoader(self)
        self.tile_loader.tile_ready.connect(self.update)
        # Contururile sunt calculate o singură dată, la zoom 0, apoi doar scalate.
        self.outlines = []
        for ring in load_outlines():
            points = [QPointF(*geo.to_pixels(lat, lon, 0)) for lon, lat in ring]
            path = QPainterPath()
            path.addPolygon(QPolygonF(points))
            path.closeSubpath()
            self.outlines.append(path)

    # ---------- Comenzi primite de la pagini ----------

    def set_data(self, states, trails):
        self.states, self.trails = states, trails
        self.update()               # cere redesenarea

    def select(self, icao24):
        self.selected = icao24
        self.update()

    def center_on(self, latitude, longitude, zoom=None):
        self.latitude, self.longitude = latitude, longitude
        if zoom is not None:
            self.zoom = zoom
        self.update()

    def show_path(self, path):
        """Afișează un zbor din istoric și centrează harta pe el."""
        self.fixed_path = path
        if path:
            lats = [point[0] for point in path]
            lons = [point[1] for point in path]
            self.center_on((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)
        self.update()

    # ---------- Coordonate ----------

    def top_left(self):
        """Pixelul de pe harta lumii aflat în colțul stânga-sus al ecranului."""
        x, y = geo.to_pixels(self.latitude, self.longitude, self.zoom)
        return x - self.width() / 2, y - self.height() / 2

    def to_screen(self, latitude, longitude):
        x, y = geo.to_pixels(latitude, longitude, self.zoom)
        left, top = self.top_left()
        return QPointF(x - left, y - top)

    # ---------- Desenare ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), SEA)
        self.draw_outlines(painter)
        if self.online:
            self.draw_tiles(painter)
        self.draw_airports(painter)
        for icao24, trail in self.trails.items():
            if icao24 == self.selected:
                self.draw_path(painter, trail, SELECTED, 3)
            else:
                self.draw_path(painter, trail, PLANE, 1)
        self.draw_path(painter, self.fixed_path, SELECTED, 3)
        for state in self.states:
            if state.icao24 == self.selected and not state.on_ground:
                self.draw_prediction(painter, state)
            self.draw_plane(painter, state)
        if self.online:
            self.draw_attribution(painter)
        painter.end()

    def draw_outlines(self, painter):
        left, top = self.top_left()
        scale = 2 ** self.zoom
        visible = QRectF(left / scale, top / scale,
                         self.width() / scale, self.height() / scale)
        painter.save()
        painter.translate(-left, -top)
        painter.scale(scale, scale)
        pen = QPen(BORDER, 1)
        pen.setCosmetic(True)       # grosimea liniei nu crește cu zoom-ul
        painter.setPen(pen)
        painter.setBrush(LAND)
        for path in self.outlines:
            if path.boundingRect().intersects(visible):
                painter.drawPath(path)
        painter.restore()

    def draw_tiles(self, painter):
        left, top = self.top_left()
        for x, y in geo.visible_tiles(left, top, self.width(), self.height(), self.zoom):
            pixmap = self.tile_loader.get(self.zoom, x, y)
            if pixmap is not None:
                painter.drawPixmap(QPointF(x * geo.TILE_SIZE - left,
                                           y * geo.TILE_SIZE - top), pixmap)

    def draw_airports(self, painter):
        for city, latitude, longitude in AIRPORTS.values():
            point = self.to_screen(latitude, longitude)
            painter.setPen(QPen(QColor("#101a26"), 1))
            painter.setBrush(QColor("#6cb6ff"))
            painter.drawEllipse(point, 4, 4)
            if not self.online:     # OpenStreetMap are deja numele orașelor
                painter.setPen(QColor("#93a4b8"))
                painter.drawText(point + QPointF(7, 4), city)

    def draw_path(self, painter, path, color, width):
        if len(path) < 2:
            return
        painter.setPen(QPen(color, width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(QPolygonF([self.to_screen(*point) for point in path]))

    def draw_prediction(self, painter, state):
        """Linie întreruptă spre locul unde ajunge dacă păstrează direcția."""
        start = self.to_screen(state.latitude, state.longitude)
        end = self.to_screen(*predict_position(state, PREDICTION_SECONDS))
        painter.setPen(QPen(SELECTED, 2, Qt.PenStyle.DashLine))
        painter.drawLine(start, end)

    def draw_plane(self, painter, state):
        point = self.to_screen(state.latitude, state.longitude)
        if not self.rect().adjusted(-20, -20, 20, 20).contains(point.toPoint()):
            return
        if state.icao24 == self.selected:
            color = SELECTED
        else:
            color = GROUND if state.on_ground else PLANE
        if state.icao24 in self.alerted:
            painter.setPen(QPen(ALERT, 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(point, 18, 18)
        painter.save()
        painter.translate(point)
        painter.rotate(state.heading or 0)
        painter.setPen(QPen(QColor("#101a26"), 1))
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in PLANE_SHAPE]))
        painter.restore()
        if state.icao24 == self.selected or (self.zoom >= 7 and not state.on_ground):
            self.draw_text(painter, point + QPointF(14, -8),
                           state.callsign or state.icao24)

    def draw_text(self, painter, point, text):
        """Text pe fond închis, lizibil peste orice hartă."""
        box = QRectF(painter.fontMetrics().boundingRect(text))
        box.moveBottomLeft(point)
        box.adjust(-4, -2, 4, 2)
        painter.fillRect(box, QColor(16, 26, 38, 210))
        painter.setPen(QColor("#ffffff"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def draw_attribution(self, painter):
        text = "© OpenStreetMap contributors"
        width = painter.fontMetrics().horizontalAdvance(text)
        self.draw_text(painter, QPointF(self.width() - width - 8, self.height() - 6), text)

    # ---------- Mouse ----------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.press_position = self.last_position = event.position()

    def mouseMoveEvent(self, event):
        if self.last_position is None:
            return
        delta = event.position() - self.last_position
        self.last_position = event.position()
        x, y = geo.to_pixels(self.latitude, self.longitude, self.zoom)
        self.center_on(*geo.to_lat_lon(x - delta.x(), y - delta.y(), self.zoom))

    def mouseReleaseEvent(self, event):
        if self.press_position is None:
            return
        moved = (event.position() - self.press_position).manhattanLength()
        self.press_position = self.last_position = None
        if moved < 5:               # a fost clic, nu tragere
            icao24 = self.nearest_aircraft(event.position())
            if icao24:
                self.aircraft_clicked.emit(icao24)

    def nearest_aircraft(self, position):
        best, best_distance = "", CLICK_RADIUS
        for state in self.states:
            difference = self.to_screen(state.latitude, state.longitude) - position
            distance = (difference.x() ** 2 + difference.y() ** 2) ** 0.5
            if distance < best_distance:
                best, best_distance = state.icao24, distance
        return best

    def wheelEvent(self, event):
        direction = event.angleDelta().y()
        if direction:
            self.change_zoom(1 if direction > 0 else -1, event.position())

    def change_zoom(self, step, anchor=None):
        """Schimbă zoom-ul păstrând pe loc punctul de sub mouse (anchor)."""
        new_zoom = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom + step))
        if new_zoom == self.zoom:
            return
        if anchor is None:
            anchor = QPointF(self.width() / 2, self.height() / 2)
        left, top = self.top_left()
        lat, lon = geo.to_lat_lon(left + anchor.x(), top + anchor.y(), self.zoom)
        self.zoom = new_zoom
        x, y = geo.to_pixels(lat, lon, new_zoom)
        center_x = x - anchor.x() + self.width() / 2
        center_y = y - anchor.y() + self.height() / 2
        self.center_on(*geo.to_lat_lon(center_x, center_y, new_zoom))

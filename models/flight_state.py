"""Starea unei aeronave la un moment dat (o "fotografie" a zborului)."""
from dataclasses import dataclass

FEET_PER_METER = 3.28084
KNOTS_PER_MS = 1.943844


@dataclass
class FlightState:
    # Unitățile sunt cele trimise de OpenSky: metri și metri pe secundă.
    # None înseamnă "aeronava nu a transmis această valoare".
    icao24: str
    callsign: str
    latitude: float
    longitude: float
    altitude_m: float | None
    velocity_ms: float | None
    heading: float | None
    vertical_rate_ms: float | None
    on_ground: bool
    timestamp: int
    origin: str = ""         # cunoscute doar în modul Demo
    destination: str = ""
    squawk: str = ""         # codul transponderului, ex. 7700 = urgență

    @property
    def altitude_ft(self):
        return None if self.altitude_m is None else self.altitude_m * FEET_PER_METER

    @property
    def speed_kt(self):
        return None if self.velocity_ms is None else self.velocity_ms * KNOTS_PER_MS

    @property
    def vertical_rate_fpm(self):
        if self.vertical_rate_ms is None:
            return None
        return self.vertical_rate_ms * FEET_PER_METER * 60


def format_value(value, unit):
    """35000.2, "ft" -> "35,000 ft"; None -> "necunoscut"."""
    if value is None:
        return "necunoscut"
    space = "" if unit == "°" else " "
    return f"{round(value):,}{space}{unit}"

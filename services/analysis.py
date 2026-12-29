"""Analiza traficului: faza zborului, poziția estimată și alertele.

ATENȚIE: calculele au scop educativ. Nu sunt un sistem real de siguranță.
"""
import math
from collections import defaultdict
from dataclasses import dataclass, replace

from models.flight_state import FEET_PER_METER

KM_PER_DEGREE = 111.2           # un grad de latitudine
KM_PER_NM = 1.852               # o milă marină
HORIZON_SECONDS = 180           # cât de departe în viitor căutăm apropieri
VERTICAL_LIMIT_M = 1000 / FEET_PER_METER
MIN_ALTITUDE_M = 1500           # lângă aeroport avioanele sunt normal apropiate
MAX_AGE_SECONDS = 60            # pozițiile mai vechi nu sunt de încredere
LEVEL_FLIGHT_MS = 1.5           # sub 1,5 m/s (circa 300 ft/min) = zbor orizontal

EMERGENCY_CODES = {"7500": "deturnare", "7600": "radio defect", "7700": "urgență generală"}
PHASES = ["La sol", "Urcare", "Croazieră", "Coborâre"]


@dataclass
class Alert:
    kind: str               # "apropiere" sau "urgență"
    icao24_a: str
    icao24_b: str           # gol pentru urgențe
    message: str
    distance_km: float | None = None


def flight_phase(state):
    """Faza zborului, dedusă din viteza verticală."""
    if state.on_ground:
        return "La sol"
    if state.vertical_rate_ms is None:
        return "Necunoscută"
    if state.vertical_rate_ms > LEVEL_FLIGHT_MS:
        return "Urcare"
    if state.vertical_rate_ms < -LEVEL_FLIGHT_MS:
        return "Coborâre"
    return "Croazieră"


def velocity_vector(state):
    """Viteza descompusă pe axe, în km/s: (spre est, spre nord)."""
    angle = math.radians(state.heading)
    speed = state.velocity_ms / 1000
    return speed * math.sin(angle), speed * math.cos(angle)


def predict_position(state, seconds):
    """Unde ajunge aeronava dacă păstrează viteza și direcția."""
    if state.heading is None or state.velocity_ms is None:
        return state.latitude, state.longitude
    east, north = velocity_vector(state)
    latitude = state.latitude + north * seconds / KM_PER_DEGREE
    km_per_lon_degree = KM_PER_DEGREE * math.cos(math.radians(state.latitude))
    return latitude, state.longitude + east * seconds / km_per_lon_degree


def closest_approach(a, b):
    """Momentul și distanța minimă dintre două aeronave (în orizontul căutat).

    Privim mișcarea lui B față de A. Cu r = poziția relativă și v = viteza
    relativă, distanța |r + v*t| este minimă la t = -(r . v) / |v|^2.
    Returnează (secunde, distanța orizontală km, diferența de altitudine m).
    """
    middle = math.radians((a.latitude + b.latitude) / 2)
    rx = (b.longitude - a.longitude) * KM_PER_DEGREE * math.cos(middle)
    ry = (b.latitude - a.latitude) * KM_PER_DEGREE
    ax, ay = velocity_vector(a)
    bx, by = velocity_vector(b)
    vx, vy = bx - ax, by - ay
    speed_squared = vx * vx + vy * vy
    if speed_squared < 1e-12:       # zboară paralel: distanța nu se schimbă
        seconds = 0.0
    else:
        seconds = -(rx * vx + ry * vy) / speed_squared
        seconds = max(0.0, min(HORIZON_SECONDS, seconds))
    distance = math.hypot(rx + vx * seconds, ry + vy * seconds)
    altitude_a = a.altitude_m + (a.vertical_rate_ms or 0) * seconds
    altitude_b = b.altitude_m + (b.vertical_rate_ms or 0) * seconds
    return seconds, distance, abs(altitude_a - altitude_b)


def usable_states(states):
    """Păstrează aeronavele cu date complete, aduse la același moment."""
    if not states:
        return []
    newest = max(state.timestamp for state in states)
    result = []
    for state in states:
        age = newest - state.timestamp
        if (state.on_ground or None in (state.altitude_m, state.velocity_ms, state.heading)
                or state.altitude_m < MIN_ALTITUDE_M or age > MAX_AGE_SECONDS):
            continue
        latitude, longitude = predict_position(state, age)
        result.append(replace(state, latitude=latitude, longitude=longitude))
    return result


def candidate_pairs(states, limit_km):
    """Perechile suficient de apropiate ca să merite calculate.

    Pentru n aeronave există n(n-1)/2 perechi. Împărțim harta în celule cât
    distanța maximă pe care două aeronave o pot acoperi una spre alta, apoi
    comparăm fiecare aeronavă doar cu cele din celula ei și din cele vecine.
    """
    if len(states) < 2:
        return
    fastest = max(state.velocity_ms for state in states) / 1000
    reach_km = limit_km + 2 * fastest * HORIZON_SECONDS
    # 1% în plus acoperă erorile de rotunjire.
    lat_cell = reach_km / KM_PER_DEGREE * 1.01
    highest = max(abs(state.latitude) for state in states)
    lon_cell = lat_cell / max(0.05, math.cos(math.radians(min(highest, 87))))
    cells = defaultdict(list)
    for index, state in enumerate(states):
        cell = (int(state.latitude // lat_cell), int(state.longitude // lon_cell))
        cells[cell].append(index)
    for (row, column), members in cells.items():
        for near_row in (row - 1, row, row + 1):
            for near_column in (column - 1, column, column + 1):
                for other in cells.get((near_row, near_column), ()):
                    for index in members:
                        if index < other:       # fiecare pereche o singură dată
                            yield states[index], states[other]


def find_alerts(states, limit_nm=5):
    """Toate alertele pentru pozițiile primite."""
    alerts = []
    for state in states:
        if state.squawk in EMERGENCY_CODES:
            alerts.append(Alert(
                "urgență", state.icao24, "",
                f"{state.callsign or state.icao24}: cod {state.squawk} "
                f"({EMERGENCY_CODES[state.squawk]})"))
    limit_km = limit_nm * KM_PER_NM
    for a, b in candidate_pairs(usable_states(states), limit_km):
        seconds, distance, height = closest_approach(a, b)
        if distance < limit_km and height < VERTICAL_LIMIT_M:
            if b.icao24 < a.icao24:         # aceeași pereche, aceeași ordine
                a, b = b, a
            alerts.append(Alert(
                "apropiere", a.icao24, b.icao24,
                f"{a.callsign or a.icao24} și {b.callsign or b.icao24}: "
                f"{distance / KM_PER_NM:.1f} NM peste {seconds:.0f} s", distance))
    return alerts

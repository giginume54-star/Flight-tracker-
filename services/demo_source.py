"""Sursa Demo: zboruri simulate, calculate matematic, fără internet."""
import random
import time

from models.flight_state import FEET_PER_METER, KNOTS_PER_MS, FlightState
from services.analysis import predict_position
from services.geo import bearing, distance_km, interpolate
from services.reference_data import AIRPORTS, airline_name

# În Demo timpul trece de 10 ori mai repede, ca mișcarea să fie vizibilă.
TIME_SCALE = 10
TURNAROUND = 30 * 60      # pauza la sol între două zboruri, în secunde

# (ICAO24, înmatriculare, producător, model, companie, nr. zbor,
#  plecare, sosire, altitudine de croazieră ft, viteză kt)
FLEET = [
    ("de0001", "DEMO-01", "Airbus", "A320", "DWX", 101, "LROP", "LRCL", 28000, 420),
    ("de0002", "DEMO-02", "Airbus", "A320", "DWX", 203, "LROP", "LOWW", 36000, 450),
    ("de0003", "DEMO-03", "Boeing", "737-800", "DWX", 305, "LROP", "LRTR", 30000, 430),
    ("de0004", "DEMO-04", "ATR", "72-600", "DNX", 411, "LROP", "LRIA", 17000, 270),
    ("de0005", "DEMO-05", "ATR", "72-600", "DNX", 413, "LROP", "LRSV", 18000, 275),
    ("de0006", "DEMO-06", "ATR", "72-600", "DNX", 415, "LRCK", "LRSB", 19000, 265),
    ("de0007", "DEMO-07", "Airbus", "A321", "PNX", 521, "LRCL", "LTFM", 35000, 455),
    ("de0008", "DEMO-08", "Airbus", "A321", "PNX", 523, "LRIA", "LGAV", 37000, 460),
    ("de0009", "DEMO-09", "Boeing", "737-800", "PNX", 525, "LTFM", "LOWW", 38000, 455),
    ("de000a", "DEMO-10", "Boeing", "787-9", "APX", 701, "LTFM", "EDDM", 40000, 485),
    ("de000b", "DEMO-11", "Embraer", "E190", "APX", 703, "LRTR", "EDDM", 34000, 440),
    ("de000c", "DEMO-12", "Embraer", "E190", "APX", 705, "LRSB", "EPWA", 33000, 435),
    ("de000d", "DEMO-13", "Airbus", "A320", "DWX", 107, "LRCV", "LHBP", 31000, 430),
    ("de000e", "DEMO-14", "Boeing", "737-800", "PNX", 527, "LBSF", "LRIA", 32000, 440),
]


def flight_duration(plane):
    """Durata zborului în secunde: distanță / viteză."""
    lat1, lon1 = AIRPORTS[plane[6]][1:]
    lat2, lon2 = AIRPORTS[plane[7]][1:]
    speed_kmh = plane[9] * 1.852
    return distance_km(lat1, lon1, lat2, lon2) / speed_kmh * 3600


def make_state(plane, returning, fraction, timestamp):
    """Starea unui avion ajuns la o fracțiune (0..1) din drum."""
    icao24, _, _, _, airline, number, origin, destination, cruise_ft, speed_kt = plane
    if returning:                       # la întoarcere se inversează ruta
        origin, destination = destination, origin
        number += 1
    lat1, lon1 = AIRPORTS[origin][1:]
    lat2, lon2 = AIRPORTS[destination][1:]
    latitude, longitude = interpolate(lat1, lon1, lat2, lon2, fraction)

    # Urcă în primele 20% din drum și coboară în ultimele 25%.
    cruise_m = cruise_ft / FEET_PER_METER
    duration = flight_duration(plane)
    if fraction < 0.20:
        altitude = cruise_m * fraction / 0.20
        vertical_rate = cruise_m / (0.20 * duration)
    elif fraction > 0.75:
        altitude = cruise_m * (1 - fraction) / 0.25
        vertical_rate = -cruise_m / (0.25 * duration)
    else:
        altitude, vertical_rate = cruise_m, 0.0

    return FlightState(
        icao24=icao24, callsign=f"{airline}{number}",
        latitude=latitude, longitude=longitude, altitude_m=altitude,
        velocity_ms=speed_kt / KNOTS_PER_MS,
        heading=bearing(latitude, longitude, lat2, lon2) if fraction < 1
        else bearing(lat1, lon1, lat2, lon2),
        vertical_rate_ms=vertical_rate, on_ground=False,
        timestamp=int(timestamp), origin=origin, destination=destination)


# Incident simulat: două avioane se îndreaptă spre același punct, la aceeași
# altitudine, iar al treilea transmite codul de urgență 7700.
SCENARIO_POINT = (45.6, 25.4)
SCENARIO_SECONDS = 720          # timp simulat; în realitate de 10 ori mai puțin
SCENARIO_PLANES = [("de0f01", "TST901", 70, 10000, ""),
                   ("de0f02", "TST902", 200, 10000, ""),
                   ("de0f03", "TST903", 320, 7000, "7700")]


def scenario_states(elapsed, timestamp):
    """Avioanele incidentului, la "elapsed" secunde simulate de la pornire."""
    latitude, longitude = SCENARIO_POINT
    states = []
    for icao24, callsign, heading, altitude, squawk in SCENARIO_PLANES:
        state = FlightState(
            icao24=icao24, callsign=callsign, latitude=latitude, longitude=longitude,
            altitude_m=altitude, velocity_ms=230, heading=heading, vertical_rate_ms=0.0,
            on_ground=False, timestamp=int(timestamp), squawk=squawk)
        # La jumătatea scenariului toate ajung în punctul comun.
        state.latitude, state.longitude = predict_position(
            state, elapsed - SCENARIO_SECONDS / 2)
        states.append(state)
    return states


class DemoSource:
    name = "Demo"

    def __init__(self):
        self.scenario_start = None

    def start_scenario(self, now=None):
        self.scenario_start = time.time() if now is None else now

    def fetch(self, now=None):
        """Pozițiile tuturor avioanelor la momentul cerut."""
        now = time.time() if now is None else now
        states = []
        for index, plane in enumerate(FLEET):
            duration = flight_duration(plane)
            # Un ciclu = dus + pauză + întors + pauză.
            half_cycle = duration + TURNAROUND
            position = (now * TIME_SCALE + index * 0.37 * half_cycle) % (2 * half_cycle)
            returning = position >= half_cycle
            in_this_leg = position % half_cycle
            fraction = min(in_this_leg / duration, 1.0)
            state = make_state(plane, returning, fraction, now)
            if in_this_leg > duration:      # a aterizat, stă la sol
                state.on_ground = True
                state.altitude_m = 0.0
                state.velocity_ms = 0.0
                state.vertical_rate_ms = 0.0
            states.append(state)
        if self.scenario_start is not None:
            elapsed = (now - self.scenario_start) * TIME_SCALE
            if elapsed <= SCENARIO_SECONDS:
                states += scenario_states(elapsed, now)
        return states


def demo_aircraft():
    """Avioanele simulate, în formatul tabelului aircraft."""
    rows = [(p[0], p[1], p[3], p[2], airline_name(p[4])) for p in FLEET]
    for plane in SCENARIO_PLANES:
        rows.append((plane[0], f"DEMO-{plane[1][-3:]}", "A320", "Airbus", "Test (demo)"))
    return rows


def generate_history(now):
    """Simulează ultimele 24 de ore, ca statisticile să aibă date de la început."""
    generator = random.Random(12)       # aceeași "întâmplare" la fiecare rulare
    states = []
    for plane in FLEET:
        duration = flight_duration(plane)
        start = now - 24 * 3600 + generator.uniform(0, 2 * 3600)
        returning = False
        while start + duration < now - 30 * 60:
            hour = time.localtime(start).tm_hour
            if hour < 5:                # noaptea se zboară rar
                start += 3600
                continue
            moment = 0
            while moment <= duration:   # o poziție la fiecare 5 minute
                states.append(make_state(plane, returning, moment / duration, start + moment))
                moment += 300
            start += duration + generator.uniform(45, 120) * 60
            returning = not returning
    states.sort(key=lambda state: state.timestamp)
    return states

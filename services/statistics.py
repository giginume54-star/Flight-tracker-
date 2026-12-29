"""Calculul statisticilor din datele salvate în SQLite."""
from collections import Counter

from models.flight_state import FEET_PER_METER, KNOTS_PER_MS
from services.reference_data import airline_name


def average(values):
    """Media valorilor cunoscute sau None dacă nu există niciuna."""
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def build_statistics(database, now):
    """Datele graficelor, pentru ultimele 24 de ore."""
    since = now - 24 * 3600
    airlines = Counter(airline_name(c) for c in database.callsigns_since(since) if c)
    return {
        "hours": database.flights_per_hour(since),
        "altitudes_ft": [a * FEET_PER_METER for a in database.max_altitudes_since(since)],
        "speeds_kt": [v * KNOTS_PER_MS for v in database.average_speeds_since(since)],
        "points": database.positions_since(since),
        "airlines": airlines.most_common(8),
    }

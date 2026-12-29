"""Toate comenzile SQL ale aplicației sunt în acest fișier.

Valorile se trimit separat de comandă, prin semnul "?". Așa, un text scris de
utilizator nu poate fi executat drept SQL (protecție la SQL injection).
"""
import csv
import sqlite3
from pathlib import Path

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
# Dacă o aeronavă dispare peste 15 minute, următoarea apariție e alt zbor.
MAX_GAP_SECONDS = 15 * 60
# O alertă care reapare în 2 minute este aceeași alertă.
ALERT_GAP_SECONDS = 2 * 60


class Database:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row     # rând["coloana"]
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

    def close(self):
        self.connection.close()

    # ---------- Salvare ----------

    def save_states(self, states):
        """Salvează pozițiile aeronavelor aflate în aer."""
        with self.connection:       # tranzacție: se salvează tot sau nimic
            for state in states:
                if state.on_ground:
                    continue
                self.connection.execute(
                    "INSERT OR IGNORE INTO aircraft (icao24) VALUES (?)", (state.icao24,))
                flight_id = self._find_or_create_flight(state)
                self.connection.execute(
                    """INSERT OR IGNORE INTO flight_positions
                       (flight_id, latitude, longitude, altitude, velocity, heading, timestamp)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (flight_id, state.latitude, state.longitude, state.altitude_m,
                     state.velocity_ms, state.heading, state.timestamp))

    def _find_or_create_flight(self, state):
        """Continuă ultimul zbor al aeronavei sau începe unul nou."""
        last = self.connection.execute(
            """SELECT id, callsign, last_seen FROM tracked_flights
               WHERE aircraft_icao24 = ? ORDER BY last_seen DESC LIMIT 1""",
            (state.icao24,)).fetchone()
        if last is not None:
            recent = state.timestamp - last["last_seen"] <= MAX_GAP_SECONDS
            # Callsign-ul poate lipsi din unele mesaje; atunci nu schimbă zborul.
            same = (state.callsign == last["callsign"]
                    or not state.callsign or not last["callsign"])
            if recent and same:
                self.connection.execute(
                    """UPDATE tracked_flights
                       SET last_seen = MAX(last_seen, ?), callsign = ? WHERE id = ?""",
                    (state.timestamp, state.callsign or last["callsign"], last["id"]))
                return last["id"]
        cursor = self.connection.execute(
            """INSERT INTO tracked_flights
               (callsign, aircraft_icao24, origin, destination, first_seen, last_seen)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (state.callsign, state.icao24, state.origin, state.destination,
             state.timestamp, state.timestamp))
        return cursor.lastrowid

    def save_alerts(self, alerts, now):
        """Salvează alertele. Una care continuă este actualizată, nu repetată."""
        with self.connection:
            for alert in alerts:
                self.connection.execute(
                    "INSERT OR IGNORE INTO aircraft (icao24) VALUES (?)", (alert.icao24_a,))
                last = self.connection.execute(
                    """SELECT id, min_distance_km FROM alerts
                       WHERE kind = ? AND icao24_a = ? AND icao24_b = ? AND last_seen >= ?
                       ORDER BY last_seen DESC LIMIT 1""",
                    (alert.kind, alert.icao24_a, alert.icao24_b,
                     now - ALERT_GAP_SECONDS)).fetchone()
                if last is None:
                    self.connection.execute(
                        """INSERT INTO alerts (kind, icao24_a, icao24_b, message,
                                               min_distance_km, first_seen, last_seen)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (alert.kind, alert.icao24_a, alert.icao24_b, alert.message,
                         alert.distance_km, int(now), int(now)))
                else:
                    distance = alert.distance_km
                    if distance is not None:
                        distance = min(distance, last["min_distance_km"])
                    self.connection.execute(
                        """UPDATE alerts SET message = ?, min_distance_km = ?, last_seen = ?
                           WHERE id = ?""",
                        (alert.message, distance, int(now), last["id"]))

    def save_aircraft(self, rows):
        """rows: (icao24, registration, model, manufacturer, operator)."""
        with self.connection:
            self.connection.executemany(
                """INSERT INTO aircraft (icao24, registration, model, manufacturer, operator)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(icao24) DO UPDATE SET
                       registration = excluded.registration, model = excluded.model,
                       manufacturer = excluded.manufacturer, operator = excluded.operator""",
                rows)

    def import_aircraft_csv(self, path):
        """Importă un catalog CSV de aeronave. Returnează câte rânduri a citit."""
        rows = []
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as file:
            for line in csv.DictReader(file):
                # Unele fișiere pun numele și valorile între apostrofuri.
                clean = {(key or "").strip("' ").lower(): (value or "").strip("' ")
                         for key, value in line.items() if isinstance(value, str)}
                icao24 = clean.get("icao24", "").lower()
                if len(icao24) == 6:
                    rows.append((icao24, clean.get("registration", ""),
                                 clean.get("model", ""),
                                 clean.get("manufacturername", "") or clean.get("manufacturer", ""),
                                 clean.get("operator", "")))
        self.save_aircraft(rows)
        return len(rows)

    def delete_older_than(self, timestamp):
        """Șterge zborurile și alertele vechi; pozițiile lor dispar automat (CASCADE)."""
        with self.connection:
            self.connection.execute(
                "DELETE FROM tracked_flights WHERE last_seen < ?", (timestamp,))
            self.connection.execute("DELETE FROM alerts WHERE last_seen < ?", (timestamp,))

    # ---------- Citire ----------

    def get_aircraft(self, icao24):
        return self.connection.execute(
            "SELECT * FROM aircraft WHERE icao24 = ?", (icao24,)).fetchone()

    def registrations_for(self, codes):
        """Dicționar ICAO24 -> înmatriculare pentru aeronavele cerute."""
        result = {}
        for icao24 in codes:
            row = self.get_aircraft(icao24)
            if row is not None:
                result[icao24] = row["registration"]
        return result

    def search_aircraft(self, text="", limit=500):
        pattern = f"%{text.strip()}%"
        return self.connection.execute(
            """SELECT * FROM aircraft
               WHERE icao24 LIKE ? OR registration LIKE ? OR model LIKE ?
                  OR manufacturer LIKE ? OR operator LIKE ?
               ORDER BY registration = '', registration, icao24 LIMIT ?""",
            (pattern,) * 5 + (limit,)).fetchall()

    def search_flights(self, text="", limit=500):
        pattern = f"%{text.strip()}%"
        return self.connection.execute(
            """SELECT f.*, a.registration, a.model,
                      (SELECT COUNT(*) FROM flight_positions p
                       WHERE p.flight_id = f.id) AS positions
               FROM tracked_flights f
               JOIN aircraft a ON a.icao24 = f.aircraft_icao24
               WHERE f.callsign LIKE ? OR f.aircraft_icao24 LIKE ? OR a.registration LIKE ?
                  OR f.origin LIKE ? OR f.destination LIKE ?
               ORDER BY f.last_seen DESC LIMIT ?""",
            (pattern,) * 5 + (limit,)).fetchall()

    def flight_track(self, flight_id):
        """Traseul unui zbor, ca listă de dicționare în ordinea timpului."""
        rows = self.connection.execute(
            """SELECT timestamp, latitude, longitude, altitude, velocity, heading
               FROM flight_positions WHERE flight_id = ? ORDER BY timestamp""", (flight_id,))
        return [dict(row) for row in rows]

    def recent_alerts(self, limit=200):
        return self.connection.execute(
            "SELECT * FROM alerts ORDER BY last_seen DESC, id DESC LIMIT ?",
            (limit,)).fetchall()

    def positions_since(self, since, limit=50000):
        """Cele mai noi poziții (latitudine, longitudine), pentru harta densității."""
        rows = self.connection.execute(
            """SELECT latitude, longitude FROM flight_positions
               WHERE timestamp >= ? ORDER BY id DESC LIMIT ?""", (since, limit))
        return [(row["latitude"], row["longitude"]) for row in rows]

    def count_flights_since(self, since):
        return self.connection.execute(
            "SELECT COUNT(*) FROM tracked_flights WHERE last_seen >= ?", (since,)).fetchone()[0]

    # ---------- Statistici ----------

    def flights_per_hour(self, since):
        """Listă cu 24 de valori: câte zboruri au început în fiecare oră."""
        hours = [0] * 24
        rows = self.connection.execute(
            """SELECT CAST(strftime('%H', first_seen, 'unixepoch', 'localtime') AS INTEGER)
                      AS hour, COUNT(*) AS total
               FROM tracked_flights WHERE first_seen >= ? GROUP BY hour""", (since,))
        for row in rows:
            hours[row["hour"]] = row["total"]
        return hours

    def _value_per_flight(self, expression, since):
        # expression vine doar din cele două metode de mai jos, nu de la utilizator.
        rows = self.connection.execute(
            f"""SELECT {expression} AS value FROM flight_positions p
                JOIN tracked_flights f ON f.id = p.flight_id
                WHERE f.last_seen >= ? GROUP BY f.id HAVING value IS NOT NULL""", (since,))
        return [row["value"] for row in rows]

    def max_altitudes_since(self, since):
        return self._value_per_flight("MAX(p.altitude)", since)

    def average_speeds_since(self, since):
        return self._value_per_flight("AVG(p.velocity)", since)

    def callsigns_since(self, since):
        rows = self.connection.execute(
            "SELECT callsign FROM tracked_flights WHERE last_seen >= ?", (since,))
        return [row["callsign"] for row in rows]

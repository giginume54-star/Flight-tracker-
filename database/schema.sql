-- Aeronavele cunoscute (date de catalog, nu date observate)
CREATE TABLE IF NOT EXISTS aircraft (
    id INTEGER PRIMARY KEY,
    icao24 TEXT NOT NULL UNIQUE,
    registration TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    manufacturer TEXT NOT NULL DEFAULT '',
    operator TEXT NOT NULL DEFAULT ''
);

-- Un rând pentru fiecare zbor urmărit
CREATE TABLE IF NOT EXISTS tracked_flights (
    id INTEGER PRIMARY KEY,
    callsign TEXT NOT NULL DEFAULT '',
    aircraft_icao24 TEXT NOT NULL REFERENCES aircraft(icao24),
    origin TEXT NOT NULL DEFAULT '',
    destination TEXT NOT NULL DEFAULT '',
    first_seen INTEGER NOT NULL,
    last_seen INTEGER NOT NULL
);

-- Pozițiile fiecărui zbor (un zbor are mai multe poziții)
CREATE TABLE IF NOT EXISTS flight_positions (
    id INTEGER PRIMARY KEY,
    flight_id INTEGER NOT NULL REFERENCES tracked_flights(id) ON DELETE CASCADE,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    altitude REAL,
    velocity REAL,
    heading REAL,
    timestamp INTEGER NOT NULL,
    UNIQUE (flight_id, timestamp)
);

-- Alertele: apropieri între două aeronave sau coduri de urgență
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    icao24_a TEXT NOT NULL REFERENCES aircraft(icao24),
    icao24_b TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    min_distance_km REAL,
    first_seen INTEGER NOT NULL,
    last_seen INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_alerts_last_seen
    ON alerts(last_seen);
CREATE INDEX IF NOT EXISTS idx_flights_aircraft
    ON tracked_flights(aircraft_icao24, last_seen);
CREATE INDEX IF NOT EXISTS idx_flights_last_seen
    ON tracked_flights(last_seen);
CREATE INDEX IF NOT EXISTS idx_flights_first_seen
    ON tracked_flights(first_seen);

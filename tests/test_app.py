"""Teste automate. Rulare: python -m pytest"""
import pytest
import requests

from database.database import Database
from descarca_harta import extract_outlines
from models.flight_state import FlightState, format_value
from services import geo, opensky_source
from services.demo_source import FLEET, DemoSource, demo_aircraft, generate_history
from services.opensky_source import DataSourceError, OpenSkySource, parse_state, request_cost
from services.reference_data import airline_name
from services.search import search_states
from services.statistics import average, build_statistics

NOW = 1_800_000_000
ROW = ["4CA123", "ROT301  ", "Romania", NOW, NOW, 26.1, 44.5, 10668.0, False,
       231.5, 270.0, 0.0, None, 10700.0, "1000", False, 0]


def state(timestamp=NOW, callsign="ROT301", **changes):
    values = dict(icao24="4ca123", callsign=callsign, latitude=44.5, longitude=26.1,
                  altitude_m=10668.0, velocity_ms=231.5, heading=270.0,
                  vertical_rate_ms=0.0, on_ground=False, timestamp=timestamp)
    values.update(changes)
    return FlightState(**values)


@pytest.fixture
def db():
    database = Database(":memory:")
    yield database
    database.close()


def test_units():
    assert format_value(state().altitude_ft, "ft") == "35,000 ft"
    assert format_value(state().speed_kt, "kt") == "450 kt"
    assert format_value(None, "ft") == "necunoscut"


def test_projection_is_reversible():
    x, y = geo.to_pixels(44.57, 26.10, 7)
    assert geo.to_lat_lon(x, y, 7) == pytest.approx((44.57, 26.10))
    assert geo.to_pixels(0, 0, 0) == pytest.approx((128, 128))


def test_distance_and_bearing():
    assert geo.distance_km(0, 0, 0, 1) == pytest.approx(111.2, abs=0.1)
    assert geo.bearing(0, 0, 0, 1) == pytest.approx(90)
    assert geo.bearing(1, 0, 0, 0) == pytest.approx(180)


def test_visible_tiles_stay_on_map():
    assert geo.visible_tiles(-300, -300, 900, 900, 0) == [(0, 0)]


def test_parse_opensky_row():
    parsed = parse_state(ROW)
    assert (parsed.icao24, parsed.callsign) == ("4ca123", "ROT301")
    assert (parsed.latitude, parsed.longitude) == (44.5, 26.1)
    assert parse_state(ROW[:5] + [None, None] + ROW[7:]) is None


def test_request_cost():
    assert request_cost((43.5, 48.4, 20.2, 29.8)) == 2
    assert request_cost((35, 65, -12, 40)) == 4


class FakeResponse:
    def __init__(self, status, data=None, headers=None):
        self.status_code, self.data, self.headers = status, data, headers or {}

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def test_opensky_success_and_empty(monkeypatch):
    source = OpenSkySource((43, 48, 20, 30))
    monkeypatch.setattr(opensky_source.requests, "get",
                        lambda *a, **k: FakeResponse(200, {"states": [ROW]}))
    assert len(source.fetch()) == 1
    monkeypatch.setattr(opensky_source.requests, "get",
                        lambda *a, **k: FakeResponse(200, {"states": None}))
    assert source.fetch() == []


def test_opensky_rate_limit_and_no_internet(monkeypatch):
    source = OpenSkySource((43, 48, 20, 30))
    limited = FakeResponse(429, headers={"X-Rate-Limit-Retry-After-Seconds": "120"})
    monkeypatch.setattr(opensky_source.requests, "get", lambda *a, **k: limited)
    with pytest.raises(DataSourceError) as error:
        source.fetch()
    assert error.value.retry_after == 120

    def offline(*args, **kwargs):
        raise requests.ConnectionError()
    monkeypatch.setattr(opensky_source.requests, "get", offline)
    with pytest.raises(DataSourceError):
        source.fetch()


def test_opensky_token_is_reused(monkeypatch):
    calls = []

    def post(*args, **kwargs):
        calls.append(kwargs["data"]["grant_type"])
        return FakeResponse(200, {"access_token": "abc", "expires_in": 1800})
    monkeypatch.setattr(opensky_source.requests, "post", post)
    source = OpenSkySource((43, 48, 20, 30), "id", "secret")
    assert source.get_headers() == {"Authorization": "Bearer abc"}
    source.get_headers()
    assert calls == ["client_credentials"]


def test_demo_flies_and_lands():
    source = DemoSource()
    seen_ground = seen_air = False
    for minute in range(120):
        states = source.fetch(NOW + minute * 60)
        assert len(states) == len(FLEET)
        for item in states:
            assert 0 <= item.altitude_ft <= 40001 and 0 <= item.heading < 360
            seen_ground |= item.on_ground
            seen_air |= not item.on_ground
    assert seen_ground and seen_air


def test_demo_motion_matches_speed():
    source = DemoSource()
    pairs = zip(source.fetch(NOW), source.fetch(NOW + 6))      # 6 s = 1 min simulat
    for a, b in pairs:
        if a.on_ground or b.on_ground or a.callsign != b.callsign:
            continue
        km = geo.distance_km(a.latitude, a.longitude, b.latitude, b.longitude)
        assert km == pytest.approx(a.velocity_ms * 60 / 1000, rel=0.12)


def test_positions_are_grouped_into_flights(db):
    db.save_states([state(NOW)])
    db.save_states([state(NOW)])                          # duplicat, ignorat
    db.save_states([state(NOW + 60, callsign="")])        # callsign lipsă
    db.save_states([state(NOW + 120)])
    flights = db.search_flights()
    assert len(flights) == 1
    assert (flights[0]["positions"], flights[0]["callsign"]) == (3, "ROT301")
    db.save_states([state(NOW + 180, callsign="ROT302")])          # alt callsign
    db.save_states([state(NOW + 180 + 3600, callsign="ROT302")])   # pauză mare
    db.save_states([state(NOW + 9000, on_ground=True)])            # la sol
    assert len(db.search_flights()) == 3


def test_delete_old_flights_removes_positions(db):
    db.save_states([state(NOW)])
    db.delete_older_than(NOW + 1)
    assert db.connection.execute("SELECT COUNT(*) FROM flight_positions").fetchone()[0] == 0


def test_sql_injection_is_harmless(db):
    db.save_states([state()])
    assert db.search_flights("'; DROP TABLE aircraft; --") == []
    assert len(db.search_aircraft()) == 1


def test_csv_import(db, tmp_path):
    file = tmp_path / "aircraft.csv"
    file.write_text("'icao24','registration','manufacturername','model','operator'\n"
                    "'4CA123','YR-ABC','Airbus','A320','TAROM'\n'rau','','','',''\n")
    assert db.import_aircraft_csv(file) == 1
    assert db.get_aircraft("4ca123")["registration"] == "YR-ABC"


def test_search():
    states = DemoSource().fetch(NOW)
    registrations = {row[0]: row[1] for row in demo_aircraft()}
    assert len(search_states(states, "", registrations)) == len(FLEET)
    assert len(search_states(states, "iasi", registrations)) == 3
    assert len(search_states(states, "demo-01", registrations)) == 1
    assert len(search_states(states, "danubia", registrations)) == 3
    assert search_states(states, "zzz", registrations) == []
    assert airline_name("ROT301") == "TAROM"


def test_statistics_from_demo_history(db):
    db.save_aircraft(demo_aircraft())
    db.save_states(generate_history(NOW))
    stats = build_statistics(db, NOW)
    flights = db.count_flights_since(NOW - 86400)
    assert flights > 50
    assert sum(stats["hours"]) == flights == len(stats["altitudes_ft"])
    assert sum(count for _, count in stats["airlines"]) == flights
    assert average([]) is None and average([1, None, 3]) == 2


def test_extract_outlines():
    square = [[20, 45], [21, 45], [21, 46], [20, 45]]
    far = [[100, 0], [101, 0], [101, 1], [100, 0]]
    data = {"features": [
        {"geometry": {"type": "Polygon", "coordinates": [square]}},
        {"geometry": {"type": "MultiPolygon", "coordinates": [[square], [far]]}}]}
    assert len(extract_outlines(data)) == 2

import random

import pytest

from database.database import Database
from services import analysis
from services.demo_source import DemoSource, demo_aircraft, generate_history
from services.export import export_report_pdf, export_track_csv
from services.replay import position_at
from services.statistics import build_statistics
from tests.test_app import NOW, db, state        # noqa: F401


def test_flight_phases():
    assert analysis.flight_phase(state(vertical_rate_ms=8)) == "Urcare"
    assert analysis.flight_phase(state(vertical_rate_ms=-8)) == "Coborâre"
    assert analysis.flight_phase(state()) == "Croazieră"
    assert analysis.flight_phase(state(vertical_rate_ms=None)) == "Necunoscută"
    assert analysis.flight_phase(state(on_ground=True)) == "La sol"


def test_prediction_north_and_unknown():
    lat, lon = analysis.predict_position(state(heading=0, velocity_ms=1112), 100)
    assert (lat, lon) == pytest.approx((45.5, 26.1))
    assert analysis.predict_position(state(heading=None), 100) == (44.5, 26.1)


def head_on_pair(**changes):
    """Două avioane la 40 km, unul spre celălalt, cu 200 m/s fiecare."""
    a = state(icao24="aaaaaa", latitude=0, longitude=20, heading=90, velocity_ms=200)
    b = state(icao24="bbbbbb", latitude=0, longitude=20 + 40 / 111.2, heading=270,
              velocity_ms=200, **changes)
    return a, b


def test_closest_approach_head_on():
    seconds, distance, height = analysis.closest_approach(*head_on_pair())
    assert seconds == pytest.approx(100)        # 40 km / 0,4 km/s
    assert distance == pytest.approx(0, abs=1e-6) and height == 0


def test_alerts_respect_limits():
    assert len(analysis.find_alerts(head_on_pair())) == 1
    assert analysis.find_alerts(head_on_pair(altitude_m=11500)) == []     # separate vertical
    assert analysis.find_alerts(head_on_pair(altitude_m=None)) == []
    assert analysis.find_alerts(head_on_pair(timestamp=NOW - 300)) == []  # poziție veche
    assert analysis.find_alerts([]) == []


def test_emergency_alert():
    alerts = analysis.find_alerts([state(squawk="7700", altitude_m=None)])
    assert [a.kind for a in alerts] == ["urgență"]


def test_grid_finds_same_conflicts_as_all_pairs():
    generator = random.Random(3)
    states = [state(icao24=f"{i:06x}", latitude=generator.uniform(36, 64),
                    longitude=generator.uniform(-10, 38), heading=generator.uniform(0, 360),
                    velocity_ms=generator.uniform(100, 280),
                    altitude_m=generator.choice([9000, 9200, 10500])) for i in range(400)]
    expected = set()
    for i, a in enumerate(states):
        for b in states[i + 1:]:
            _, distance, height = analysis.closest_approach(a, b)
            if distance < 9.26 and height < analysis.VERTICAL_LIMIT_M:
                expected.add((a.icao24, b.icao24))
    found = [(a.icao24_a, a.icao24_b) for a in analysis.find_alerts(states)]
    assert expected and set(found) == expected and len(found) == len(expected)
    pairs = sum(1 for _ in analysis.candidate_pairs(states, 9.26))
    assert pairs < 400 * 399 / 2 / 5            # de cel puțin 5 ori mai puține


def test_alerts_are_saved_once(db):             # noqa: F811
    alert = analysis.find_alerts(head_on_pair())[0]
    alert.distance_km = 4
    db.save_alerts([alert], NOW)
    alert.distance_km = 6
    db.save_alerts([alert], NOW + 10)
    rows = db.recent_alerts()
    assert len(rows) == 1
    assert (rows[0]["min_distance_km"], rows[0]["last_seen"]) == (4, NOW + 10)
    db.save_alerts([alert], NOW + 1000)
    assert len(db.recent_alerts()) == 2


def test_demo_scenario():
    source = DemoSource()
    source.start_scenario(NOW)
    alerts = analysis.find_alerts(source.fetch(NOW + 30))
    pairs = {(a.icao24_a, a.icao24_b) for a in alerts}
    assert ("de0f01", "de0f02") in pairs and ("de0f03", "") in pairs
    assert len(source.fetch(NOW + 80)) == 14    # incidentul s-a încheiat


def test_replay():
    track = [dict(timestamp=0, latitude=44, longitude=20, altitude=0, velocity=100, heading=350),
             dict(timestamp=100, latitude=46, longitude=22, altitude=None, velocity=200, heading=10)]
    middle = position_at(track, 50)
    assert (middle["latitude"], middle["velocity"]) == (45, 150)
    assert middle["heading"] == pytest.approx(0)
    assert middle["altitude"] is None
    assert position_at(track, -5) == track[0] and position_at(track, 500) == track[1]


def test_exports(db, tmp_path):                 # noqa: F811
    db.save_aircraft(demo_aircraft())
    db.save_states(generate_history(NOW))
    track = db.flight_track(1)
    export_track_csv(tmp_path / "zbor.csv", track)
    assert len((tmp_path / "zbor.csv").read_text("utf-8-sig").splitlines()) == len(track) + 1
    db.save_alerts(analysis.find_alerts(head_on_pair()), NOW)
    export_report_pdf(tmp_path / "raport.pdf", build_statistics(db, NOW), 5,
                      db.recent_alerts(), "Demo")
    assert (tmp_path / "raport.pdf").read_bytes().startswith(b"%PDF")


def test_empty_report(tmp_path):
    database = Database(":memory:")
    export_report_pdf(tmp_path / "gol.pdf", build_statistics(database, NOW), 0, [], "Live")
    database.close()

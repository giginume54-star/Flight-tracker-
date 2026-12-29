"""Configurarea aplicației: căi de fișiere, regiuni și setările utilizatorului."""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"        # aici apar bazele de date și setările
ASSETS_DIR = BASE_DIR / "assets"
SETTINGS_FILE = DATA_DIR / "settings.json"

# Regiune: (latitudine min, latitudine max, longitudine min, longitudine max)
REGIONS = {
    "România": (43.5, 48.4, 20.2, 29.8),
    "Europa Centrală și de Est": (40.0, 55.0, 10.0, 32.0),
    "Europa": (35.0, 65.0, -12.0, 40.0),
}

# Zoom-ul potrivit pentru a vedea toată regiunea
REGION_ZOOM = {"România": 7, "Europa Centrală și de Est": 5, "Europa": 4}

DEFAULT_SETTINGS = {
    "mode": "demo",              # "demo" sau "live"
    "region": "România",
    "refresh_seconds": 30,       # folosit doar în modul Live
    "online_map": True,          # fundal OpenStreetMap când există internet
    "alert_distance_nm": 5,      # sub această distanță apare o alertă
    "client_id": "",             # cont OpenSky (opțional)
    "client_secret": "",
}


def load_settings():
    """Citește setările; ce lipsește se completează cu valorile implicite."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        for key in DEFAULT_SETTINGS:
            if key in saved:
                settings[key] = saved[key]
    except (OSError, ValueError):
        pass    # prima pornire sau fișier stricat: rămân valorile implicite
    if settings["region"] not in REGIONS:
        settings["region"] = DEFAULT_SETTINGS["region"]
    return settings


def save_settings(settings):
    DATA_DIR.mkdir(exist_ok=True)
    text = json.dumps(settings, indent=2, ensure_ascii=False)
    SETTINGS_FILE.write_text(text, encoding="utf-8")

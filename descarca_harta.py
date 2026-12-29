"""Rulează o singură dată, cu internet: descarcă granițele țărilor.

Sursa: Natural Earth (domeniu public). Fără acest fișier aplicația merge,
dar offline arată doar conturul aproximativ al României.
"""
import json

import requests

from config import ASSETS_DIR

URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
       "master/geojson/ne_50m_admin_0_countries.geojson")


def extract_outlines(geojson):
    """Păstrează contururile din Europa și împrejurimi, cu 3 zecimale."""
    outlines = []
    for feature in geojson["features"]:
        geometry = feature["geometry"]
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        for polygon in polygons:
            ring = polygon[0]       # primul inel este conturul exterior
            if any(-25 < p[0] < 60 and 25 < p[1] < 72 for p in ring):
                outlines.append([[round(p[0], 3), round(p[1], 3)] for p in ring])
    return outlines


if __name__ == "__main__":
    print("Descarc granițele țărilor...")
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    outlines = extract_outlines(response.json())
    (ASSETS_DIR / "countries.json").write_text(json.dumps(outlines), encoding="utf-8")
    print(f"Gata: {len(outlines)} contururi salvate în assets/countries.json")

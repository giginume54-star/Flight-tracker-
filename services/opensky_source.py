"""Sursa Live: poziții reale primite de la OpenSky Network."""
import time

import requests

from models.flight_state import FlightState

API_URL = "https://opensky-network.org/api/states/all"
TOKEN_URL = ("https://auth.opensky-network.org/auth/realms/opensky-network"
             "/protocol/openid-connect/token")


class DataSourceError(Exception):
    """Eroare pe care o putem arăta utilizatorului."""

    def __init__(self, message, retry_after=0):
        super().__init__(message)
        self.retry_after = retry_after      # secunde de așteptat


def request_cost(region):
    """Câte credite OpenSky costă o cerere, după suprafața zonei (grade pătrate)."""
    lat_min, lat_max, lon_min, lon_max = region
    area = (lat_max - lat_min) * (lon_max - lon_min)
    if area <= 25:
        return 1
    if area <= 100:
        return 2
    if area <= 400:
        return 3
    return 4


def parse_state(row):
    """Transformă o linie din răspunsul OpenSky într-un FlightState.

    OpenSky trimite liste, nu dicționare; indicii sunt cei din documentație.
    """
    longitude, latitude = row[5], row[6]
    if longitude is None or latitude is None:
        return None                         # fără poziție nu avem ce desena
    return FlightState(
        icao24=row[0].lower(), callsign=(row[1] or "").strip(),
        latitude=latitude, longitude=longitude, altitude_m=row[7],
        velocity_ms=row[9], heading=row[10], vertical_rate_ms=row[11],
        on_ground=bool(row[8]), timestamp=int(row[3] or row[4]),
        squawk=row[14] or "")


class OpenSkySource:
    name = "Live"

    def __init__(self, region, client_id="", client_secret=""):
        self.region = region
        self.client_id = client_id
        self.client_secret = client_secret
        self.token = ""
        self.token_expires = 0

    def get_headers(self):
        """Cu cont: cere un token (valabil 30 min). Fără cont: acces anonim."""
        if not (self.client_id and self.client_secret):
            return {}
        if time.time() >= self.token_expires:
            response = requests.post(TOKEN_URL, timeout=15, data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret})
            if response.status_code in (400, 401):
                raise DataSourceError("OpenSky a respins datele contului. Verifică Settings.")
            response.raise_for_status()
            answer = response.json()
            self.token = answer["access_token"]
            # Îl reînnoim cu un minut mai devreme, ca să nu expire la mijloc.
            self.token_expires = time.time() + answer.get("expires_in", 1800) - 60
        return {"Authorization": f"Bearer {self.token}"}

    def fetch(self):
        lat_min, lat_max, lon_min, lon_max = self.region
        params = {"lamin": lat_min, "lamax": lat_max, "lomin": lon_min, "lomax": lon_max}
        try:
            response = requests.get(API_URL, params=params,
                                    headers=self.get_headers(), timeout=20)
            if response.status_code == 401:
                self.token_expires = 0      # data viitoare cerem alt token
                raise DataSourceError("Autentificarea OpenSky a expirat. Reîncerc.")
            if response.status_code == 429:
                wait = int(response.headers.get("X-Rate-Limit-Retry-After-Seconds", 60))
                raise DataSourceError("Ai consumat creditele OpenSky pe moment.", wait)
            response.raise_for_status()
            rows = response.json().get("states") or []
        except (requests.RequestException, ValueError, KeyError) as error:
            raise DataSourceError("Nu pot obține date de la OpenSky. "
                                  "Verifică internetul.") from error
        states = [parse_state(row) for row in rows]
        return [state for state in states if state is not None]

"""Calcule geografice: distanțe, direcții și proiecția Mercator a hărții."""
import math

EARTH_RADIUS_KM = 6371
TILE_SIZE = 256


def distance_km(lat1, lon1, lat2, lon2):
    """Distanța pe suprafața Pământului (formula haversine)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def bearing(lat1, lon1, lat2, lon2):
    """Direcția de la punctul 1 la punctul 2, în grade (0 = nord, 90 = est)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    x = math.sin(lon2 - lon1) * math.cos(lat2)
    y = (math.cos(lat1) * math.sin(lat2)
         - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1))
    return math.degrees(math.atan2(x, y)) % 360


def interpolate(lat1, lon1, lat2, lon2, fraction):
    """Punctul aflat la o fracțiune (0..1) din drumul drept dintre două puncte.

    Pentru zboruri scurte, media ponderată a coordonatelor e suficient de bună.
    """
    return (lat1 + (lat2 - lat1) * fraction, lon1 + (lon2 - lon1) * fraction)


def to_pixels(lat, lon, zoom):
    """Proiecția Web Mercator: coordonate GPS -> pixeli pe harta lumii.

    La zoom 0 lumea are 256 x 256 pixeli; fiecare nivel dublează dimensiunea.
    """
    size = TILE_SIZE * 2 ** zoom
    lat = max(-85.0, min(85.0, lat))      # Mercator nu poate reprezenta polii
    x = (lon + 180) / 360 * size
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * size
    return x, y


def to_lat_lon(x, y, zoom):
    """Operația inversă: pixeli -> coordonate GPS."""
    size = TILE_SIZE * 2 ** zoom
    lon = x / size * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / size))))
    return lat, lon


def visible_tiles(left, top, width, height, zoom):
    """Lista pătratelor de hartă (x, y) care se văd într-un dreptunghi."""
    count = 2 ** zoom
    tiles = []
    for x in range(int(left // TILE_SIZE), int((left + width) // TILE_SIZE) + 1):
        for y in range(int(top // TILE_SIZE), int((top + height) // TILE_SIZE) + 1):
            if 0 <= x < count and 0 <= y < count:
                tiles.append((x, y))
    return tiles

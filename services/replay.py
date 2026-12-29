"""Reluarea unui zbor salvat: poziția la orice moment dintre două înregistrări."""
from bisect import bisect_right


def blend(first, second, fraction):
    """Valoarea intermediară dintre două numere; None dacă lipsește una."""
    if first is None or second is None:
        return None
    return first + (second - first) * fraction


def blend_angle(first, second, fraction):
    """Între 350° și 10° se trece prin nord, nu prin sud."""
    if first is None or second is None:
        return first
    difference = (second - first + 180) % 360 - 180
    return (first + difference * fraction) % 360


def position_at(track, timestamp):
    """Punctul estimat la un moment dat.

    track: listă de dicționare sortată după "timestamp". Căutarea binară
    (bisect) găsește vecinii în log2(n) pași, fără a parcurge toată lista.
    """
    times = [point["timestamp"] for point in track]
    index = bisect_right(times, timestamp)
    if index == 0:
        return dict(track[0])
    if index == len(track):
        return dict(track[-1])
    before, after = track[index - 1], track[index]
    fraction = (timestamp - before["timestamp"]) / (after["timestamp"] - before["timestamp"])
    return {
        "timestamp": timestamp,
        "latitude": blend(before["latitude"], after["latitude"], fraction),
        "longitude": blend(before["longitude"], after["longitude"], fraction),
        "altitude": blend(before["altitude"], after["altitude"], fraction),
        "velocity": blend(before["velocity"], after["velocity"], fraction),
        "heading": blend_angle(before["heading"], after["heading"], fraction),
    }

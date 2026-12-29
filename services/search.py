"""Căutarea în lista aeronavelor afișate."""
import unicodedata

from services.reference_data import airline_name, airport_label


def normalize(text):
    """Litere mici, fără diacritice: "Iași" -> "iasi"."""
    text = unicodedata.normalize("NFD", text.lower().strip())
    return "".join(char for char in text if unicodedata.category(char) != "Mn")


def search_states(states, text, registrations):
    """Caută după callsign, ICAO24, înmatriculare, companie și aeroport.

    registrations: dicționar ICAO24 -> înmatriculare. Aeroporturile există
    doar în Demo, fiindcă OpenSky nu le trimite odată cu poziția.
    """
    wanted = normalize(text)
    if not wanted:
        return list(states)
    results = []
    for state in states:
        fields = [state.callsign, state.icao24, registrations.get(state.icao24, "")]
        if state.callsign:
            fields.append(airline_name(state.callsign))
        if state.origin:
            fields += [airport_label(state.origin), airport_label(state.destination)]
        if any(wanted in normalize(field) for field in fields):
            results.append(state)
    return results

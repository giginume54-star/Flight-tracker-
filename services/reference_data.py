"""Date fixe: aeroporturi, companii aeriene și conturul aproximativ al României."""

# Cod ICAO: (oraș, latitudine, longitudine)
AIRPORTS = {
    "LROP": ("București", 44.572, 26.102),
    "LRCL": ("Cluj-Napoca", 46.785, 23.686),
    "LRTR": ("Timișoara", 45.810, 21.338),
    "LRIA": ("Iași", 47.178, 27.620),
    "LRSB": ("Sibiu", 45.786, 24.091),
    "LRCK": ("Constanța", 44.362, 28.488),
    "LRSV": ("Suceava", 47.688, 26.354),
    "LRCV": ("Craiova", 44.318, 23.889),
    "LHBP": ("Budapesta", 47.437, 19.256),
    "LOWW": ("Viena", 48.110, 16.570),
    "LTFM": ("Istanbul", 41.275, 28.752),
    "LBSF": ("Sofia", 42.695, 23.406),
    "LGAV": ("Atena", 37.936, 23.944),
    "EDDM": ("München", 48.354, 11.786),
    "EPWA": ("Varșovia", 52.166, 20.967),
}

# Primele 3 litere din callsign identifică de obicei compania.
AIRLINES = {
    "ROT": "TAROM", "WZZ": "Wizz Air", "WMT": "Wizz Air Malta",
    "RYR": "Ryanair", "DLH": "Lufthansa", "AUA": "Austrian Airlines",
    "THY": "Turkish Airlines", "PGT": "Pegasus", "LOT": "LOT Polish Airlines",
    "BAW": "British Airways", "AFR": "Air France", "KLM": "KLM",
    "SWR": "Swiss", "AEE": "Aegean Airlines", "QTR": "Qatar Airways",
    "UAE": "Emirates", "ELY": "El Al", "EZY": "easyJet",
    # Companii inventate, folosite doar în modul Demo:
    "DWX": "Dacia Wings (demo)", "DNX": "Danubia Air (demo)",
    "PNX": "Pontus Air (demo)", "APX": "Alpin Jet (demo)", "TST": "Test (demo)",
}


def airline_name(callsign):
    """ROT301 -> TAROM. Dacă prefixul nu e în listă -> "Necunoscută"."""
    return AIRLINES.get(callsign[:3].upper(), "Necunoscută")


def airport_label(code):
    if code in AIRPORTS:
        return f"{AIRPORTS[code][0]} ({code})"
    return code or "necunoscut"


# Contur simplificat (longitudine, latitudine), folosit cât timp nu a fost
# descărcată harta detaliată cu descarca_harta.py.
ROMANIA_OUTLINE = [
    (20.26, 46.12), (20.73, 46.17), (21.25, 46.40), (21.45, 46.70),
    (21.80, 47.05), (22.00, 47.37), (22.10, 47.60), (22.70, 47.88),
    (22.90, 48.00), (23.15, 48.10), (23.88, 47.94), (24.55, 47.95),
    (24.90, 47.72), (25.20, 47.90), (26.10, 47.98), (26.70, 48.26),
    (27.23, 47.83), (27.55, 47.45), (27.78, 47.22), (28.08, 46.98),
    (28.24, 46.64), (28.11, 46.30), (28.12, 45.91), (28.20, 45.47),
    (28.47, 45.28), (28.75, 45.23), (29.25, 45.43), (29.65, 45.35),
    (29.69, 45.15), (29.60, 44.86), (29.05, 44.70), (28.80, 44.42),
    (28.66, 44.17), (28.59, 43.80), (28.58, 43.74), (28.05, 43.83),
    (27.70, 43.96), (27.27, 44.13), (26.63, 44.06), (25.97, 43.88),
    (25.36, 43.64), (24.50, 43.75), (23.95, 43.77), (22.93, 43.98),
    (23.03, 44.10), (22.69, 44.25), (22.66, 44.62), (22.40, 44.70),
    (22.10, 44.50), (21.65, 44.70), (21.39, 44.81), (21.50, 45.13),
    (21.20, 45.25), (20.80, 45.47), (20.66, 45.78), (20.35, 46.00),
]

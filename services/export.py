"""Exportul datelor: traseul unui zbor în CSV și raportul de trafic în PDF."""
import csv
from datetime import datetime

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from models.flight_state import FEET_PER_METER, KNOTS_PER_MS
from services.charts import LIGHT, draw_statistics

A4_LANDSCAPE = (11.69, 8.27)        # în inch


def export_track_csv(path, track):
    """Scrie traseul cu ";" ca separator, ca Excel în română să-l deschidă corect."""
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["ora", "latitudine", "longitudine", "altitudine_ft",
                         "viteza_kt", "directie_grade"])
        for point in track:
            altitude, velocity = point["altitude"], point["velocity"]
            writer.writerow([
                datetime.fromtimestamp(point["timestamp"]).strftime("%Y-%m-%d %H:%M:%S"),
                point["latitude"], point["longitude"],
                "" if altitude is None else round(altitude * FEET_PER_METER),
                "" if velocity is None else round(velocity * KNOTS_PER_MS),
                "" if point["heading"] is None else round(point["heading"])])


def export_report_pdf(path, stats, flight_count, alerts, source_name):
    """Raport cu două pagini: graficele, apoi ultimele alerte."""
    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    with PdfPages(path) as pdf:
        charts = Figure(figsize=A4_LANDSCAPE, layout="constrained")
        draw_statistics(charts, stats, LIGHT)
        note = "date simulate" if source_name == "Demo" else "date OpenSky Network"
        charts.suptitle(f"Flight Tracker: raport de trafic, {now}\n"
                        f"{flight_count} zboruri în ultimele 24 h ({note})", fontsize=13)
        pdf.savefig(charts)

        page = Figure(figsize=A4_LANDSCAPE)
        page.text(0.06, 0.93, "Ultimele alerte", fontsize=15)
        if not alerts:
            page.text(0.06, 0.87, "Nu există alerte înregistrate.")
        for number, alert in enumerate(alerts[:25]):
            moment = datetime.fromtimestamp(alert["first_seen"]).strftime("%d.%m %H:%M:%S")
            page.text(0.06, 0.87 - number * 0.03,
                      f"{moment}    {alert['kind']}    {alert['message']}", fontsize=9)
        page.text(0.06, 0.04, "Alertele sunt calcule educative, nu un sistem de siguranță.",
                  fontsize=8, color="#555555")
        pdf.savefig(page)

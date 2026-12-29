"""Desenarea graficelor cu matplotlib."""
from models.flight_state import FEET_PER_METER, KNOTS_PER_MS
from services.reference_data import ROMANIA_OUTLINE

DARK = {"background": "#101a26", "panel": "#142030", "text": "#c9d5e3",
        "bar": "#ffb454", "colormap": "inferno"}
LIGHT = {"background": "#ffffff", "panel": "#ffffff", "text": "#1c2733",
         "bar": "#24608f", "colormap": "Blues"}        # pentru PDF


def style_axis(axis, theme):
    axis.set_facecolor(theme["panel"])
    axis.title.set_color(theme["text"])
    axis.xaxis.label.set_color(theme["text"])
    axis.yaxis.label.set_color(theme["text"])
    axis.tick_params(colors=theme["text"], labelsize=9)
    for border in axis.spines.values():
        border.set_visible(False)


def draw_statistics(figure, stats, theme=DARK):
    """Cinci grafice: orele, altitudinile, vitezele, companiile și densitatea."""
    figure.clear()
    figure.set_facecolor(theme["background"])
    axes = figure.subplot_mosaic([["hours", "altitudes", "density"],
                                  ["speeds", "airlines", "density"]],
                                 width_ratios=[1, 1, 1.3])
    axes["hours"].bar(range(24), stats["hours"], color=theme["bar"])
    axes["hours"].set_xticks(range(0, 24, 4))
    axes["hours"].set_xlabel("ora")
    axes["hours"].set_title("Zboruri începute pe oră")
    draw_histogram(axes["altitudes"], stats["altitudes_ft"], "Altitudinea maximă", "ft", theme)
    draw_histogram(axes["speeds"], stats["speeds_kt"], "Viteza medie", "kt", theme)
    names = [name for name, _ in reversed(stats["airlines"])]
    counts = [count for _, count in reversed(stats["airlines"])]
    axes["airlines"].barh(names, counts, color=theme["bar"])
    axes["airlines"].set_title("Zboruri pe companie")
    draw_density(axes["density"], stats["points"], theme)
    for axis in axes.values():
        style_axis(axis, theme)


def draw_empty(axis, theme):
    axis.text(0.5, 0.5, "Încă nu există date", color=theme["text"],
              ha="center", va="center", transform=axis.transAxes)


def draw_histogram(axis, values, title, unit, theme):
    if values:
        axis.hist(values, bins=10, color=theme["bar"], edgecolor=theme["panel"])
    else:
        draw_empty(axis, theme)
    axis.set_title(title)
    axis.set_xlabel(unit)
    axis.set_ylabel("zboruri")


def draw_density(axis, points, theme):
    """Harta e împărțită în hexagoane; culoarea arată câte poziții conține fiecare."""
    axis.set_title("Densitatea traficului")
    axis.set_xlabel("longitudine")
    axis.set_ylabel("latitudine")
    if not points:
        draw_empty(axis, theme)
        return
    axis.hexbin([lon for _, lon in points], [lat for lat, _ in points],
                gridsize=22, mincnt=1, bins="log", cmap=theme["colormap"], linewidths=0.2)
    outline = ROMANIA_OUTLINE + ROMANIA_OUTLINE[:1]
    axis.plot([p[0] for p in outline], [p[1] for p in outline],
              color=theme["text"], linewidth=1)


def draw_profile(figure, track, theme=DARK):
    """Altitudinea și viteza unui zbor. Returnează liniile care arată momentul curent."""
    figure.clear()
    figure.set_facecolor(theme["background"])
    if not track:
        return []
    top, bottom = figure.subplots(2, 1, sharex=True)
    start = track[0]["timestamp"]
    minutes = [(point["timestamp"] - start) / 60 for point in track]
    nan = float("nan")          # valorile lipsă lasă un gol în grafic
    altitudes = [nan if p["altitude"] is None else p["altitude"] * FEET_PER_METER for p in track]
    speeds = [nan if p["velocity"] is None else p["velocity"] * KNOTS_PER_MS for p in track]
    top.plot(minutes, altitudes, color=theme["bar"])
    top.set_ylabel("ft")
    top.set_title("Altitudine și viteză", fontsize=10)
    bottom.plot(minutes, speeds, color=theme["bar"])
    bottom.set_ylabel("kt")
    bottom.set_xlabel("minute de la prima poziție")
    cursors = []
    for axis in (top, bottom):
        style_axis(axis, theme)
        cursors.append(axis.axvline(0, color="#ff5d5d", linewidth=1.5))
    return cursors

"""Cartodiagrame PNG pentru foaia Excel 05 – Geografie, randate cu Pillow."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from math import cos, isnan, radians

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1200, 820
GREEN, YELLOW, RED = (99, 190, 123), (255, 235, 132), (248, 105, 107)
NEUTRAL, NAVY, TEXT, MUTED = (222, 228, 234), (31, 78, 121), (50, 65, 80), (105, 119, 132)
WHITE = (255, 255, 255)


def _font(size: int, bold: bool = False):
    windows = Path("C:/Windows/Fonts")
    candidates = [
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/local/share/fonts/DejaVuSans.ttf"),
         Path("/usr/local/share/fonts/DejaVuSans-Bold.ttf")),
        (windows / "arial.ttf", windows / "arialbd.ttf"),
        (windows / "calibri.ttf", windows / "calibrib.ttf"),
        (windows / "segoeui.ttf", windows / "segoeuib.ttf"),
        (Path("/Library/Fonts/Arial.ttf"), Path("/Library/Fonts/Arial Bold.ttf")),
        # macOS 10.15+ păstrează Arial în folderul de sistem „Supplemental”
        (Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
         Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
    ]
    for regular, bold_path in candidates:
        selected = bold_path if bold else regular
        if selected.is_file():
            try:
                return ImageFont.truetype(str(selected), size=size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        # Compatibilitate pentru versiunile Pillow care nu acceptă parametrul size.
        return ImageFont.load_default()


def _outer_rings(feature: dict):
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        return [coordinates[0]] if coordinates else []
    if geometry.get("type") == "MultiPolygon":
        return [polygon[0] for polygon in coordinates if polygon]
    return []


def _projection(geojson: dict, bounds: tuple[int, int, int, int]):
    points = [
        point
        for feature in geojson.get("features", [])
        for ring in _outer_rings(feature)
        for point in ring
    ]
    if not points:
        raise ValueError("GeoJSON-ul nu conține contururi geografice.")

    min_lon, max_lon = min(p[0] for p in points), max(p[0] for p in points)
    min_lat, max_lat = min(p[1] for p in points), max(p[1] for p in points)
    left, top, right, bottom = bounds

    # Corectează diferența de scară dintre gradele de longitudine și latitudine.
    longitude_scale = cos(radians((min_lat + max_lat) / 2))
    min_x, max_x = min_lon * longitude_scale, max_lon * longitude_scale
    scale = min(
        (right - left) / max(max_x - min_x, 1e-8),
        (bottom - top) / max(max_lat - min_lat, 1e-8),
    )
    map_width, map_height = (max_x - min_x) * scale, (max_lat - min_lat) * scale
    offset_x, offset_y = left + (right-left-map_width)/2, top + (bottom-top-map_height)/2

    def project(lon, lat):
        x = float(lon) * longitude_scale
        return round(offset_x + (x-min_x)*scale), round(offset_y + (max_lat-lat)*scale)
    return project


def _risk_color(rate, good: float, bad: float):
    if rate is None:
        return NEUTRAL
    good = max(0.0, min(1.0, float(good)))
    bad = max(good + 0.001, min(1.0, float(bad)))
    value = max(0.0, min(1.0, float(rate)))
    if value <= good:
        start, end, ratio = GREEN, YELLOW, value / max(good, 0.001)
    else:
        start, end = YELLOW, RED
        ratio = min(1.0, (value-good)/(bad-good))
    return tuple(round(start[i] + (end[i]-start[i])*ratio) for i in range(3))


def _lookup(table):
    rates, counts = {}, {}
    for row in table.itertuples(index=False):
        code = str(row.county_code).strip().upper()
        value = row.default_rate
        try:
            numeric_rate = None if value is None else float(value)
            rates[code] = None if numeric_rate is None or isnan(numeric_rate) else numeric_rate
        except (TypeError, ValueError):
            rates[code] = None
        counts[code] = max(0, int(row.loan_count))
    return rates, counts


def _draw_regions(draw, geojson, project, fills):
    label_font = _font(17, bold=True)
    for feature in geojson.get("features", []):
        props = feature.get("properties") or {}
        code = str(props.get("code", "")).strip().upper()
        fill = fills.get(code, NEUTRAL)
        for ring in _outer_rings(feature):
            points = [project(float(lon), float(lat)) for lon, lat in ring]
            if len(points) >= 3:
                draw.polygon(points, fill=fill, outline=WHITE, width=3)
        lon, lat = props.get("longitude"), props.get("latitude")
        if lon is not None and lat is not None:
            label = str(props.get("mnemonic") or code.replace("RO-", ""))
            x, y = project(float(lon), float(lat))
            draw.text((x, y), label, font=label_font, fill=TEXT, anchor="mm",
                      stroke_width=3, stroke_fill=WHITE)


def _legend(draw, thresholds):
    regular = _font(19)
    good = float((thresholds or {}).get("bun", 0.15))
    bad = float((thresholds or {}).get("rau", 0.30))
    items = [
        (GREEN, f"Bun: sub {good:.0%}"),
        (YELLOW, f"Mediu: {good:.0%}–{bad:.0%}"),
        (RED, f"Rău: de la {bad:.0%}"),
    ]
    x = 70
    for color, label in items:
        draw.rounded_rectangle((x, 745, x+34, 773), radius=5, fill=color)
        draw.text((x+45, 747), label, font=regular, fill=TEXT)
        x += 310


def _to_png(image):
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def render_choropleth_png(geography: dict, thresholds: dict | None = None) -> bytes:
    """Hartă de intensitate: culoarea județului reprezintă rata de neplată."""
    if not geography or not geography.get("disponibil"):
        raise ValueError("Nu există date geografice disponibile pentru hartă.")
    rates, _ = _lookup(geography["tabel"])
    good = float((thresholds or {}).get("bun", 0.15))
    bad = float((thresholds or {}).get("rau", 0.30))
    fills = {code: _risk_color(rate, good, bad) for code, rate in rates.items()}

    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((65, 30), "Rata de neplată pe județe", font=_font(36, True), fill=NAVY)
    draw.text((65, 82), "Hartă de intensitate · rău-platnici / total credite",
              font=_font(20), fill=MUTED)
    project = _projection(geography["geojson"], (55, 135, 1145, 700))
    _draw_regions(draw, geography["geojson"], project, fills)
    _legend(draw, thresholds or {})
    return _to_png(image)


def render_bubble_map_png(geography: dict, thresholds: dict | None = None) -> bytes:
    """Hartă cu cercuri proporționale: dimensiunea reprezintă numărul de credite."""
    if not geography or not geography.get("disponibil"):
        raise ValueError("Nu există date geografice disponibile pentru hartă.")
    rates, counts = _lookup(geography["tabel"])
    good = float((thresholds or {}).get("bun", 0.15))
    bad = float((thresholds or {}).get("rau", 0.30))
    colors = {code: _risk_color(rate, good, bad) for code, rate in rates.items()}
    max_count = max(counts.values(), default=0)

    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((65, 30), "Numărul de credite pe județe", font=_font(36, True), fill=NAVY)
    draw.text((65, 82), "Cerc proporțional cu numărul de credite · culoare în funcție de rata de neplată",
              font=_font(20), fill=MUTED)
    project = _projection(geography["geojson"], (55, 135, 1145, 700))
    neutral = {
        str(f.get("properties", {}).get("code", "")).upper(): (235, 239, 243)
        for f in geography["geojson"].get("features", [])
    }
    _draw_regions(draw, geography["geojson"], project, neutral)

    for feature in geography["geojson"].get("features", []):
        props = feature.get("properties") or {}
        code = str(props.get("code", "")).strip().upper()
        count = counts.get(code, 0)
        lon, lat = props.get("longitude"), props.get("latitude")
        if count <= 0 or max_count <= 0 or lon is None or lat is None:
            continue
        x, y = project(float(lon), float(lat))
        radius = 7 + 27 * (count / max_count) ** 0.5
        draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                     fill=colors.get(code, NEUTRAL), outline=NAVY, width=3)

    _legend(draw, thresholds or {})
    return _to_png(image)


def _share_color(value, maximum):
    """Gradient albastru pentru ponderea județului în totalul creditelor."""
    if value is None:
        return NEUTRAL
    low = (232, 241, 250)
    mid = (91, 155, 213)
    high = (31, 78, 121)
    ratio = 0.0 if maximum <= 0 else max(0.0, min(1.0, float(value) / maximum))
    start, end, part = (low, mid, ratio * 2) if ratio <= 0.5 else (mid, high, (ratio - 0.5) * 2)
    return tuple(round(start[i] + (end[i] - start[i]) * part) for i in range(3))


def render_credit_share_choropleth_png(geography: dict) -> bytes:
    """Hartă de intensitate: culoarea județului reprezintă ponderea în totalul creditelor."""
    if not geography or not geography.get("disponibil"):
        raise ValueError("Nu există date geografice disponibile pentru hartă.")

    table = geography["tabel"]
    shares = {}
    for row in table.itertuples(index=False):
        code = str(row.county_code).strip().upper()
        value = row.credit_share
        try:
            numeric = None if value is None else float(value)
            shares[code] = None if numeric is None or isnan(numeric) else numeric
        except (TypeError, ValueError):
            shares[code] = None

    valid = [value for value in shares.values() if value is not None]
    maximum = max(valid, default=0.0)
    fills = {code: _share_color(value, maximum) for code, value in shares.items()}

    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((65, 30), "Ponderea creditelor pe județe", font=_font(36, True), fill=NAVY)
    draw.text(
        (65, 82),
        "Ponderea numărului de credite din fiecare județ în totalul filtrat",
        font=_font(20),
        fill=MUTED,
    )
    project = _projection(geography["geojson"], (55, 135, 1145, 700))
    _draw_regions(draw, geography["geojson"], project, fills)

    regular = _font(19)
    values = [0.0, maximum / 2, maximum]
    labels = [f"{value:.2%}" for value in values]
    colors = [(232, 241, 250), (91, 155, 213), (31, 78, 121)]
    x_positions = [70, 430, 790]
    for x, color, label in zip(x_positions, colors, labels):
        draw.rounded_rectangle((x, 745, x + 34, 773), radius=5, fill=color)
        draw.text((x + 45, 747), label, font=regular, fill=TEXT)

    return _to_png(image)

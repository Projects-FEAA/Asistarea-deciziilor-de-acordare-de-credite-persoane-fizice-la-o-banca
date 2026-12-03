"""Generator PDF pentru raportul complet SAD. Primește report_data și întoarce bytes."""
from __future__ import annotations

from io import BytesIO
from math import ceil, isfinite
from pathlib import Path

import pandas as pd
from reportlab.lib import colors

from module.data_loader import TIPURI_CREDIT
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)
from reportlab.graphics.shapes import Drawing, Line, Polygon, String
from reportlab.graphics.charts.piecharts import Pie

NAVY = colors.HexColor("#1F4E79")
BLUE = colors.HexColor("#5B9BD5")
LIGHT_BLUE = colors.HexColor("#EEF2F7")
GREEN = colors.HexColor("#63BE7B")
YELLOW = colors.HexColor("#FFEB84")
RED = colors.HexColor("#F8696B")
GREY = colors.HexColor("#5A6B7B")
BORDER = colors.HexColor("#D9E1EA")


FONT_REGULAR = None
FONT_BOLD = None


def _register_fonts():
    """Încorporează un font TrueType cu suport complet pentru diacritice românești."""
    global FONT_REGULAR, FONT_BOLD
    registered = pdfmetrics.getRegisteredFontNames()
    if "SAD-Regular" in registered and "SAD-Bold" in registered:
        FONT_REGULAR, FONT_BOLD = "SAD-Regular", "SAD-Bold"
        return

    windows_fonts = Path("C:/Windows/Fonts")
    choices = [
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/local/share/fonts/DejaVuSans.ttf"),
         Path("/usr/local/share/fonts/DejaVuSans-Bold.ttf")),
        (windows_fonts / "arial.ttf", windows_fonts / "arialbd.ttf"),
        (windows_fonts / "calibri.ttf", windows_fonts / "calibrib.ttf"),
        (windows_fonts / "segoeui.ttf", windows_fonts / "segoeuib.ttf"),
        (Path("/Library/Fonts/Arial.ttf"), Path("/Library/Fonts/Arial Bold.ttf")),
        (Path("/Library/Fonts/Microsoft/Arial.ttf"), Path("/Library/Fonts/Microsoft/Arial Bold.ttf")),
        # macOS 10.15+ păstrează Arial în folderul de sistem „Supplemental”
        (Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
         Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
        (Path("/Library/Fonts/Arial Unicode.ttf"), Path("/Library/Fonts/Arial Unicode.ttf")),
    ]
    for regular, bold in choices:
        if regular.is_file():
            pdfmetrics.registerFont(TTFont("SAD-Regular", str(regular)))
            pdfmetrics.registerFont(TTFont("SAD-Bold", str(bold if bold.is_file() else regular)))
            pdfmetrics.registerFontFamily("SAD-Regular", normal="SAD-Regular", bold="SAD-Bold")
            FONT_REGULAR, FONT_BOLD = "SAD-Regular", "SAD-Bold"
            return

    raise RuntimeError(
        "Nu a fost găsit un font TrueType cu diacritice românești. "
        "Instalați DejaVu Sans sau asigurați-vă că Arial este instalat."
    )


def _string(*args, **kwargs):
    """Text vectorial ReportLab cu fontul Unicode încorporat."""
    _register_fonts()
    kwargs.setdefault("fontName", FONT_REGULAR)
    return String(*args, **kwargs)


def _styles():
    _register_fonts()
    font, bold = FONT_REGULAR, FONT_BOLD
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SADTitle", parent=styles["Title"], fontName=bold,
        fontSize=21, leading=26, textColor=NAVY, alignment=TA_LEFT, spaceAfter=8 * mm))
    styles.add(ParagraphStyle(name="SADSubtitle", parent=styles["Normal"], fontName=font,
        fontSize=9, leading=13, textColor=GREY, spaceAfter=4 * mm))
    styles.add(ParagraphStyle(name="SADH1", parent=styles["Heading1"], fontName=bold,
        fontSize=15, leading=19, textColor=NAVY, spaceBefore=2 * mm, spaceAfter=4 * mm))
    styles.add(ParagraphStyle(name="SADH2", parent=styles["Heading2"], fontName=bold,
        fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=3 * mm, spaceAfter=2 * mm))
    styles.add(ParagraphStyle(name="SADBody", parent=styles["BodyText"], fontName=font,
        fontSize=8.5, leading=12, textColor=colors.HexColor("#25313C"), spaceAfter=2 * mm))
    styles.add(ParagraphStyle(name="SADSmall", parent=styles["BodyText"], fontName=font,
        fontSize=7, leading=9, textColor=GREY))
    styles.add(ParagraphStyle(name="SADCell", parent=styles["BodyText"], fontName=font,
        fontSize=7, leading=9, wordWrap="CJK"))
    styles.add(ParagraphStyle(name="SADCellHeader", parent=styles["BodyText"], fontName=bold,
        fontSize=7, leading=9, textColor=colors.white))
    return styles


def _p(value, style):
    text = "—" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
    return Paragraph(text, style)


def _fmt(value, decimals=0):
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.{decimals}f}"


def _table(rows, styles, widths=None):
    data = []
    for i, row in enumerate(rows):
        cell_style = styles["SADCellHeader"] if i == 0 else styles["SADCell"]
        # O celulă poate fi deja un Paragraph (ex. textul colorat al evaluării)
        data.append([v if isinstance(v, Paragraph) else _p(v, cell_style) for v in row])
    result = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BLUE]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return result


def _nivel_risc(rata_procent, thresholds):
    """Nivelul de risc al unei rate de neplată (în procente), după pragurile raportului."""
    rata = float(rata_procent) / 100
    if rata >= thresholds["rau"]:
        return "rau"
    if rata >= thresholds["bun"]:
        return "mediu"
    return "bun"


# Nuanța de fundal a celulei și culoarea textului pentru fiecare nivel de risc
CULORI_RISC = {
    "bun": (colors.HexColor("#D9F0DF"), colors.HexColor("#1E7B34")),
    "mediu": (colors.HexColor("#FFF4CC"), colors.HexColor("#9A6B00")),
    "rau": (colors.HexColor("#FBD5D5"), colors.HexColor("#B42318")),
}
TEXT_RISC = {"bun": "● Bun", "mediu": "● Mediu", "rau": "● Rău"}


def _eticheta_evaluare(rata_procent, thresholds, styles):
    """Textul „● Bun / ● Mediu / ● Rău”, colorat după nivelul de risc."""
    nivel = _nivel_risc(rata_procent, thresholds)
    culoare = CULORI_RISC[nivel][1].hexval().replace("0x", "#")
    return Paragraph(f'<font color="{culoare}"><b>{TEXT_RISC[nivel]}</b></font>', styles["SADCell"])


def _stil_evaluare(rand, col_rata, rata_procent, thresholds):
    """Nuanța de fundal (verde / galben / roșu) pentru rata de neplată și evaluarea de lângă ea."""
    fundal, _ = CULORI_RISC[_nivel_risc(rata_procent, thresholds)]
    return [("BACKGROUND", (col_rata, rand), (-1, rand), fundal)]


def _legenda_evaluare(thresholds):
    return (f"Evaluare: ● Bun – rata de neplată sub {thresholds['bun']:.0%}; "
            f"● Mediu – între {thresholds['bun']:.0%} și {thresholds['rau']:.0%}; "
            f"● Rău – de la {thresholds['rau']:.0%} în sus (praguri alese în aplicație).")


def _bar_chart(labels, values, title, width=480, height=190):
    drawing = Drawing(width, height)
    drawing.add(_string(4, height - 14, title, fontName=FONT_BOLD, fontSize=9, fillColor=NAVY))
    vals = [float(v or 0) for v in values]
    if not labels or not vals:
        drawing.add(_string(4, height / 2, "Nu există suficiente date pentru grafic.", fontSize=8, fillColor=GREY))
        return drawing
    maximum = max(vals + [1])
    left, right, bottom, top = 105, width - 12, 24, height - 33
    row_h = (top - bottom) / max(1, len(labels))
    bar_h = min(13, row_h * 0.62)
    for i, (label, value) in enumerate(zip(labels, vals)):
        y = top - (i + 1) * row_h + (row_h - bar_h) / 2
        drawing.add(_string(4, y + 2, str(label)[:20], fontSize=7, fillColor=GREY))
        bar_w = (right - left) * max(0, value) / maximum
        drawing.add(Polygon([left, y, left + bar_w, y, left + bar_w, y + bar_h, left, y + bar_h],
                           fillColor=BLUE, strokeColor=BLUE))
        drawing.add(_string(min(left + bar_w + 4, right - 35), y + 2, _fmt(value, 1),
                           fontSize=6.5, fillColor=GREY))
    return drawing


def _pie_chart(labels, values, title, width=470, height=190):
    drawing = Drawing(width, height)
    drawing.add(_string(4, height - 14, title, fontName=FONT_BOLD, fontSize=9, fillColor=NAVY))
    vals = [max(0, float(v or 0)) for v in values]
    if not vals or sum(vals) <= 0:
        drawing.add(_string(4, height / 2, "Nu există suficiente date pentru grafic.", fontSize=8, fillColor=GREY))
        return drawing
    pie = Pie()
    pie.x, pie.y, pie.width, pie.height = 15, 5, 135, 135
    pie.data, pie.labels, pie.slices.strokeWidth = vals, None, 0.5
    palette = [NAVY, BLUE, GREEN, YELLOW, RED, colors.HexColor("#9B8AC4")]
    for i in range(len(vals)):
        pie.slices[i].fillColor = palette[i % len(palette)]
    drawing.add(pie)
    total = sum(vals)
    for i, (label, value) in enumerate(zip(labels, vals)):
        y = height - 38 - i * 18
        drawing.add(Polygon([175, y - 2, 185, y - 2, 185, y + 8, 175, y + 8],
                            fillColor=palette[i % len(palette)], strokeColor=palette[i % len(palette)]))
        drawing.add(_string(192, y, f"{str(label)[:32]} – {value:,.0f} ({value / total:.1%})",
                          fontSize=7.5, fillColor=GREY))
    return drawing


def _line_chart(labels, values, title, width=480, height=180):
    drawing = Drawing(width, height)
    drawing.add(_string(4, height - 14, title, fontName=FONT_BOLD, fontSize=9, fillColor=NAVY))

    # Ignorăm valorile lipsă sau infinite, păstrând eticheta corespunzătoare.
    valid = []
    for label, value in zip(labels, values):
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if isfinite(numeric):
            valid.append((str(label), numeric))

    if len(valid) < 2:
        drawing.add(_string(4, height / 2, "Nu există suficiente perioade pentru grafic.", fontSize=8, fillColor=GREY))
        return drawing

    chart_labels = [item[0] for item in valid]
    vals = [item[1] for item in valid]
    left, right, bottom, top = 42, width - 12, 28, height - 32
    minimum, maximum = min(vals), max(vals)
    span = maximum - minimum
    points = []
    for i, value in enumerate(vals):
        x = left + (right - left) * i / (len(vals) - 1)
        y = (bottom + top) / 2 if span == 0 else bottom + (top - bottom) * (value - minimum) / span
        points.append((x, y))

    drawing.add(Line(left, bottom, right, bottom, strokeColor=BORDER))
    for a, b in zip(points, points[1:]):
        drawing.add(Line(a[0], a[1], b[0], b[1], strokeColor=BLUE, strokeWidth=1.8))

    # Maximum 7 etichete pe axa X, pentru a evita suprapunerea lunilor.
    tick_step = max(1, ceil((len(chart_labels) - 1) / 6))
    tick_indices = set(range(0, len(chart_labels), tick_step))
    tick_indices.add(len(chart_labels) - 1)
    for i in sorted(tick_indices):
        x, _ = points[i]
        label = chart_labels[i]
        label_width = pdfmetrics.stringWidth(label, FONT_REGULAR, 6)
        label_x = max(2, min(x - label_width / 2, width - label_width - 2))
        drawing.add(_string(label_x, bottom - 13, label, fontSize=6, fillColor=GREY))
    return drawing


def _geo_map_drawing(geography, width=480, height=250):
    drawing = Drawing(width, height)
    if not geography or not geography.get("disponibil"):
        drawing.add(_string(5, height / 2,
            "Harta nu este disponibilă: nu există o sursă geografică validată.",
            fontSize=8, fillColor=RED))
        return drawing
    geojson, table = geography["geojson"], geography["tabel"]
    rates = {
        str(r.county_code).upper(): float(r.default_rate)
        for r in table.itertuples()
        if not pd.isna(r.default_rate)
    }
    max_rate = max(rates.values()) if rates else 1
    all_points = []
    for feature in geojson.get("features", []):
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates", [])
        polygons = [coords] if geom.get("type") == "Polygon" else coords if geom.get("type") == "MultiPolygon" else []
        for polygon in polygons:
            if polygon and polygon[0]:
                all_points.extend(polygon[0])
    if not all_points:
        drawing.add(_string(5, height / 2, "GeoJSON-ul nu conține poligoane desenabile.", fontSize=8, fillColor=RED))
        return drawing
    xs, ys = [p[0] for p in all_points], [p[1] for p in all_points]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    pad = 12
    scale = min((width - 2 * pad) / max(max_x - min_x, 1e-8),
                (height - 2 * pad) / max(max_y - min_y, 1e-8))
    for feature in geojson.get("features", []):
        code = str(feature.get("properties", {}).get("code", "")).upper()
        rate = rates.get(code)
        if rate is None:
            fill = colors.HexColor("#E2E6EA")
        else:
            ratio = min(1, rate / max(max_rate, 1e-8))
            if ratio < 0.5:
                t = ratio * 2
                fill = colors.Color(
                    GREEN.red + (YELLOW.red - GREEN.red) * t,
                    GREEN.green + (YELLOW.green - GREEN.green) * t,
                    GREEN.blue + (YELLOW.blue - GREEN.blue) * t)
            else:
                t = (ratio - 0.5) * 2
                fill = colors.Color(
                    YELLOW.red + (RED.red - YELLOW.red) * t,
                    YELLOW.green + (RED.green - YELLOW.green) * t,
                    YELLOW.blue + (RED.blue - YELLOW.blue) * t)
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates", [])
        polygons = [coords] if geom.get("type") == "Polygon" else coords if geom.get("type") == "MultiPolygon" else []
        for polygon in polygons:
            if not polygon:
                continue
            points = []
            for lon, lat in polygon[0]:
                points.extend([pad + (lon - min_x) * scale, pad + (lat - min_y) * scale])
            if len(points) >= 6:
                drawing.add(Polygon(points, fillColor=fill, strokeColor=colors.white, strokeWidth=0.35))
    # Legendă: interpretarea culorilor este relativă la intervalul observat în setul de județe.
    legend_y = height - 12
    legend_items = [
        (GREEN, "Rată mai redusă"),
        (YELLOW, "Rată intermediară"),
        (RED, "Rată mai ridicată"),
    ]
    legend_x = 8
    for color, label in legend_items:
        drawing.add(Polygon(
            [legend_x, legend_y - 2, legend_x + 9, legend_y - 2,
             legend_x + 9, legend_y + 7, legend_x, legend_y + 7],
            fillColor=color, strokeColor=color
        ))
        drawing.add(_string(legend_x + 13, legend_y, label, fontSize=6.2, fillColor=GREY))
        legend_x += 142
    drawing.add(_string(5, 4, "Culoare = rău-platnici / total credite în județ; clasele sunt relative la valorile din set.",
                       fontSize=6.5, fillColor=GREY))
    return drawing


def _header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(BORDER)
    canvas.line(18 * mm, height - 15 * mm, width - 18 * mm, height - 15 * mm)
    canvas.setFont(FONT_BOLD, 7)
    canvas.setFillColor(NAVY)
    canvas.drawString(18 * mm, height - 11 * mm, "SAD | RAPORT COMPLET – ANALIZA RISCULUI DE CREDIT")
    canvas.setFont(FONT_REGULAR, 7)
    canvas.setFillColor(GREY)
    canvas.drawString(18 * mm, 10 * mm, "Raport generat automat din prototipul SAD")
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"Pagina {doc.page}")
    canvas.restoreState()


def generate_pdf(report: dict) -> bytes:
    """Generează raportul PDF complet și întoarce conținutul binar."""
    if not isinstance(report, dict):
        raise TypeError("report trebuie să fie un dicționar build_report_data().")
    styles, buffer = _styles(), BytesIO()
    doc = BaseDocTemplate(
        buffer, pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm,
        topMargin=22 * mm, bottomMargin=18 * mm,
        title="Raport complet – Analiza riscului de credit",
        author="Sistem SAD – Asistarea deciziilor de creditare")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame], onPage=_header_footer)])
    story = []
    summary = report.get("summary") or {}
    filters, parameters = report.get("filters") or {}, report.get("parameters") or {}
    story.extend([Spacer(1, 12 * mm), Paragraph("Raport complet", styles["SADTitle"]),
        Paragraph("Sistem de asistare a deciziilor privind acordarea creditelor persoanelor fizice",
                  styles["SADSubtitle"])])
    generated = report.get("generated_at")
    generated_text = generated.strftime("%d.%m.%Y %H:%M") if generated else "—"
    story.append(Paragraph(f"<b>Generat la:</b> {generated_text}", styles["SADBody"]))
    story.append(Paragraph("Documentul reunește cele patru analize ale prototipului și secțiunea geografică, "
                           "în măsura în care există date geografice validate.", styles["SADBody"]))
    story.append(Paragraph("Rezumat executiv", styles["SADH1"]))
    rate = summary.get("rata_neplata")
    kpis = [
        ["Indicator", "Valoare"],
        ["Credite analizate", _fmt(summary.get("total_credite"))],
        ["Rău-platnici", _fmt(summary.get("rau_platnici"))],
        ["Rata de neplată", f"{rate:.1%}" if rate is not None else "—"],
        ["Volum total creditat", f"{_fmt(summary.get('volum_total'))} $"],
        ["Credit mediu", f"{_fmt(summary.get('credit_mediu'), 2)} $"],
        ["Dobândă medie", f"{_fmt(summary.get('dobanda_medie'), 2)}%" if summary.get("dobanda_medie") is not None else "—"],
    ]
    story.append(_table(kpis, styles, [75 * mm, 80 * mm]))
    if filters:
        story.append(Paragraph("Filtre aplicate", styles["SADH2"]))
        story.append(_table([["Filtru", "Selecție"]] + [[k, v] for k, v in filters.items()],
                            styles, [70 * mm, 85 * mm]))
    if parameters:
        story.append(Paragraph("Parametrii analizelor", styles["SADH2"]))
        story.append(_table([["Parametru", "Valoare"]] + [[k, v] for k, v in parameters.items()],
                            styles, [85 * mm, 70 * mm]))
    if summary.get("concluzii"):
        story.append(Paragraph("Concluzii descriptive", styles["SADH2"]))
        for conclusion in summary["concluzii"]:
            story.append(Paragraph("• " + str(conclusion), styles["SADBody"]))

    story.extend([PageBreak(), Paragraph("1. Ponderea tipurilor de credit", styles["SADH1"])])
    pondere = report.get("credit_share")
    if isinstance(pondere, pd.DataFrame) and not pondere.empty:
        rows = [["Tip credit", "Număr credite", "Pondere (%)"]]
        for row in pondere.itertuples(index=False, name=None):
            rows.append([row[0], _fmt(row[2]), f"{float(row[3]):.2f}%"])
        story.append(_table(rows, styles, [65 * mm, 42 * mm, 42 * mm]))
        story.append(Spacer(1, 5 * mm))
        story.append(_pie_chart(pondere.iloc[:, 0].astype(str).tolist(),
                                pondere.iloc[:, 2].astype(float).tolist(),
                                "Structura portofoliului după tipul creditului"))
        story.append(_bar_chart(pondere.iloc[:, 0].astype(str).tolist(),
                                pondere.iloc[:, 2].astype(float).tolist(),
                                "Număr de credite pe tip"))
    else:
        story.append(Paragraph(report.get("mesaje", {}).get("credit_share", "Nu există date pentru această analiză."), styles["SADBody"]))

    story.extend([PageBreak(), Paragraph("2. Analiza clienților rău-platnici", styles["SADH1"])])
    delinquency = report.get("delinquency")
    if delinquency:
        indicators = delinquency.get("indicatori", {})
        rows = [
            ["Indicator", "Valoare"],
            ["Clienți", _fmt(indicators.get("clienti"))],
            ["Rău-platnici", _fmt(indicators.get("rau_platnici"))],
            ["Rata de neplată", f"{indicators.get('rata_neplata', 0):.1f}%"],
            ["Media generală", f"{indicators.get('rata_generala', 0):.1f}%"],
            ["Diferență față de medie", f"{indicators.get('diferenta_pp', 0):+.1f} pp"],
        ]
        thresholds = report.get("thresholds") or {"bun": 0.15, "rau": 0.30}
        segment = _table(rows, styles, [75 * mm, 80 * mm])
        segment.setStyle(TableStyle(_stil_evaluare(3, 1, indicators.get("rata_neplata", 0), thresholds)))
        story.append(segment)
        story.append(Paragraph(_legenda_evaluare(thresholds), styles["SADSmall"]))
        for criterion, frame_data in delinquency.get("pe_criterii", {}).items():
            if isinstance(frame_data, pd.DataFrame) and not frame_data.empty:
                columns = list(frame_data.columns) + ["Evaluare"]
                table_rows = [columns]
                stil = []
                for i, row in enumerate(frame_data.head(15).itertuples(index=False, name=None), start=1):
                    categorie, clienti, rau, rata = row[0], row[1], row[2], float(row[3])
                    if criterion == "Tipul creditului":
                        categorie = TIPURI_CREDIT.get(categorie, categorie)
                    table_rows.append([categorie, _fmt(clienti), _fmt(rau), f"{rata:.1f}",
                                       _eticheta_evaluare(rata, thresholds, styles)])
                    stil += _stil_evaluare(i, 3, rata, thresholds)
                tabel = _table(table_rows, styles)
                tabel.setStyle(TableStyle(stil))
                story.append(KeepTogether([
                    Paragraph(f"Rata de neplată după {criterion.lower()}", styles["SADH2"]),
                    tabel,
                ]))
                if criterion == "Grad de risc":
                    story.append(_bar_chart(frame_data.iloc[:, 0].astype(str).tolist(),
                        frame_data.iloc[:, -1].astype(float).tolist(), "Rata de neplată pe grad de risc (%)"))
    else:
        story.append(Paragraph(report.get("mesaje", {}).get("delinquency", "Nu există date pentru această analiză."), styles["SADBody"]))

    story.extend([PageBreak(), Paragraph("3. Evoluția volumului și prognoza", styles["SADH1"])])
    volume = report.get("volume_forecast")
    if volume:
        story.append(Paragraph(
            f"Indicator: {volume.get('indicator', '—')}. Granularitate: {volume.get('granularitate', '—')}. "
            f"Direcție trend: {volume.get('directie', '—')}. R²: {float(volume.get('r_patrat', 0)):.3f}.",
            styles["SADBody"]))
        hist, forecast = volume.get("istoric"), volume.get("prognoza")
        value_column = volume.get("coloana", "numar")
        if isinstance(hist, pd.DataFrame) and not hist.empty:
            rows = [["Perioadă", "Valoare reală", "Trend"]]
            rows.extend([[r.Eticheta, _fmt(getattr(r, value_column)), _fmt(r.Trend)]
                         for r in hist.itertuples()])
            story.append(_table(rows, styles, [42 * mm, 50 * mm, 50 * mm]))
            story.append(_line_chart(hist["Eticheta"].astype(str).tolist(),
                                     hist[value_column].astype(float).tolist(), "Evoluția istorică"))
        if isinstance(forecast, pd.DataFrame) and not forecast.empty:
            rows = [["Perioadă", "Estimare", "Minim orientativ", "Maxim orientativ"]]
            rows.extend([[r.Eticheta, _fmt(r.Estimare), _fmt(r.Minim), _fmt(r.Maxim)]
                         for r in forecast.itertuples()])
            story.append(Paragraph("Prognoza", styles["SADH2"]))
            story.append(_table(rows, styles, [35 * mm, 40 * mm, 40 * mm, 40 * mm]))
            story.append(_line_chart(forecast["Eticheta"].astype(str).tolist(),
                                     forecast["Estimare"].astype(float).tolist(), "Estimarea perioadelor viitoare"))
    else:
        story.append(Paragraph(report.get("mesaje", {}).get("volume_forecast", "Nu există suficiente date pentru prognoză."), styles["SADBody"]))

    story.extend([PageBreak(), Paragraph("4. Impactul modificării dobânzilor", styles["SADH1"])])
    impact = report.get("interest_impact")
    if impact:
        rows = [
            ["Indicator", "Scenariul"],
            ["Rata medie actuală", f"{float(impact.get('rata_medie', 0)):.2f}%"],
            ["Modificare dobândă", f"{float(impact.get('delta', 0)):+.1f} pp"],
            ["Rata medie nouă", f"{float(impact.get('rata_noua', 0)):.2f}%"],
            ["Elasticitate", _fmt(impact.get("elasticitate"), 1)],
            ["Credite în baza de calcul", _fmt(impact.get("nr_baza"))],
            ["Volum actual", f"{_fmt(impact.get('volum_baza'))} $"],
            ["Volum estimat", f"{_fmt(impact.get('volum_nou'))} $"],
            ["Variația cererii", f"{float(impact.get('variatie', 0)):+.1%}"],
        ]
        story.append(_table(rows, styles, [75 * mm, 80 * mm]))
        groups = impact.get("pe_grup")
        if isinstance(groups, pd.DataFrame) and not groups.empty:
            story.append(Paragraph(f"Comparație pe grupuri – {impact.get('criteriu', '')}", styles["SADH2"]))
            rows = [["Grup", "Volum actual", "Volum estimat", "Variație"]]
            rows.extend([[r.grup, _fmt(r.volum), _fmt(r.volum_estimat), f"{float(r.variatie):+.1%}"]
                         for r in groups.itertuples()])
            story.append(_table(rows, styles, [45 * mm, 40 * mm, 40 * mm, 30 * mm]))
            story.append(_bar_chart(groups["grup"].astype(str).tolist(),
                                    groups["volum_estimat"].astype(float).tolist(),
                                    "Volum estimat pe grupuri ($)"))
        hist = impact.get("istoric")
        if isinstance(hist, pd.DataFrame) and not hist.empty:
            story.append(Paragraph("Cererea observată în funcție de nivelul dobânzii", styles["SADH2"]))
            story.append(_line_chart([f"{float(v):.0f}%" for v in hist["Rata dobânzii (%)"]],
                                     hist["Cerere (volum $)"].astype(float).tolist(),
                                     "Cerere observată pe rata dobânzii"))
    else:
        story.append(Paragraph(report.get("mesaje", {}).get("interest_impact", "Nu există date pentru simulare."), styles["SADBody"]))

    story.extend([PageBreak(), Paragraph("5. Distribuția geografică și cartodiagrame", styles["SADH1"])])
    geography = report.get("geography") or {}
    if geography.get("disponibil"):
        story.append(Paragraph(str(geography.get("nota", "")), styles["SADSmall"]))
        story.append(_geo_map_drawing(geography))
        geo_table = geography.get("tabel")
        if isinstance(geo_table, pd.DataFrame) and not geo_table.empty:
            rows = [["Județ", "Credite", "Rău-platnici", "Rata neplată", "Volum ($)"]]
            rows.extend([[r.county_name, _fmt(r.loan_count), _fmt(r.bad_payers),
                          f"{float(r.default_rate):.1%}" if not pd.isna(r.default_rate) else "—", _fmt(r.total_volume)]
                         for r in geo_table.itertuples()])
            story.append(_table(rows, styles, [35 * mm, 27 * mm, 30 * mm, 28 * mm, 35 * mm]))
    else:
        story.append(Paragraph(str(geography.get("nota") or
            "Nu există o sursă geografică validată. Harta nu a fost generată."), styles["SADBody"]))

    story.extend([Spacer(1, 5 * mm), Paragraph("Note metodologice și limitări", styles["SADH2"]),
        Paragraph(
            "Prognoza volumului este o extrapolare liniară a istoricului, nu o garanție a volumului viitor. "
            "Simularea dobânzii utilizează un model cu elasticitate constantă și reprezintă un scenariu ipotetic. "
            "Rezultatele descriu setul de date și nu demonstrează relații cauzale. "
            "Județele clienților sunt atribuite sintetic (ponderat după populație), doar pentru demonstrarea "
            "cartodiagramelor; formele județelor provin din limite administrative reale.", styles["SADSmall"])])
    doc.build(story)
    return buffer.getvalue()

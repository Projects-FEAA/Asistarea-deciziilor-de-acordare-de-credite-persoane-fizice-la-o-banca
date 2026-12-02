"""Stiluri și reguli de formatare comune pentru exportul Excel (culori, antete, pictograme)."""
from openpyxl.formatting.rule import ColorScale, FormatObject, IconSet, Rule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.styles.colors import Color
from openpyxl.utils import get_column_letter

# --- Paleta (aceeași cu tema aplicației) ---
ALBASTRU = "1F4E79"
ALBASTRU_DESCHIS = "EEF2F7"
GRI_TEXT = "5A6B7B"
GRI_BORDURA = "D9E1EA"
GALBEN_INPUT = "FFF4CC"

# Culorile pentru nuanțe (scale de culori)
VERDE = "63BE7B"
GALBEN = "FFEB84"
ROSU = "F8696B"
ALB = "FFFFFF"
ALBASTRU_SCALA = "5B9BD5"

# --- Formate numerice ---
FMT_INT = '#,##0'
FMT_USD = '#,##0" $"'
FMT_PCT = '0.0%'
FMT_PCT2 = '0.00%'
FMT_DEC = '#,##0.00'
FMT_PCT_SEMN = '+0.0%;-0.0%;0.0%'

_linie = Side(style="thin", color=GRI_BORDURA)
BORDURA = Border(left=_linie, right=_linie, top=_linie, bottom=_linie)


def titlu(ws, text, subtitlu=None):
    """Titlul foii (A1) și, opțional, un subtitlu (A2)."""
    ws["A1"] = text
    ws["A1"].font = Font(size=16, bold=True, color=ALBASTRU)
    if subtitlu:
        ws["A2"] = subtitlu
        ws["A2"].font = Font(italic=True, color=GRI_TEXT)


def sectiune(ws, celula, text):
    """Titlu de secțiune în interiorul foii."""
    ws[celula] = text
    ws[celula].font = Font(size=12, bold=True, color=ALBASTRU)


def antet(ws, rand, col_start, coloane):
    """Rândul de antet al unui tabel: fundal albastru, text alb, îngroșat."""
    for i, text in enumerate(coloane):
        c = ws.cell(row=rand, column=col_start + i, value=text)
        c.font = Font(bold=True, color=ALB)
        c.fill = PatternFill("solid", fgColor=ALBASTRU)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDURA


def borduri(ws, r1, r2, c1, c2):
    """Borduri subțiri pe un interval de celule."""
    for rand in ws.iter_rows(min_row=r1, max_row=r2, min_col=c1, max_col=c2):
        for c in rand:
            c.border = BORDURA


def rand_total(ws, rand, c1, c2):
    """Evidențiază rândul de total al unui tabel."""
    for col in range(c1, c2 + 1):
        c = ws.cell(row=rand, column=col)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor=ALBASTRU_DESCHIS)
        c.border = BORDURA


def eticheta_valoare(ws, rand, col, eticheta, valoare, fmt=None, editabil=False):
    """O pereche „etichetă – valoare” (ex. parametri, indicatori)."""
    e = ws.cell(row=rand, column=col, value=eticheta)
    e.font = Font(bold=True, color=GRI_TEXT)
    e.border = BORDURA
    v = ws.cell(row=rand, column=col + 1, value=valoare)
    v.border = BORDURA
    if fmt:
        v.number_format = fmt
    if editabil:
        v.fill = PatternFill("solid", fgColor=GALBEN_INPUT)
    return v


def nota(ws, celula, text):
    """Text explicativ mic, gri, cursiv."""
    ws[celula] = text
    ws[celula].font = Font(italic=True, size=9, color=GRI_TEXT)
    ws[celula].alignment = Alignment(wrap_text=False)


def latimi(ws, latimi_coloane):
    """Lățimile coloanelor: {"A": 30, "B": 14, ...}."""
    for litera, latime in latimi_coloane.items():
        ws.column_dimensions[litera].width = latime


def interval(c1, r1, c2, r2):
    """Text de tip "B5:B12" pentru coloanele/rândurile date ca numere."""
    return f"{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2}"


# ---------------------------------------------------------------------------
# Formatare condiționată
# ---------------------------------------------------------------------------
def nuante_risc(ws, zona, prag_bun, prag_rau):
    """Nuanțe verde → galben → roșu pentru rata de neplată (mic = bine).

    prag_bun / prag_rau sunt adrese de celule (ex. "$C$4"), ca nuanțele să urmeze
    pragurile scrise în foaie.
    """
    scala = ColorScale(
        cfvo=[
            FormatObject(type="formula", val=prag_bun),
            FormatObject(type="formula", val=f"({prag_bun}+{prag_rau})/2"),
            FormatObject(type="formula", val=prag_rau),
        ],
        color=[Color(VERDE), Color(GALBEN), Color(ROSU)],
    )
    ws.conditional_formatting.add(zona, Rule(type="colorScale", colorScale=scala))


def semafor_risc(ws, zona, prag_bun, prag_rau):
    """Pictograme semafor: 🟢 sub pragul „bun”, 🟡 între praguri, 🔴 de la pragul „rău”.

    Setul „3TrafficLights1” pune verde la valorile mari; `reverse=True` îl inversează,
    pentru că la rata de neplată o valoare mică este favorabilă.
    """
    pictograme = IconSet(
        iconSet="3TrafficLights1",
        cfvo=[
            FormatObject(type="num", val=0),
            FormatObject(type="formula", val=prag_bun),
            FormatObject(type="formula", val=prag_rau),
        ],
        reverse=True,
        showValue=True,
    )
    ws.conditional_formatting.add(zona, Rule(type="iconSet", iconSet=pictograme))


def nuante_volum(ws, zona):
    """Nuanțe de albastru (alb → albastru) pentru volume: mai mult nu înseamnă „mai bine”."""
    scala = ColorScale(
        cfvo=[FormatObject(type="min"), FormatObject(type="max")],
        color=[Color(ALB), Color(ALBASTRU_SCALA)],
    )
    ws.conditional_formatting.add(zona, Rule(type="colorScale", colorScale=scala))


def nuante_variatie(ws, zona, limita=0.2):
    """Nuanțe pentru variații: roșu (scădere) → alb (0) → verde (creștere).

    Scala este fixă (−limita … 0 … +limita), ca intensitatea culorii să arate
    mărimea reală a variației: −8% apare roșu deschis, −20% sau mai mult roșu plin.
    """
    scala = ColorScale(
        cfvo=[FormatObject(type="num", val=-limita), FormatObject(type="num", val=0),
              FormatObject(type="num", val=limita)],
        color=[Color(ROSU), Color(ALB), Color(VERDE)],
    )
    ws.conditional_formatting.add(zona, Rule(type="colorScale", colorScale=scala))


def sageti(ws, zona, prag=0.005):
    """Pictograme săgeată: ↑ creștere, → aproximativ constant, ↓ scădere (față de ±prag)."""
    pictograme = IconSet(
        iconSet="3Arrows",
        cfvo=[
            FormatObject(type="num", val=-1e12),
            FormatObject(type="num", val=-prag),
            FormatObject(type="num", val=prag),
        ],
        showValue=True,
    )
    ws.conditional_formatting.add(zona, Rule(type="iconSet", iconSet=pictograme))


def formula_evaluare_risc(celula, prag_bun, prag_rau):
    """Formula Excel care scrie emoticonul bun / mediu / rău pentru o rată de neplată."""
    return (
        f'=IF({celula}="","",IF({celula}>={prag_rau},"🔴 Rău",'
        f'IF({celula}>={prag_bun},"🟡 Mediu","🟢 Bun")))'
    )


def formula_directie(celula, prag=0.005):
    """Formula Excel care descrie direcția unei variații: creștere / constant / scădere."""
    return (
        f'=IF({celula}="","",IF({celula}>{prag},"↗ Creștere",'
        f'IF({celula}<-{prag},"↘ Scădere","→ Constant")))'
    )

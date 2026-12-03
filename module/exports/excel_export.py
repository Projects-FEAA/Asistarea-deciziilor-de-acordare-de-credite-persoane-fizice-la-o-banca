"""Generatorul Excel: un singur fișier .xlsx cu rezumat și câte o foaie pentru fiecare analiză.

Pornește exclusiv din structura comună `report_data` (module/reporting/report_builder.py),
deci cifrele sunt aceleași ca în aplicație. În fișier:
  - procentele, totalurile, diferențele, trendul și prognozele sunt FORMULE Excel reale,
    calculate de Excel din datele scrise în foi;
  - graficele sunt grafice Excel native, construite din tabelele foilor;
  - rata de neplată are nuanțe verde → galben → roșu, pictograme semafor și o coloană
    „Evaluare” cu 🟢 Bun / 🟡 Mediu / 🔴 Rău, după pragurile alese în aplicație.
"""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from module.data_loader import TIPURI_CREDIT
from module.exports import formatting as f

FOI = {
    "rezumat": "00 Rezumat",
    "pondere": "01 Pondere credite",
    "risc": "02 Risc de neplată",
    "volum": "03 Evoluție volum",
    "dobanda": "04 Impact dobânzi",
    "geografie": "05 Geografie",
    "date": "06 Date utilizate",
}


def ref(foaie, celula):
    """Referință către o celulă din altă foaie, ex. '02 Risc de neplată'!$C$7."""
    return f"'{FOI[foaie]}'!{celula}"


def generate_excel(report, include_date=True):
    """Construiește workbook-ul din report_data și îl întoarce ca bytes (pentru descărcare)."""
    wb = Workbook()
    wb.remove(wb.active)
    foi = {cheie: wb.create_sheet(nume) for cheie, nume in FOI.items()}
    if not include_date:
        wb.remove(foi.pop("date"))

    # Fiecare foaie întoarce adresele celulelor importante, folosite apoi în Rezumat
    adrese = {
        "pondere": _foaie_pondere(foi["pondere"], report),
        "risc": _foaie_risc(foi["risc"], report),
        "volum": _foaie_volum(foi["volum"], report),
        "dobanda": _foaie_dobanda(foi["dobanda"], report),
    }
    _foaie_geografie(foi["geografie"], report)
    if report.get("geography", {}).get("disponibil"):
        _foaie_sursa_harti(wb, report)
    if include_date:
        _foaie_date(foi["date"], report)
    _foaie_rezumat(foi["rezumat"], report, adrese, include_date)

    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False

    # Excel recalculează toate formulele la deschiderea fișierului
    wb.calculation.fullCalcOnLoad = True

    buffer = BytesIO()
    wb.save(buffer)
    xlsx_bytes = buffer.getvalue()

    if report.get("geography", {}).get("disponibil"):
        from module.exports.excel_map_chart import add_native_map_charts

        xlsx_bytes = add_native_map_charts(xlsx_bytes)

    return xlsx_bytes


def _fara_date(ws, report, cheie, rand=4):
    """Mesajul afișat într-o foaie când analiza nu are date suficiente."""
    ws.cell(row=rand, column=1, value=report["mesaje"].get(cheie, "Nu există date.")).font = Font(
        bold=True, color="C0392B"
    )


# ---------------------------------------------------------------------------
# 01 – PONDEREA TIPURILOR DE CREDIT
# ---------------------------------------------------------------------------
def _foaie_pondere(ws, report):
    f.titlu(ws, "1. Ponderea tipurilor de credit",
            "Câte credite are fiecare tip și ce procent reprezintă din totalul creditelor filtrate.")
    f.latimi(ws, {"A": 24, "B": 22, "C": 16, "D": 14})

    pondere = report["credit_share"]
    if pondere is None:
        _fara_date(ws, report, "credit_share")
        return {}

    r0 = 4
    f.antet(ws, r0, 1, ["Tip credit", "Cod în date", "Număr credite", "Pondere"])
    prim = r0 + 1
    ultim = r0 + len(pondere)
    total = ultim + 1

    for i, rand in enumerate(pondere.itertuples(index=False)):
        r = prim + i
        ws.cell(row=r, column=1, value=rand[0])
        ws.cell(row=r, column=2, value=rand[1])
        ws.cell(row=r, column=3, value=int(rand[2])).number_format = f.FMT_INT
        # Ponderea = numărul tipului / totalul (formulă Excel)
        ws.cell(row=r, column=4, value=f"=C{r}/$C${total}").number_format = f.FMT_PCT

    ws.cell(row=total, column=1, value="Total")
    ws.cell(row=total, column=3, value=f"=SUM(C{prim}:C{ultim})").number_format = f.FMT_INT
    ws.cell(row=total, column=4, value=f"=SUM(D{prim}:D{ultim})").number_format = f.FMT_PCT
    f.borduri(ws, prim, ultim, 1, 4)
    f.rand_total(ws, total, 1, 4)
    f.nuante_volum(ws, f"C{prim}:C{ultim}")
    f.nuante_volum(ws, f"D{prim}:D{ultim}")
    f.nota(ws, f"A{total + 2}", "Ponderea este calculată de Excel: =Număr credite / Total. "
                                "Nuanța de albastru crește cu numărul de credite.")

    etichete = Reference(ws, min_col=1, min_row=prim, max_row=ultim)
    valori = Reference(ws, min_col=3, min_row=r0, max_row=ultim)

    placinta = PieChart()
    placinta.title = "Ponderea tipurilor de credit"
    placinta.add_data(valori, titles_from_data=True)
    placinta.set_categories(etichete)
    placinta.dataLabels = DataLabelList()
    placinta.dataLabels.showPercent = True
    placinta.dataLabels.showVal = False
    placinta.dataLabels.showCatName = False
    placinta.dataLabels.showSerName = False
    placinta.dataLabels.showLegendKey = False
    placinta.height, placinta.width = 8, 13
    ws.add_chart(placinta, "F3")

    bare = BarChart()
    bare.type = "bar"
    bare.title = "Număr de credite pe tip"
    bare.add_data(valori, titles_from_data=True)
    bare.set_categories(etichete)
    bare.legend = None
    bare.y_axis.numFmt = f.FMT_INT
    bare.height, bare.width = 8, 13
    ws.add_chart(bare, "F20")

    return {"total": f"$C${total}"}


# ---------------------------------------------------------------------------
# 02 – CLIENȚI RĂU / BUN PLATNICI
# ---------------------------------------------------------------------------
def _foaie_risc(ws, report):
    f.titlu(ws, "2. Evidențierea clienților rău / bun platnici",
            "Rata de neplată = rău platnici / clienți. Nuanțele și pictogramele urmează pragurile de mai jos.")
    f.latimi(ws, {"A": 26, "B": 26, "C": 14, "D": 14, "E": 14, "F": 16, "G": 14})

    # Pragurile (aceleași celule sunt folosite de formule, nuanțe și pictograme)
    f.sectiune(ws, "A4", "Praguri pentru rata de neplată")
    f.eticheta_valoare(ws, 5, 2, "🟢 Bun: sub", report["thresholds"]["bun"], f.FMT_PCT, editabil=True)
    f.eticheta_valoare(ws, 6, 2, "🔴 Rău: de la", report["thresholds"]["rau"], f.FMT_PCT, editabil=True)
    f.nota(ws, "E5", "Între cele două praguri = 🟡 Mediu. Pragurile au fost alese în aplicație;")
    f.nota(ws, "E6", "dacă le modifici aici, evaluările și culorile se recalculează.")
    prag_bun, prag_rau = "$C$5", "$C$6"

    dl = report["delinquency"]
    if dl is None:
        _fara_date(ws, report, "delinquency", rand=8)
        return {}

    ind = dl["indicatori"]
    f.sectiune(ws, "A8", "Indicatori pentru segmentul filtrat")
    f.eticheta_valoare(ws, 9, 2, "Clienți", ind["clienti"], f.FMT_INT)
    f.eticheta_valoare(ws, 10, 2, "Rău platnici", ind["rau_platnici"], f.FMT_INT)
    f.eticheta_valoare(ws, 11, 2, "Bun platnici", "=C9-C10", f.FMT_INT)
    f.eticheta_valoare(ws, 12, 2, "Rata de neplată", "=IF(C9>0,C10/C9,0)", f.FMT_PCT)
    ws["D12"] = f.formula_evaluare_risc("C12", prag_bun, prag_rau)
    f.eticheta_valoare(ws, 13, 2, "Media tuturor clienților", ind["rata_generala"] / 100, f.FMT_PCT)
    f.eticheta_valoare(ws, 14, 2, "Diferență față de medie (pp)", "=(C12-C13)*100", '+0.0" pp";-0.0" pp"')
    f.nuante_risc(ws, "C12", prag_bun, prag_rau)
    f.semafor_risc(ws, "C12", prag_bun, prag_rau)

    coloane = ["Categorie", "Clienți", "Rău platnici", "Bun platnici", "Rata de neplată", "Evaluare"]
    rand = 17
    adrese = {"clienti": "$C$9", "rau_platnici": "$C$10", "rata": "$C$12"}

    for nume, tabel in dl["pe_criterii"].items():
        f.sectiune(ws, f"A{rand}", f"Rata de neplată după: {nume}")
        f.antet(ws, rand + 1, 1, coloane)
        prim = rand + 2
        ultim = prim + len(tabel) - 1
        total = ultim + 1

        for i, rd in enumerate(tabel.itertuples(index=False)):
            r = prim + i
            categorie = TIPURI_CREDIT.get(rd[0], rd[0]) if nume == "Tipul creditului" else rd[0]
            ws.cell(row=r, column=1, value=str(categorie))
            ws.cell(row=r, column=2, value=int(rd[1])).number_format = f.FMT_INT
            ws.cell(row=r, column=3, value=int(rd[2])).number_format = f.FMT_INT
            ws.cell(row=r, column=4, value=f"=B{r}-C{r}").number_format = f.FMT_INT
            ws.cell(row=r, column=5, value=f"=IF(B{r}>0,C{r}/B{r},0)").number_format = f.FMT_PCT
            ws.cell(row=r, column=6, value=f.formula_evaluare_risc(f"E{r}", prag_bun, prag_rau))

        ws.cell(row=total, column=1, value="Total")
        ws.cell(row=total, column=2, value=f"=SUM(B{prim}:B{ultim})").number_format = f.FMT_INT
        ws.cell(row=total, column=3, value=f"=SUM(C{prim}:C{ultim})").number_format = f.FMT_INT
        ws.cell(row=total, column=4, value=f"=SUM(D{prim}:D{ultim})").number_format = f.FMT_INT
        ws.cell(row=total, column=5, value=f"=IF(B{total}>0,C{total}/B{total},0)").number_format = f.FMT_PCT
        ws.cell(row=total, column=6, value=f.formula_evaluare_risc(f"E{total}", prag_bun, prag_rau))
        f.borduri(ws, prim, ultim, 1, 6)
        f.rand_total(ws, total, 1, 6)

        zona = f"E{prim}:E{total}"
        f.nuante_risc(ws, zona, prag_bun, prag_rau)
        f.semafor_risc(ws, zona, prag_bun, prag_rau)

        grafic = BarChart()
        grafic.type = "bar"
        grafic.title = f"Rata de neplată după {nume.lower()}"
        grafic.add_data(Reference(ws, min_col=5, min_row=rand + 1, max_row=ultim), titles_from_data=True)
        grafic.set_categories(Reference(ws, min_col=1, min_row=prim, max_row=ultim))
        grafic.legend = None
        grafic.x_axis.scaling.orientation = "maxMin"   # cea mai riscantă categorie sus
        grafic.y_axis.numFmt = "0%"
        grafic.y_axis.majorGridlines = None
        grafic.height, grafic.width = 7, 12
        ws.add_chart(grafic, f"H{rand}")

        # Fiecare bloc ocupă cel puțin cât graficul, ca graficele să nu se suprapună
        rand = max(total + 3, rand + 16)

    f.nota(ws, f"A{rand}", "Formulele: Bun platnici = Clienți − Rău platnici; Rata = Rău platnici / Clienți; "
                           "Evaluare = IF(rata ≥ prag rău → 🔴; rata ≥ prag bun → 🟡; altfel 🟢).")
    return adrese


# ---------------------------------------------------------------------------
# 03 – EVOLUȚIA ȘI PROGNOZA VOLUMULUI
# ---------------------------------------------------------------------------
def _foaie_volum(ws, report):
    vf = report["volume_forecast"]
    f.latimi(ws, {"A": 16, "B": 32, "C": 18, "D": 18, "E": 18, "F": 18, "G": 18})
    if vf is None:
        f.titlu(ws, "3. Estimarea volumului de credite pentru perioada următoare")
        _fara_date(ws, report, "volume_forecast")
        return {}

    fmt = f.FMT_USD if vf["coloana"] == "suma" else f.FMT_INT
    f.titlu(ws, "3. Estimarea volumului de credite pentru perioada următoare",
            f"Indicator: {vf['indicator']} · grupare pe {vf['granularitate'].lower()} · trend liniar (regresie).")

    istoric, prognoza = vf["istoric"], vf["prognoza"]
    n = len(istoric)

    # Tabelul cu istoricul începe la rândul 14
    h0 = 14
    prim = h0 + 1
    ultim = h0 + n
    x_ist = f"$A${prim}:$A${ultim}"
    y_ist = f"$C${prim}:$C${ultim}"

    # Parametrii trendului – toți calculați de Excel din istoric
    f.sectiune(ws, "A4", "Parametrii trendului (calculați de Excel)")
    f.eticheta_valoare(ws, 5, 2, "Pantă (pe perioadă)", f"=SLOPE({y_ist},{x_ist})", '+#,##0.00;-#,##0.00')
    f.eticheta_valoare(ws, 6, 2, "Valoare de pornire", f"=INTERCEPT({y_ist},{x_ist})", fmt)
    f.eticheta_valoare(ws, 7, 2, "R² (cât explică trendul)", f"=RSQ({y_ist},{x_ist})", "0.000")
    f.eticheta_valoare(ws, 8, 2, "Abatere standard față de trend", f"=STDEV($E${prim}:$E${ultim})", fmt)
    f.eticheta_valoare(ws, 9, 2, "Media istorică", f"=AVERAGE({y_ist})", fmt)
    f.eticheta_valoare(ws, 10, 2, "Direcția trendului",
                       '=IF(ABS(C5)<0.005*C9,"→ Constant",IF(C5>0,"↗ Creștere","↘ Scădere"))')
    f.nota(ws, "B11", "Trend = Valoare de pornire + Pantă × Nr. perioadă. Interval probabil = Estimare ± 2 × abaterea standard.")
    panta, start, abatere, media = "$C$5", "$C$6", "$C$8", "$C$9"

    f.sectiune(ws, f"A{h0 - 1}", "Istoric (valori reale)")
    f.antet(ws, h0, 1, ["Nr. perioadă", "Perioada", "Valoare reală", "Trend", "Abatere de la trend"])
    for i, rd in enumerate(istoric.itertuples(index=False)):
        r = prim + i
        ws.cell(row=r, column=1, value=i)
        ws.cell(row=r, column=2, value=istoric["Eticheta"].iloc[i])
        ws.cell(row=r, column=3, value=float(istoric[vf["coloana"]].iloc[i])).number_format = fmt
        ws.cell(row=r, column=4, value=f"={start}+{panta}*A{r}").number_format = fmt
        ws.cell(row=r, column=5, value=f"=C{r}-D{r}").number_format = fmt
    f.borduri(ws, prim, ultim, 1, 5)
    f.nuante_volum(ws, f"C{prim}:C{ultim}")

    # Prognoza
    p0 = ultim + 3
    f.sectiune(ws, f"A{p0 - 1}", "Prognoză (perioadele următoare)")
    f.antet(ws, p0, 1, ["Nr. perioadă", "Perioada", "Estimare", "Minim probabil",
                        "Maxim probabil", "Față de media istorică", "Direcție"])
    pprim = p0 + 1
    pultim = p0 + len(prognoza)
    for i in range(len(prognoza)):
        r = pprim + i
        ws.cell(row=r, column=1, value=n + i)
        ws.cell(row=r, column=2, value=prognoza["Eticheta"].iloc[i])
        ws.cell(row=r, column=3, value=f"=MAX(0,{start}+{panta}*A{r})").number_format = fmt
        ws.cell(row=r, column=4, value=f"=MAX(0,C{r}-2*{abatere})").number_format = fmt
        ws.cell(row=r, column=5, value=f"=C{r}+2*{abatere}").number_format = fmt
        ws.cell(row=r, column=6, value=f"=IF({media}>0,C{r}/{media}-1,0)").number_format = f.FMT_PCT_SEMN
        ws.cell(row=r, column=7, value=f.formula_directie(f"F{r}", 0.01))
    total = pultim + 1
    ws.cell(row=total, column=2, value="Total estimat")
    ws.cell(row=total, column=3, value=f"=SUM(C{pprim}:C{pultim})").number_format = fmt
    f.borduri(ws, pprim, pultim, 1, 7)
    f.rand_total(ws, total, 1, 7)
    f.nuante_variatie(ws, f"F{pprim}:F{pultim}")
    f.sageti(ws, f"F{pprim}:F{pultim}", 0.01)
    f.nota(ws, f"A{total + 2}", "Direcția compară estimarea cu media istorică (±1%). La volum, „mai mare” nu înseamnă "
                                "automat „mai bine”, de aceea folosim săgeți, nu semafor.")

    # Datele pentru grafic (coloanele J–N): istoric + prognoză pe aceeași axă
    g0 = 4
    f.antet(ws, g0, 10, ["Perioada", "Real", "Trend", "Estimare", "Maxim probabil"])
    for i in range(n):
        r = g0 + 1 + i
        ws.cell(row=r, column=10, value=f"=B{prim + i}")
        ws.cell(row=r, column=11, value=f"=C{prim + i}").number_format = fmt
        ws.cell(row=r, column=12, value=f"=D{prim + i}").number_format = fmt
    # Ultimul punct real se repetă în seria „Estimare”, ca linia să continue fără gol
    ws.cell(row=g0 + n, column=13, value=f"=C{ultim}").number_format = fmt
    for i in range(len(prognoza)):
        r = g0 + 1 + n + i
        ws.cell(row=r, column=10, value=f"=B{pprim + i}")
        ws.cell(row=r, column=13, value=f"=C{pprim + i}").number_format = fmt
        ws.cell(row=r, column=14, value=f"=E{pprim + i}").number_format = fmt
    gultim = g0 + n + len(prognoza)
    f.latimi(ws, {"J": 11, "K": 11, "L": 11, "M": 11, "N": 13})
    f.nota(ws, "J3", "Date pentru grafic (formule către tabelele din stânga)")

    grafic = LineChart()
    grafic.title = f"{vf['indicator']}: istoric, trend și estimare"
    grafic.add_data(Reference(ws, min_col=11, max_col=14, min_row=g0, max_row=gultim), titles_from_data=True)
    grafic.set_categories(Reference(ws, min_col=10, min_row=g0 + 1, max_row=gultim))
    culori = ["1F4E79", "7F8C8D", "E67E22", "F5CBA7"]
    for serie, culoare in zip(grafic.series, culori):
        serie.graphicalProperties.line.solidFill = culoare
        serie.smooth = False
    grafic.series[1].graphicalProperties.line.dashStyle = "dash"
    grafic.series[2].graphicalProperties.line.dashStyle = "sysDash"
    grafic.series[3].graphicalProperties.line.dashStyle = "sysDot"
    grafic.y_axis.numFmt = '#,##0'
    grafic.y_axis.scaling.min = 0
    grafic.height, grafic.width = 9, 22
    ws.add_chart(grafic, "P3")

    return {"estimare": f"$C${pprim}", "perioada": f"$B${pprim}", "total": f"$C${total}", "directie": "$C$10"}


# ---------------------------------------------------------------------------
# 04 – IMPACTUL DOBÂNZII ASUPRA CERERII
# ---------------------------------------------------------------------------
def _foaie_dobanda(ws, report):
    im = report["interest_impact"]
    f.titlu(ws, "4. Estimarea cererii de credite la modificarea dobânzii",
            "Model cu elasticitate constantă: Volum nou = Volum actual × (Rata nouă / Rata actuală) ^ ε")
    f.latimi(ws, {"A": 22, "B": 30, "C": 18, "D": 14, "E": 18, "F": 16, "G": 14})
    if im is None:
        _fara_date(ws, report, "interest_impact")
        return {}

    f.sectiune(ws, "A4", "Scenariul total (celulele galbene pot fi modificate)")
    f.eticheta_valoare(ws, 5, 2, "Rata medie actuală", im["rata_medie"] / 100, f.FMT_PCT2)
    f.eticheta_valoare(ws, 6, 2, "Modificarea dobânzii (pp)", im["delta"], '+0.0;-0.0;0.0', editabil=True)
    f.eticheta_valoare(ws, 7, 2, "Rata medie nouă", "=C5+C6/100", f.FMT_PCT2)
    f.eticheta_valoare(ws, 8, 2, "Elasticitatea cererii (ε)", im["elasticitate"], "0.0", editabil=True)
    f.eticheta_valoare(ws, 9, 2, "Număr credite (bază)", im["nr_baza"], f.FMT_INT)
    f.eticheta_valoare(ws, 10, 2, "Volum actual", float(im["volum_baza"]), f.FMT_USD)
    f.eticheta_valoare(ws, 11, 2, "Volum estimat", "=C10*(C7/C5)^C8", f.FMT_USD)
    f.eticheta_valoare(ws, 12, 2, "Variația cererii", "=C11/C10-1", f.FMT_PCT_SEMN)
    ws["D12"] = f.formula_directie("C12")
    f.nuante_variatie(ws, "C12")
    f.sageti(ws, "C12")

    # Pe grupuri
    pe_grup = im["pe_grup"]
    r0 = 15
    f.sectiune(ws, f"A{r0 - 1}", f"Simularea pe grupuri: {im['criteriu']}")
    f.antet(ws, r0, 1, ["Grup", "Volum actual", "Rata medie", "Rata nouă", "Volum estimat", "Variație", "Direcție"])
    prim = r0 + 1
    ultim = r0 + len(pe_grup)
    for i, rd in enumerate(pe_grup.itertuples(index=False)):
        r = prim + i
        ws.cell(row=r, column=1, value=rd.grup)
        ws.cell(row=r, column=2, value=float(rd.volum)).number_format = f.FMT_USD
        ws.cell(row=r, column=3, value=float(rd.rata) / 100).number_format = f.FMT_PCT2
        ws.cell(row=r, column=4, value=f"=C{r}+$C$6/100").number_format = f.FMT_PCT2
        ws.cell(row=r, column=5, value=f"=B{r}*(D{r}/C{r})^$C$8").number_format = f.FMT_USD
        ws.cell(row=r, column=6, value=f"=E{r}/B{r}-1").number_format = f.FMT_PCT_SEMN
        ws.cell(row=r, column=7, value=f.formula_directie(f"F{r}"))
    total = ultim + 1
    # Totalul general folosește aceeași agregare ca suma scenariilor pe grupuri.
    ws["C11"] = f"=E{total}"
    ws["C11"].number_format = f.FMT_USD
    ws.cell(row=total, column=1, value="Total grupuri")
    ws.cell(row=total, column=2, value=f"=SUM(B{prim}:B{ultim})").number_format = f.FMT_USD
    ws.cell(row=total, column=5, value=f"=SUM(E{prim}:E{ultim})").number_format = f.FMT_USD
    ws.cell(row=total, column=6, value=f"=E{total}/B{total}-1").number_format = f.FMT_PCT_SEMN
    ws.cell(row=total, column=7, value=f.formula_directie(f"F{total}"))
    f.borduri(ws, prim, ultim, 1, 7)
    f.rand_total(ws, total, 1, 7)
    f.nuante_volum(ws, f"B{prim}:B{ultim}")
    f.nuante_variatie(ws, f"F{prim}:F{total}")
    f.sageti(ws, f"F{prim}:F{total}")

    bare = BarChart()
    bare.title = "Volum actual vs. volum estimat"
    bare.add_data(Reference(ws, min_col=2, min_row=r0, max_row=ultim), titles_from_data=True)
    bare.add_data(Reference(ws, min_col=5, min_row=r0, max_row=ultim), titles_from_data=True)
    bare.set_categories(Reference(ws, min_col=1, min_row=prim, max_row=ultim))
    bare.series[0].graphicalProperties.solidFill = "1F4E79"
    bare.series[1].graphicalProperties.solidFill = "E67E22"
    bare.y_axis.numFmt = '#,##0'
    bare.height, bare.width = 8, 16
    ws.add_chart(bare, "I3")

    # Cererea pe niveluri de dobândă
    istoric = im["istoric"]
    c0 = total + 4
    f.sectiune(ws, f"A{c0 - 1}", "Cererea pe niveluri de dobândă (rotunjite la 1 pp)")
    f.antet(ws, c0, 1, ["Rata dobânzii", "Cerere observată", "Rata nouă", "Cerere estimată"])
    cprim = c0 + 1
    for i, rd in enumerate(istoric.itertuples(index=False)):
        r = cprim + i
        ws.cell(row=r, column=1, value=float(rd[0]) / 100).number_format = "0%"
        ws.cell(row=r, column=2, value=float(rd[1])).number_format = f.FMT_USD
        ws.cell(row=r, column=3, value=f"=A{r}+$C$6/100").number_format = "0.0%"
        ws.cell(row=r, column=4, value=f'=IF(C{r}>0,B{r}*(C{r}/A{r})^$C$8,"")').number_format = f.FMT_USD
    cultim = cprim + len(istoric) - 1
    f.borduri(ws, cprim, cultim, 1, 4)

    linie = LineChart()
    linie.title = "Cererea observată și cererea estimată"
    linie.add_data(Reference(ws, min_col=2, min_row=c0, max_row=cultim), titles_from_data=True)
    linie.add_data(Reference(ws, min_col=4, min_row=c0, max_row=cultim), titles_from_data=True)
    linie.set_categories(Reference(ws, min_col=1, min_row=cprim, max_row=cultim))
    linie.series[0].graphicalProperties.line.solidFill = "1F4E79"
    linie.series[1].graphicalProperties.line.solidFill = "C0392B"
    linie.series[1].graphicalProperties.line.dashStyle = "sysDot"
    for serie in linie.series:
        serie.smooth = False
    linie.y_axis.numFmt = '#,##0'
    linie.x_axis.title = "Rata dobânzii actuale"
    linie.height, linie.width = 8, 16
    ws.add_chart(linie, "I21")

    return {"variatie": "$C$12", "volum_estimat": "$C$11"}


# ---------------------------------------------------------------------------
# 05 – GEOGRAFIE (completată de Studentul 2)
# ---------------------------------------------------------------------------
def _foaie_geografie(ws, report):
    f.titlu(
        ws,
        "5. Distribuția geografică",
        "Ratele și ponderile sunt calculate din datele filtrate; hărțile Excel sunt conectate la tabelul de mai jos.",
    )
    f.latimi(ws, {"A": 24, "B": 14, "C": 16, "D": 16, "E": 16, "F": 20, "G": 16})
    ws.sheet_view.showGridLines = False
    geo = report.get("geography") or {}

    if not geo.get("disponibil"):
        ws["A3"] = geo.get("nota", "Secțiunea geografică nu este disponibilă.")
        ws["A3"].font = Font(bold=True, color="C0392B")
        f.nota(ws, "A4", "Hărțile și tabelul se completează când există date geografice valide.")
        return

    f.antet(
        ws,
        6,
        1,
        ["Județ", "Țară", "Număr credite", "Rău platnici", "Rata de neplată", "Volum creditat", "Pondere credite"],
    )
    tabel = geo.get("tabel")
    if tabel is not None:
        for i, rd in enumerate(tabel.itertuples(index=False)):
            r = 7 + i
            ws.cell(row=r, column=1, value=rd.county_name)
            ws.cell(row=r, column=2, value="Romania")
            ws.cell(row=r, column=3, value=int(rd.loan_count)).number_format = f.FMT_INT
            ws.cell(row=r, column=4, value=int(rd.bad_payers)).number_format = f.FMT_INT
            ws.cell(row=r, column=5, value=f'=IF(C{r}>0,D{r}/C{r},"")').number_format = f.FMT_PCT
            ws.cell(row=r, column=6, value=float(rd.total_volume)).number_format = f.FMT_USD
            ws.cell(row=r, column=7, value=f"=IF($C$49>0,C{r}/$C$49,0)").number_format = f.FMT_PCT

        prim, ultim, total = 7, 48, 49
        ws.cell(row=total, column=1, value="Total")
        ws.cell(row=total, column=3, value=f"=SUM(C{prim}:C{ultim})").number_format = f.FMT_INT
        ws.cell(row=total, column=4, value=f"=SUM(D{prim}:D{ultim})").number_format = f.FMT_INT
        ws.cell(row=total, column=5, value=f'=IF(C{total}>0,D{total}/C{total},"")').number_format = f.FMT_PCT
        ws.cell(row=total, column=6, value=f"=SUM(F{prim}:F{ultim})").number_format = f.FMT_USD
        ws.cell(row=total, column=7, value=f"=SUM(G{prim}:G{ultim})").number_format = f.FMT_PCT
        f.borduri(ws, prim, ultim, 1, 7)
        f.rand_total(ws, total, 1, 7)
        f.nuante_volum(ws, f"C{prim}:C{ultim}")
        f.nuante_volum(ws, f"G{prim}:G{ultim}")
    ws.freeze_panes = "A7"


def _foaie_sursa_harti(wb, report):
    """Tabele auxiliare cu formule către foaia Geografie, folosite de Map Charts Excel."""
    geo = report.get("geography") or {}
    tabel = geo.get("tabel")
    if tabel is None or tabel.empty:
        return

    ws = wb.create_sheet("_MapData")
    ws.sheet_state = "veryHidden"
    ws.append(["County", "Country", "Default rate"])
    ws["E1"] = "County"
    ws["F1"] = "Country"
    ws["G1"] = "Credit share"

    # Două intervale separate, astfel încât fiecare Map Chart să aibă
    # două câmpuri geografice (județ + țară) și o singură valoare numerică.
    for i in range(len(tabel)):
        source_row = 7 + i
        map_row = 2 + i
        ws.cell(row=map_row, column=1, value=f"='{FOI['geografie']}'!A{source_row}")
        ws.cell(row=map_row, column=2, value=f"='{FOI['geografie']}'!B{source_row}")
        ws.cell(row=map_row, column=3, value=f"='{FOI['geografie']}'!E{source_row}")

        ws.cell(row=map_row, column=5, value=f"='{FOI['geografie']}'!A{source_row}")
        ws.cell(row=map_row, column=6, value=f"='{FOI['geografie']}'!B{source_row}")
        ws.cell(row=map_row, column=7, value=f"='{FOI['geografie']}'!G{source_row}")


# ---------------------------------------------------------------------------
# 06 – DATELE UTILIZATE (anexă pentru verificare)
# ---------------------------------------------------------------------------
def _foaie_date(ws, report):
    d = report["date_filtrate"]
    coloane = ["ID client", "Status", "Vârstă", "Venit anual", "Locuință", "Tipul creditului",
               "Grad de risc", "Suma creditului", "Dobândă", "Rata din venit", "Istoric neplată",
               "Data acordării", "Județ", "Cod județ"]
    f.antet(ws, 1, 1, coloane)
    for i, rd in enumerate(d.itertuples()):
        ws.append([
            f"CL-{rd.Index + 1:05d}",
            "🔴 Rău platnic" if rd.loan_status == 1 else "🟢 Bun platnic",
            rd.person_age,
            rd.person_income,
            rd.person_home_ownership,
            TIPURI_CREDIT.get(rd.loan_intent, rd.loan_intent),
            rd.loan_grade,
            rd.loan_amnt,
            None if rd.loan_int_rate != rd.loan_int_rate else rd.loan_int_rate / 100,
            rd.loan_percent_income,
            rd.cb_person_default_on_file,
            rd.loan_date.date(),
            rd.county,
            rd.county_code,
        ])
    ultim = len(d) + 1
    formate = {"D": f.FMT_USD, "H": f.FMT_USD, "I": f.FMT_PCT2, "J": "0%", "L": "dd.mm.yyyy"}
    for col, fmt in formate.items():
        for (c,) in ws.iter_rows(min_row=2, max_row=ultim, min_col=ord(col) - 64, max_col=ord(col) - 64):
            c.number_format = fmt
    f.latimi(ws, {get_column_letter(i + 1): l for i, l in
                  enumerate([11, 15, 8, 13, 12, 20, 9, 15, 10, 12, 12, 13, 22, 12])})
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:N{ultim}"


# ---------------------------------------------------------------------------
# 00 – REZUMAT
# ---------------------------------------------------------------------------
def _foaie_rezumat(ws, report, adrese, include_date):
    f.titlu(ws, "Raport complet – Asistarea deciziilor de acordare a creditelor",
            f"Generat la {report['generated_at']:%d.%m.%Y, ora %H:%M} · "
            "Sistem de asistare a deciziilor pentru creditele persoanelor fizice")
    f.latimi(ws, {"A": 3, "B": 36, "C": 30, "D": 14, "E": 30})

    # Indicatori principali (formule către celelalte foi)
    f.sectiune(ws, "B4", "Indicatori principali")
    f.antet(ws, 5, 2, ["Indicator", "Valoare", "Evaluare"])
    rand = 6
    risc = adrese.get("risc", {})
    vol = adrese.get("volum", {})
    dob = adrese.get("dobanda", {})
    s = report["summary"]

    def indicator(eticheta, valoare, fmt=None, evaluare=None):
        nonlocal rand
        f.eticheta_valoare(ws, rand, 2, eticheta, valoare, fmt)
        c = ws.cell(row=rand, column=4, value=evaluare)
        c.border = f.BORDURA
        c.alignment = Alignment(horizontal="center")
        rand += 1
        return rand - 1

    indicator("Total credite analizate",
              f"={ref('risc', risc['clienti'])}" if risc else s.get("total_credite", 0), f.FMT_INT)
    if risc:
        indicator("Clienți rău platnici", f"={ref('risc', risc['rau_platnici'])}", f.FMT_INT)
        r_rata = indicator("Rata de neplată", f"={ref('risc', risc['rata'])}", f.FMT_PCT,
                           f.formula_evaluare_risc(f"C{rand}", ref('risc', '$C$5'), ref('risc', '$C$6')))
        f.nuante_risc(ws, f"C{r_rata}", ref('risc', '$C$5'), ref('risc', '$C$6'))
        indicator("Volum total creditat", s["volum_total"], f.FMT_USD)
        indicator("Credit mediu", f"=C{rand - 1}/C6", f.FMT_USD)
    if vol:
        indicator("Estimare volum – perioada următoare", f"={ref('volum', vol['estimare'])}",
                  f.FMT_USD if report["volume_forecast"]["coloana"] == "suma" else f.FMT_INT,
                  f"={ref('volum', vol['directie'])}")
    if dob:
        r_var = indicator("Variația cererii la modificarea dobânzii", f"={ref('dobanda', dob['variatie'])}",
                          f.FMT_PCT_SEMN, f.formula_directie(f"C{rand}"))
        f.nuante_variatie(ws, f"C{r_var}")

    # Filtre și parametri
    rand += 1
    f.sectiune(ws, f"B{rand}", "Filtre aplicate")
    rand += 1
    for eticheta, valoare in report["filters"].items():
        f.eticheta_valoare(ws, rand, 2, eticheta, valoare)
        rand += 1
    rand += 1
    f.sectiune(ws, f"B{rand}", "Parametrii analizelor")
    rand += 1
    for eticheta, valoare in report["parameters"].items():
        f.eticheta_valoare(ws, rand, 2, eticheta, valoare)
        rand += 1

    # Concluzii
    rand += 1
    f.sectiune(ws, f"B{rand}", "Concluzii")
    rand += 1
    for propozitie in s.get("concluzii", []):
        text = f"• {propozitie}"
        ws.merge_cells(start_row=rand, start_column=2, end_row=rand, end_column=5)
        cell = ws.cell(row=rand, column=2, value=text)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        # Merged cells do not auto-fit in Excel; estimate a readable row height.
        wrapped_lines = max(1, (len(text) + 99) // 100)
        ws.row_dimensions[rand].height = max(22, wrapped_lines * 17)
        rand += 1

    # Legenda
    rand += 1
    f.sectiune(ws, f"B{rand}", "Legenda evaluărilor")
    rand += 1
    bun, rau = report["thresholds"]["bun"], report["thresholds"]["rau"]
    for eticheta, explicatie in [
        ("🟢 Bun", f"rata de neplată sub {bun:.0%}"),
        ("🟡 Mediu", f"rata de neplată între {bun:.0%} și {rau:.0%}"),
        ("🔴 Rău", f"rata de neplată de la {rau:.0%} în sus"),
        ("↗ / → / ↘", "direcția unei variații (creștere / constant / scădere); nu este o judecată bun/rău"),
        ("Nuanțe", "verde → galben → roșu pentru risc; alb → albastru pentru volume"),
    ]:
        f.eticheta_valoare(ws, rand, 2, eticheta, explicatie)
        rand += 1

    # Cuprins cu legături
    rand += 1
    f.sectiune(ws, f"B{rand}", "Cuprins")
    rand += 1
    for cheie, nume in FOI.items():
        if cheie == "rezumat" or (cheie == "date" and not include_date):
            continue
        c = ws.cell(row=rand, column=2, value=nume)
        c.hyperlink = f"#'{nume}'!A1"
        c.font = Font(color="1F4E79", underline="single")
        rand += 1

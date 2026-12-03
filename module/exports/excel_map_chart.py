"""Adaugă Map Charts native în workbook folosind Microsoft Excel prin COM.

openpyxl poate crea tabele și grafice uzuale, dar nu construiește tipul Excel
xlRegionMap. De aceea workbook-ul este întâi creat cu openpyxl, apoi deschis și
salvat de Excel pe Windows.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


XL_REGION_MAP = 140
XL_COLUMNS = 2
XL_CALCULATION_AUTOMATIC = -4105
XL_SHEET_VERY_HIDDEN = 2
XL_MOVE_AND_SIZE = 1


class NativeMapChartError(RuntimeError):
    """Excel Map Chart nu a putut fi creat în mediul curent."""


def add_native_map_charts(xlsx_bytes: bytes) -> bytes:
    """Returnează workbook-ul cu două Map Charts native, bazate pe foaia _MapData."""
    if sys.platform != "win32":
        raise NativeMapChartError(
            "Diagramele hartă native necesită Microsoft Excel pentru Microsoft 365 pe Windows. "
            "Rulați exportul Excel pe calculatorul Windows unde este instalat Excel."
        )

    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise NativeMapChartError(
            "Lipsește pywin32. Rulați pip install -r requirements.txt în mediul virtual."
        ) from exc

    temp_path = None
    excel = None
    workbook = None
    initialized = False

    try:
        pythoncom.CoInitialize()
        initialized = True

        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as temp_file:
            temp_file.write(xlsx_bytes)
            temp_path = Path(temp_file.name)

        excel = win32com.client.DispatchEx("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.ScreenUpdating = False
        excel.EnableEvents = False
        excel.AskToUpdateLinks = False
        excel.Calculation = XL_CALCULATION_AUTOMATIC

        workbook = excel.Workbooks.Open(
            Filename=str(temp_path),
            UpdateLinks=0,
            ReadOnly=False,
            AddToMru=False,
        )

        # Recalculează formulele din foaia auxiliară înainte de conectarea hărților.
        excel.CalculateFullRebuild()

        map_sheet = workbook.Worksheets("05 Geografie")
        data_sheet = workbook.Worksheets("_MapData")
        last_row = int(data_sheet.Cells(data_sheet.Rows.Count, 1).End(-4162).Row)

        if last_row < 3:
            raise NativeMapChartError("Nu există suficiente rânduri geografice pentru hărțile Excel.")

        chart_specs = [
            {
                "name": "MapDefaultRate",
                "title": "Rata de neplată pe județe",
                "source": data_sheet.Range(f"A1:C{last_row}"),
                "anchor": "I3",
                "height": 420,
            },
            {
                "name": "MapCreditShare",
                "title": "Ponderea județelor în totalul creditelor",
                "source": data_sheet.Range(f"E1:G{last_row}"),
                "anchor": "I27",
                "height": 420,
            },
        ]

        for spec in chart_specs:
            anchor = map_sheet.Range(spec["anchor"])
            chart_object = map_sheet.ChartObjects().Add(
                anchor.Left,
                anchor.Top,
                690,
                spec["height"],
            )
            chart_object.Name = spec["name"]
            chart_object.Placement = XL_MOVE_AND_SIZE

            chart = chart_object.Chart
            chart.ChartType = XL_REGION_MAP
            chart.SetSourceData(Source=spec["source"], PlotBy=XL_COLUMNS)
            chart.PlotVisibleOnly = False
            chart.HasTitle = True
            chart.ChartTitle.Text = spec["title"]
            chart.HasLegend = True

        # Păstrăm sursa graficelor ascunsă, dar accesibilă pentru formule și editare.
        data_sheet.Visible = XL_SHEET_VERY_HIDDEN

        workbook.Save()
        workbook.Close(SaveChanges=True)
        workbook = None

        return temp_path.read_bytes()

    except NativeMapChartError:
        raise
    except Exception as exc:
        raise NativeMapChartError(
            "Excel nu a putut crea diagramele hartă native. Verificați că aveți "
            "Microsoft 365 pentru desktop, că Excel poate accesa internetul și că "
            "județele sunt recunoscute de serviciul Maps. Eroare: "
            f"{exc}"
        ) from exc
    finally:
        if workbook is not None:
            try:
                workbook.Close(SaveChanges=False)
            except Exception:
                pass
        if excel is not None:
            try:
                excel.ScreenUpdating = True
                excel.EnableEvents = True
                excel.Quit()
            except Exception:
                pass
        if initialized:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass
        if temp_path and temp_path.exists():
            try:
                os.unlink(temp_path)
            except OSError:
                pass

"""Agregarea distribuției geografice din dataset-ul principal, cu poligoane județene.
Localizarea fiecărei înregistrări este sintetică și este marcată ca atare.
"""
import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GEOJSON_PATH = PROJECT_ROOT / "data" / "romania_counties.geojson"
SYNTHETIC_SOURCE = (
    "Repartizare demonstrativă sintetică, ponderată după populația rezidentă "
    "provizorie la 1 ianuarie 2026 (INS, matrice POP105A, prin statistici.ro)"
)
REQUIRED_DATA_COLUMNS = {"county_code", "county", "loan_status", "loan_amnt"}


def _unavailable(note):
    return {"disponibil": False, "nota": note, "tabel": None, "geojson": None,
            "sursa": None, "perioada": None}


def _load_geojson():
    if not GEOJSON_PATH.exists():
        return None, "Fișierul data/romania_counties.geojson nu există."
    try:
        geojson = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, f"GeoJSON-ul nu a putut fi citit: {exc}"
    if geojson.get("type") != "FeatureCollection" or not isinstance(geojson.get("features"), list):
        return None, "Fișierul GeoJSON nu este un FeatureCollection valid."
    if len(geojson["features"]) != 42:
        return None, f"Se așteptau 42 de unități județene, au fost găsite {len(geojson['features'])}."
    for feature in geojson["features"]:
        props = feature.get("properties") or {}
        if not props.get("code") or not props.get("name_ro"):
            return None, "Un poligon nu are cod sau denumire județeană."
        if props.get("longitude") is None or props.get("latitude") is None:
            return None, f"Lipsesc coordonatele reprezentative pentru {props.get('name_ro')}."
    return geojson, None


def build_geographic_data(df):
    """Agregă datele deja filtrate, păstrând aceeași bază pentru Excel și PDF."""
    missing = sorted(REQUIRED_DATA_COLUMNS - set(df.columns))
    if missing:
        return _unavailable(
            "Dataset-ul nu conține coloanele geografice necesare: " + ", ".join(missing)
            + ". Actualizați CSV-ul cu county_code și county."
        )
    geojson, error = _load_geojson()
    if error:
        return _unavailable(error)

    work = df.copy()
    work["county_code"] = work["county_code"].astype(str).str.strip().str.upper()
    work["county"] = work["county"].astype(str).str.strip()
    work["loan_status"] = pd.to_numeric(work["loan_status"], errors="coerce")
    work["loan_amnt"] = pd.to_numeric(work["loan_amnt"], errors="coerce")
    if work[["county_code", "county", "loan_status", "loan_amnt"]].isna().any().any():
        return _unavailable("Există valori lipsă în datele geografice ale înregistrărilor filtrate.")

    features = geojson["features"]
    expected = {str(f["properties"]["code"]).upper() for f in features}
    unknown = sorted(set(work["county_code"]) - expected)
    if unknown:
        return _unavailable("Coduri județene fără poligon în GeoJSON: " + ", ".join(unknown))

    grouped = (
        work.groupby(["county_code", "county"], as_index=False)
        .agg(
            loan_count=("loan_status", "count"),
            bad_payers=("loan_status", "sum"),
            total_volume=("loan_amnt", "sum"),
        )
    )
    grouped["bad_payers"] = grouped["bad_payers"].astype(int)
    grouped["loan_count"] = grouped["loan_count"].astype(int)

    meta = pd.DataFrame([
        {
            "county_code": f["properties"]["code"],
            "county_name": f["properties"]["name_ro"],
            "latitude": f["properties"]["latitude"],
            "longitude": f["properties"]["longitude"],
            "resident_population_2026": f["properties"]["resident_population_2026"],
        }
        for f in features
    ])
    table = meta.merge(
        grouped,
        left_on=["county_code", "county_name"],
        right_on=["county_code", "county"],
        how="left",
    )
    table["loan_count"] = table["loan_count"].fillna(0).astype(int)
    table["bad_payers"] = table["bad_payers"].fillna(0).astype(int)
    table["total_volume"] = table["total_volume"].fillna(0.0).astype(float)
    table["default_rate"] = table["bad_payers"].div(table["loan_count"].where(table["loan_count"] > 0))
    total_credits = int(table["loan_count"].sum())
    table["credit_share"] = (
        table["loan_count"].div(total_credits) if total_credits > 0 else 0.0
    )
    table["source"] = SYNTHETIC_SOURCE
    if "loan_date" in work.columns and not work.empty:
        years = pd.to_datetime(work["loan_date"], errors="coerce").dt.year.dropna()
        period = f"{int(years.min())}–{int(years.max())}" if not years.empty else "Perioadă indisponibilă"
    else:
        period = "Perioadă indisponibilă"
    table["period"] = period
    table["data_type"] = "synthetic_demo"
    table["assignment_method"] = "weighted_random_seed_20261202"
    table = table[
        [
            "county_name", "loan_count", "bad_payers", "total_volume", "default_rate",
            "credit_share", "county_code", "latitude", "longitude", "resident_population_2026",
            "source", "period", "data_type", "assignment_method",
        ]
    ].sort_values("county_name").reset_index(drop=True)

    total_loans = int(table["loan_count"].sum())
    total_bad = int(table["bad_payers"].sum())
    total_rate = total_bad / total_loans if total_loans else 0
    note = (
        "DATE SINTETICE PENTRU DEMONSTRAȚIE. Județele au fost repartizate determinist "
        "în dataset, aleator ponderat după populația rezidentă provizorie 2026; această repartizare "
        "nu reprezintă adresele reale ale clienților și nici distribuția reală a creditelor. "
        f"Pentru selecția curentă: {total_loans:,} credite, rata agregată de neplată {total_rate:.1%}. "
        "Aceleași înregistrări filtrate alimentează toate cele patru analize și agregarea geografică."
    )
    return {
        "disponibil": True,
        "nota": note,
        "tabel": table,
        "geojson": geojson,
        "sursa": SYNTHETIC_SOURCE,
        "perioada": period,
        "data_type": "synthetic_demo",
    }

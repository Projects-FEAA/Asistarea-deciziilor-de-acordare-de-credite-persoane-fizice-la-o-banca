"""Validare date geografice pentru proiectul SAD.
Dataset-ul principal nu include localizare. Nu sunt generate asocieri artificiale.
Fișiere opționale: data/credit_geography.csv și data/romania_counties.geojson.
Schema este documentată în data/GEOGRAPHY_DATA.md.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "data" / "credit_geography.csv"
GEOJSON_PATH = ROOT / "data" / "romania_counties.geojson"
REQUIRED = {
    "county_code", "county_name", "loan_count", "bad_payers", "total_volume",
    "latitude", "longitude", "source", "period",
}


def _unavailable(note):
    return {"disponibil": False, "nota": note, "tabel": None, "geojson": None,
            "sursa": None, "perioada": None}


def load_geographic_data():
    missing = [p for p in (CSV_PATH, GEOJSON_PATH) if not p.exists()]
    if missing:
        names = ", ".join(str(p.relative_to(ROOT)) for p in missing)
        return _unavailable(
            f"Lipsesc fișierele geografice: {names}. Dataset-ul principal nu conține "
            "județ/localitate; nu au fost inventate localizări. Consultați data/GEOGRAPHY_DATA.md."
        )
    try:
        df = pd.read_csv(CSV_PATH, dtype={"county_code": str})
        geojson = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        return _unavailable(f"Datele geografice nu au putut fi citite: {exc}")

    absent = sorted(REQUIRED - set(df.columns))
    if absent:
        return _unavailable("Lipsesc coloanele obligatorii: " + ", ".join(absent))
    if df.empty:
        return _unavailable("Fișierul credit_geography.csv nu conține înregistrări.")

    df = df.copy()
    df["county_code"] = df["county_code"].astype(str).str.strip().str.upper()
    for col in ("loan_count", "bad_payers", "total_volume", "latitude", "longitude"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[list(REQUIRED)].isna().any().any():
        return _unavailable("Există valori lipsă sau nenumerice în coloanele geografice.")
    if df["county_code"].duplicated().any():
        return _unavailable("Există coduri county_code duplicate.")
    if df[["county_name", "source", "period"]].astype(str).apply(
        lambda col: col.str.strip().eq("")
    ).any().any():
        return _unavailable("county_name, source și period trebuie completate.")
    if (df["loan_count"] <= 0).any() or (df["total_volume"] < 0).any():
        return _unavailable("loan_count trebuie să fie pozitiv, iar total_volume nenegativ.")
    if ((df["bad_payers"] < 0) | (df["bad_payers"] > df["loan_count"])).any():
        return _unavailable("bad_payers trebuie să fie între 0 și loan_count.")
    if not df["latitude"].between(-90, 90).all() or not df["longitude"].between(-180, 180).all():
        return _unavailable("Coordonatele geografice nu sunt valide.")
    features = geojson.get("features") if isinstance(geojson, dict) else None
    if not isinstance(features, list) or not features:
        return _unavailable("GeoJSON-ul nu conține un FeatureCollection valid.")
    codes = {str(f.get("properties", {}).get("code", "")).upper() for f in features}
    missing_codes = sorted(set(df["county_code"]) - codes)
    if missing_codes:
        return _unavailable("Coduri fără poligon corespondent: " + ", ".join(missing_codes))

    df["default_rate"] = df["bad_payers"] / df["loan_count"]
    sources = df["source"].astype(str).str.strip().unique().tolist()
    periods = df["period"].astype(str).str.strip().unique().tolist()
    return {
        "disponibil": True,
        "nota": (
            f"Sursă: {', '.join(sources)}. Perioadă: {', '.join(periods)}. "
            "Agregate geografice independente; filtrele generale ale raportului nu se aplică."
        ),
        "tabel": df.sort_values("county_name").reset_index(drop=True),
        "geojson": geojson,
        "sursa": ", ".join(sources),
        "perioada": ", ".join(periods),
    }

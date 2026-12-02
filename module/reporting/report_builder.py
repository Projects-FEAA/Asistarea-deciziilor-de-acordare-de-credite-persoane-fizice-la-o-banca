"""Construirea raportului complet: filtrele raportului și structura comună `report_data`.

Raportul NU depinde de pagina deschisă în aplicație. Are propriile „Filtre raport”
și „Parametri raport” în bara laterală, iar toate cele patru analize se calculează
aici, cu aceleași funcții pe care le folosesc paginile (module/reporting/report_data.py).

CONTRACTUL DE DATE (folosit de exportul Excel și de exportul PDF)
-----------------------------------------------------------------
report_data = {
    "generated_at":    datetime – momentul generării
    "filters":         dict – filtrele aplicate, ca text lizibil ({"Vârstă": "20 – 94 ani", ...})
    "parameters":      dict – parametrii analizelor, ca text lizibil
    "thresholds":      {"bun": 0.15, "rau": 0.30} – pragurile ratei de neplată (fracții)
    "summary":         dict – indicatorii generali + lista "concluzii" (propoziții)
    "credit_share":    DataFrame sau None – ponderea tipurilor de credit
    "delinquency":     dict sau None – {"indicatori": {...}, "pe_criterii": {nume: DataFrame}}
    "volume_forecast": dict sau None – rezultatul calc_prognoza_volum + "indicator", "granularitate"
    "interest_impact": dict sau None – rezultatul calc_impact_dobanda + "delta", "elasticitate", "criteriu"
    "geography":       dict – {"disponibil": bool, "nota": str, ...} (completat de Studentul 2)
    "date_filtrate":   DataFrame – înregistrările care trec de filtre (pentru anexă)
    "mesaje":          dict – explicații pentru secțiunile care nu au putut fi calculate
}
Când o secțiune nu are date suficiente, valoarea ei este None și motivul apare în "mesaje".
"""
from datetime import datetime

from module.geographic.geographic_data import build_geographic_data

import streamlit as st

from module.data_loader import INTERVALE_VENIT, TIPURI_CREDIT
from module.filters import aplica_filtre
from module.reporting.report_data import (
    CRITERII_RISC, CRITERII_GRUPARE, GRANULARITATE, INDICATORI_VOLUM,
    calc_pondere_credite, calc_indicatori_risc, calc_risc_pe_categorii,
    calc_prognoza_volum, calc_impact_dobanda,
)

# Pragurile implicite pentru rata de neplată (în procente):
# sub „bun” = 🟢 Bun, între „bun” și „rău” = 🟡 Mediu, de la „rău” în sus = 🔴 Rău
PRAG_BUN_IMPLICIT = 15.0
PRAG_RAU_IMPLICIT = 30.0


def filtre_raport(df):
    """Desenează în bara laterală panoul raportului și întoarce (filtre, parametri).

    Filtrele raportului sunt separate de filtrele paginilor: raportul conține
    toate analizele, deci nu poate depinde de pagina deschisă în acel moment.
    """
    luni = sorted(df['loan_date'].dt.to_period('M').astype(str).unique())

    with st.sidebar:
        st.markdown("### 📑 Raport complet")
        st.caption("Raportul conține toate cele patru analize, calculate cu filtrele de mai jos.")

        with st.expander("Filtre raport"):
            min_v, max_v = int(df['person_age'].min()), int(df['person_age'].max())
            varsta = st.slider("Vârstă", min_v, max_v, (min_v, max_v), key="rap_age")

            locuinte = ["Toate"] + sorted(df['person_home_ownership'].unique())
            locuinta = st.selectbox("Statutul locuinței", locuinte, key="rap_home")

            venituri = st.multiselect(
                "Venit anual", list(INTERVALE_VENIT.keys()), key="rap_income", placeholder="Toate"
            )
            scopuri = st.multiselect(
                "Tipul creditului",
                sorted(df['loan_intent'].dropna().unique(), key=lambda x: TIPURI_CREDIT.get(x, x)),
                format_func=lambda x: TIPURI_CREDIT.get(x, x),
                key="rap_intent",
                placeholder="Toate",
            )

        with st.expander("Parametri raport"):
            st.markdown("**Prognoza volumului (punctul 3)**")
            perioada = st.select_slider(
                "Istoricul folosit", options=luni, value=(luni[0], luni[-1]), key="rap_period"
            )
            indicator = st.selectbox("Ce estimăm", list(INDICATORI_VOLUM.keys()), key="rap_indicator")
            granularitate = st.selectbox("Grupează pe", list(GRANULARITATE.keys()), key="rap_gran")
            orizont = st.slider("Câte perioade estimăm", 1, 12, 6, key="rap_orizont")

            st.markdown("**Simularea dobânzii (punctul 4)**")
            delta = st.slider(
                "Modificarea dobânzii (pp)", -5.0, 5.0, 1.0, step=0.5, key="rap_delta"
            )
            elast = st.slider(
                "Elasticitatea cererii (ε)", -3.0, -0.1, -1.0, step=0.1, key="rap_elast"
            )
            criteriu = st.selectbox("Grupează simularea după", CRITERII_GRUPARE, key="rap_group")

            st.markdown("**Praguri pentru rata de neplată**")
            prag_bun, prag_rau = st.slider(
                "🟢 Bun sub … / 🔴 Rău de la … (%)",
                0.0, 100.0, (PRAG_BUN_IMPLICIT, PRAG_RAU_IMPLICIT), step=1.0, key="rap_praguri",
            )
            st.caption(f"🟢 sub {prag_bun:.0f}% · 🟡 {prag_bun:.0f}–{prag_rau:.0f}% · 🔴 de la {prag_rau:.0f}%")

    filtre = {
        "varsta": varsta,
        "locuinta": locuinta,
        "venituri": venituri,
        "scopuri": scopuri,
        "extra": None,
    }
    parametri = {
        "perioada": perioada,
        "indicator": indicator,
        "granularitate": granularitate,
        "orizont": orizont,
        "delta": delta,
        "elasticitate": elast,
        "criteriu": criteriu,
        "prag_bun": prag_bun,
        "prag_rau": prag_rau,
    }
    return filtre, parametri


def descriere_filtre(filtre):
    """Filtrele ca text lizibil, pentru a fi afișate în raport."""
    return {
        "Vârstă": f"{filtre['varsta'][0]} – {filtre['varsta'][1]} ani",
        "Statutul locuinței": filtre["locuinta"],
        "Venit anual": ", ".join(filtre["venituri"]) if filtre["venituri"] else "Toate",
        "Tipul creditului": (
            ", ".join(TIPURI_CREDIT.get(s, s) for s in filtre["scopuri"]) if filtre["scopuri"] else "Toate"
        ),
    }


def descriere_parametri(p):
    """Parametrii analizelor ca text lizibil, pentru a fi afișați în raport."""
    return {
        "Prognoză – istoric folosit": f"{p['perioada'][0]} – {p['perioada'][1]}",
        "Prognoză – indicator": p["indicator"],
        "Prognoză – grupare": p["granularitate"],
        "Prognoză – perioade estimate": p["orizont"],
        "Dobândă – modificare (pp)": f"{p['delta']:+.1f}",
        "Dobândă – elasticitate (ε)": f"{p['elasticitate']:.1f}",
        "Dobândă – grupare": p["criteriu"],
        "Prag rata de neplată – 🟢 Bun sub": f"{p['prag_bun']:.0f}%",
        "Prag rata de neplată – 🔴 Rău de la": f"{p['prag_rau']:.0f}%",
    }


def build_report_data(df, filtre, parametri):
    """Calculează toate cele patru analize pentru raport și le pune în structura comună."""
    df_f = aplica_filtre(df, filtre)
    mesaje = {}

    report = {
        "generated_at": datetime.now(),
        "filters": descriere_filtre(filtre),
        "parameters": descriere_parametri(parametri),
        "thresholds": {"bun": parametri["prag_bun"] / 100, "rau": parametri["prag_rau"] / 100},
        "credit_share": None,
        "delinquency": None,
        "volume_forecast": None,
        "interest_impact": None,
        "geography": build_geographic_data(df_f),
        "date_filtrate": df_f,
        "mesaje": mesaje,
    }

    if df_f.empty:
        mesaj = "Nu există credite care să corespundă filtrelor raportului."
        for sectiune in ["credit_share", "delinquency", "volume_forecast", "interest_impact"]:
            mesaje[sectiune] = mesaj
        report["summary"] = {"total_credite": 0, "concluzii": [mesaj]}
        return report

    # 1. Ponderea tipurilor de credit
    pondere = calc_pondere_credite(df_f)
    pondere.insert(0, 'Tip credit', pondere['Destinație Credit'].map(lambda x: TIPURI_CREDIT.get(x, x)))
    report["credit_share"] = pondere

    # 2. Rău / bun platnici – indicatorii și tabelele pentru toate criteriile
    report["delinquency"] = {
        "indicatori": calc_indicatori_risc(df_f, df),
        "pe_criterii": {
            nume: calc_risc_pe_categorii(df_f, coloana, nume)
            for nume, coloana in CRITERII_RISC.items()
        },
    }

    # 3. Prognoza volumului (pe perioada aleasă din istoric)
    luna_credit = df_f['loan_date'].dt.to_period('M').astype(str)
    df_perioada = df_f[luna_credit.between(parametri["perioada"][0], parametri["perioada"][1])]
    coloana, _, _ = INDICATORI_VOLUM[parametri["indicator"]]
    cod_perioada, plural = GRANULARITATE[parametri["granularitate"]]
    prognoza = None
    if not df_perioada.empty:
        prognoza = calc_prognoza_volum(
            df_perioada, parametri["perioada"], cod_perioada, coloana, parametri["orizont"]
        )
    if prognoza is None:
        mesaje["volume_forecast"] = f"Istoric insuficient: sunt necesare cel puțin 3 {plural} cu date."
    else:
        prognoza["indicator"] = parametri["indicator"]
        prognoza["coloana"] = coloana
        prognoza["granularitate"] = parametri["granularitate"]
        report["volume_forecast"] = prognoza

    # 4. Impactul dobânzii (doar creditele cu dobânda completată)
    df_valid = df_f.dropna(subset=['loan_int_rate'])
    if df_valid.empty:
        mesaje["interest_impact"] = "Niciun credit filtrat nu are rata dobânzii completată."
    else:
        impact = calc_impact_dobanda(
            df_valid, parametri["delta"], parametri["elasticitate"], parametri["criteriu"]
        )
        impact.update({
            "delta": parametri["delta"],
            "elasticitate": parametri["elasticitate"],
            "criteriu": parametri["criteriu"],
        })
        report["interest_impact"] = impact

    report["summary"] = _rezumat(report, df_f)
    return report


def _rezumat(report, df_f):
    """Indicatorii generali și concluziile descriptive ale raportului."""
    risc = report["delinquency"]["indicatori"]
    rezumat = {
        "total_credite": len(df_f),
        "rau_platnici": risc["rau_platnici"],
        "rata_neplata": risc["rata_neplata"] / 100,
        "volum_total": float(df_f['loan_amnt'].sum()),
        "credit_mediu": float(df_f['loan_amnt'].mean()),
        "dobanda_medie": float(df_f['loan_int_rate'].mean()) if df_f['loan_int_rate'].notna().any() else None,
    }

    concluzii = []
    pondere = report["credit_share"]
    top = pondere.iloc[0]
    concluzii.append(
        f"Cel mai frecvent tip de credit este „{top['Tip credit']}”, "
        f"cu {top['Număr Credite']:,} credite ({top['Procent (%)']:.1f}% din total)."
    )

    grad = report["delinquency"]["pe_criterii"]["Grad de risc"]
    cel_mai_riscant = grad.iloc[0]
    concluzii.append(
        f"Rata de neplată a segmentului este {risc['rata_neplata']:.1f}% "
        f"({risc['diferenta_pp']:+.1f} pp față de media tuturor clienților). "
        f"Cea mai mare rată apare la gradul de risc {cel_mai_riscant['Grad de risc']} "
        f"({cel_mai_riscant['Rata de neplată (%)']:.1f}%)."
    )

    prog = report["volume_forecast"]
    if prog is not None:
        concluzii.append(
            f"Trendul volumului ({prog['indicator'].lower()}, pe {prog['granularitate'].lower()}) este "
            f"{'aproximativ constant' if prog['directie'] == 'constant' else 'în ' + prog['directie']}; "
            f"estimarea pentru {prog['prognoza']['Eticheta'].iloc[0]} este "
            f"{prog['estimare_urmatoare']:,.0f} (R² = {prog['r_patrat']:.2f})."
        )

    imp = report["interest_impact"]
    if imp is not None:
        concluzii.append(
            f"La o modificare a dobânzii de {imp['delta']:+.1f} pp și elasticitate {imp['elasticitate']:.1f}, "
            f"volumul estimat al cererii variază cu {imp['variatie']:+.1%} (model ipotetic)."
        )

    rezumat["concluzii"] = concluzii
    return rezumat


@st.cache_data(show_spinner=False, max_entries=4, ttl=900)
def _cached_report_data(df, filtre, parametri):
    """Calculează o singură dată raportul pentru aceeași combinație de date și filtre."""
    return build_report_data(df, filtre, parametri)


@st.cache_data(show_spinner=False, max_entries=4, ttl=900)
def _cached_excel_export(df, filtre, parametri, include_date):
    """Păstrează workbook-ul pregătit pentru a elimina timpul de generare de la click."""
    from module.exports.excel_export import generate_excel

    report = _cached_report_data(df, filtre, parametri)
    return generate_excel(report, include_date=include_date)


@st.cache_data(show_spinner=False, max_entries=4, ttl=900)
def _cached_pdf_export(df, filtre, parametri):
    """Păstrează PDF-ul pregătit pentru a elimina timpul de generare de la click."""
    from module.exports.pdf_export import generate_pdf

    report = _cached_report_data(df, filtre, parametri)
    return generate_pdf(report)


def panou_export(df):
    """Panoul global de export, cu fișiere pregătite și memorate în cache.

    Fișierele sunt construite înainte de afișarea butoanelor și reutilizate
    15 minute pentru aceeași combinație de dataset, filtre și parametri.
    Astfel, apăsarea butonului descarcă direct bytes deja generați.
    """
    filtre, parametri = filtre_raport(df)

    with st.sidebar:
        include_date = st.checkbox(
            "Include anexa cu datele filtrate (foaia 06)", value=True, key="rap_include_date"
        )

        with st.spinner("Se pregătesc exporturile pentru filtrele selectate..."):
            excel_bytes = _cached_excel_export(df, filtre, parametri, include_date)
            pdf_bytes = _cached_pdf_export(df, filtre, parametri)

        st.download_button(
            "📊 Export Excel – raport complet",
            data=excel_bytes,
            file_name=f"Raport_credite_Excel_{datetime.now():%Y-%m-%d_%H-%M}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="rap_excel",
        )

        st.download_button(
            "📄 Export PDF – raport complet",
            data=pdf_bytes,
            file_name=f"Raport_credite_PDF_{datetime.now():%Y-%m-%d_%H-%M}.pdf",
            mime="application/pdf",
            key="rap_pdf",
        )

    return filtre, parametri

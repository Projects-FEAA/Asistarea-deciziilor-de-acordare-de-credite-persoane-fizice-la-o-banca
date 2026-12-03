"""Stratul comun de calcul („bucătăria comună”) al aplicației.

Funcțiile de aici NU desenează nimic pe ecran (nu folosesc Streamlit).
Primesc un tabel deja filtrat și parametrii analizei, apoi întorc rezultatele:
tabele pandas și cifre. Le folosesc:
  - paginile aplicației (pages/*.py), ca să afișeze rezultatele;
  - generatorul Excel și generatorul PDF, ca să scrie raportul complet.
Așa, aceleași filtre dau aceleași cifre în aplicație, în Excel și în PDF.
"""

import numpy as np
import pandas as pd

from module.data_loader import (
    TIPURI_CREDIT, INTERVALE_VENIT, INTERVALE_VARSTA, limite_intervale,
)

# Criteriile după care se poate împărți analiza rău-platnicilor:
# "nume afișat": coloana din tabel
CRITERII_RISC = {
    "Grad de risc": "loan_grade",
    "Tipul creditului": "loan_intent",
    "Statutul locuinței": "person_home_ownership",
    "Istoric de neplată": "cb_person_default_on_file",
}


# ---------------------------------------------------------------------------
# 1. PONDEREA TIPURILOR DE CREDIT
# ---------------------------------------------------------------------------
def calc_pondere_credite(df_f):
    """Câte credite are fiecare tip și ce procent reprezintă din total.

    Întoarce un tabel cu coloanele: Destinație Credit, Număr Credite, Procent (%),
    ordonat de la tipul cel mai frecvent la cel mai rar.
    """
    pondere = df_f['loan_intent'].value_counts().reset_index()
    pondere.columns = ['Destinație Credit', 'Număr Credite']

    total = pondere['Număr Credite'].sum()
    pondere['Procent (%)'] = (pondere['Număr Credite'] / total * 100).round(2)
    return pondere


# ---------------------------------------------------------------------------
# 2. CLIENȚI RĂU / BUN PLATNICI
# ---------------------------------------------------------------------------
def calc_indicatori_risc(df_f, df_total):
    """Cifrele principale ale analizei de risc pentru segmentul filtrat.

    df_f     -> clienții care trec de filtre
    df_total -> toți clienții (pentru media generală, punctul de comparație)
    """
    rata_generala = df_total['loan_status'].mean() * 100
    rata_neplata = df_f['loan_status'].mean() * 100

    return {
        "clienti": len(df_f),
        "rau_platnici": int(df_f['loan_status'].sum()),
        "rata_neplata": rata_neplata,
        "rata_generala": rata_generala,
        "diferenta_pp": rata_neplata - rata_generala,
    }


def calc_risc_pe_categorii(df_f, coloana, nume_categorie="Categorie"):
    """Rata de neplată pentru fiecare categorie a coloanei alese.

    coloana        -> coloana după care împărțim clienții (ex. "loan_grade")
    nume_categorie -> cum se va numi prima coloană a tabelului (ex. "Grad de risc")

    Întoarce un tabel ordonat de la categoria cea mai riscantă la cea mai sigură.
    """
    analiza = df_f.groupby(coloana).agg(
        numar_clienti=('loan_status', 'count'),
        rau_platnici=('loan_status', 'sum'),
        rata_neplata=('loan_status', 'mean'),
    ).reset_index()
    analiza['rata_neplata'] = (analiza['rata_neplata'] * 100).round(1)
    analiza = analiza.sort_values('rata_neplata', ascending=False)
    analiza.columns = [nume_categorie, 'Clienți', 'Rău platnici', 'Rata de neplată (%)']
    return analiza


# ---------------------------------------------------------------------------
# 3. ESTIMAREA VOLUMULUI DE CREDITE PENTRU PERIOADA URMĂTOARE
# ---------------------------------------------------------------------------
# Ce putem estima: "nume afișat": (coloana din tabel, formatul numărului, ce scriem după număr)
INDICATORI_VOLUM = {
    "Număr de credite": ("numar", ",.0f", ""),
    "Valoare totală ($)": ("suma", ",.0f", " $"),
}

# Cum grupăm datele: "nume afișat": (codul pandas, cum îi spunem la plural)
GRANULARITATE = {
    "Lună": ("M", "luni"),
    "Trimestru": ("Q", "trimestre"),
}

# Numărul minim de perioade de istoric necesar pentru a calcula un trend
MIN_PERIOADE_TREND = 3


def calc_prognoza_volum(df_f, perioada, cod_perioada, coloana, orizont):
    """Trendul liniar al creditelor acordate și prelungirea lui în viitor.

    df_f         -> creditele filtrate (deja restrânse la perioada aleasă)
    perioada     -> (prima lună, ultima lună), ex. ("2021-01", "2023-12")
    cod_perioada -> "M" (lună) sau "Q" (trimestru)
    coloana      -> "numar" (câte credite) sau "suma" (valoarea lor)
    orizont      -> câte perioade estimăm în viitor

    Întoarce None dacă istoricul are mai puțin de MIN_PERIOADE_TREND perioade.
    Altfel întoarce un dicționar cu tabelele „istoric” și „prognoza” și cifrele principale.
    """
    # Totalul pe fiecare perioadă
    istoric = df_f.groupby(df_f['loan_date'].dt.to_period(cod_perioada)).agg(
        numar=('loan_amnt', 'count'),
        suma=('loan_amnt', 'sum'),
    )

    # Ne asigurăm că apar toate perioadele, inclusiv cele fără credite (cu 0)
    prima = pd.Period(perioada[0], 'M').asfreq(cod_perioada)
    ultima = pd.Period(perioada[1], 'M').asfreq(cod_perioada)
    toate_perioadele = pd.period_range(prima, ultima, freq=cod_perioada)
    istoric = istoric.reindex(toate_perioadele, fill_value=0)
    istoric = istoric.rename_axis('Perioada').reset_index()

    if len(istoric) < MIN_PERIOADE_TREND:
        return None

    # Trendul: cea mai potrivită linie dreaptă prin punctele din trecut
    x = np.arange(len(istoric))              # 0, 1, 2, ... (numărul perioadei)
    y = istoric[coloana]                     # valorile reale
    panta, start = np.polyfit(x, y, 1)       # linia: valoare = start + panta * x
    istoric['Trend'] = start + panta * x

    # Cât de mult se abat valorile reale de la linie, în medie
    abatere = (y - istoric['Trend']).std()

    # Cât de bine explică linia datele (R², între 0 și 1)
    total_patrate = ((y - y.mean()) ** 2).sum()
    r_patrat = 1 - ((y - istoric['Trend']) ** 2).sum() / total_patrate if total_patrate > 0 else 0.0

    # Prognoza: prelungim linia în viitor
    x_viitor = np.arange(len(istoric), len(istoric) + orizont)
    ultima_perioada = istoric['Perioada'].iloc[-1]

    prognoza = pd.DataFrame({
        'Perioada': [ultima_perioada + i for i in range(1, orizont + 1)],
        'Estimare': start + panta * x_viitor,
    })
    prognoza['Estimare'] = prognoza['Estimare'].clip(lower=0)
    prognoza['Minim'] = (prognoza['Estimare'] - 2 * abatere).clip(lower=0)
    prognoza['Maxim'] = prognoza['Estimare'] + 2 * abatere

    # Perioadele ca text: "2024-01", "2024Q1" ...
    istoric['Eticheta'] = istoric['Perioada'].astype(str)
    prognoza['Eticheta'] = prognoza['Perioada'].astype(str)

    media_istorica = y.mean()
    estimare_urmatoare = prognoza['Estimare'].iloc[0]

    # Direcția trendului: sub 0,5% din medie pe perioadă îl considerăm constant
    if abs(panta) < 0.005 * media_istorica:
        directie = "constant"
    elif panta > 0:
        directie = "creștere"
    else:
        directie = "scădere"

    return {
        "istoric": istoric,
        "prognoza": prognoza,
        "panta": panta,
        "start": start,
        "abatere": abatere,
        "r_patrat": r_patrat,
        "media_istorica": media_istorica,
        "estimare_urmatoare": estimare_urmatoare,
        "total_estimat": prognoza['Estimare'].sum(),
        "diferenta_pct": (estimare_urmatoare / media_istorica - 1) * 100 if media_istorica > 0 else 0,
        "directie": directie,
    }


# ---------------------------------------------------------------------------
# 4. CEREREA DE CREDITE LA REDUCEREA / CREȘTEREA DOBÂNZII
# ---------------------------------------------------------------------------
# Criteriile după care se poate grupa simularea
CRITERII_GRUPARE = ["Tipul creditului", "Interval de vârstă", "Interval de venit"]


def calc_impact_dobanda(df_valid, delta, elast, criteriu):
    """Simularea cererii cu model de elasticitate constantă.

    Volum nou = Volum actual × (Rata nouă / Rata actuală) ^ ε

    df_valid -> creditele filtrate care au rata dobânzii completată
    delta    -> modificarea dobânzii, în puncte procentuale (ex. +1.0)
    elast    -> elasticitatea cererii (ε, negativă, ex. -1.0)
    criteriu -> unul din CRITERII_GRUPARE, pentru tabelul pe grupuri

    Întoarce un dicționar cu cifrele scenariului total, tabelul „pe_grup”
    și tabelele „istoric” / „prognoza” pe niveluri de dobândă.
    """
    df_valid = df_valid.copy()

    # Scenariul total
    rata_medie = df_valid['loan_int_rate'].mean()
    volum_baza = df_valid['loan_amnt'].sum()

    # Prognoza pe grupuri
    if criteriu == "Tipul creditului":
        df_valid['grup'] = df_valid['loan_intent'].map(lambda x: TIPURI_CREDIT.get(x, x))
    elif criteriu == "Interval de vârstă":
        df_valid['grup'] = pd.cut(
            df_valid['person_age'],
            bins=limite_intervale(INTERVALE_VARSTA),
            labels=list(INTERVALE_VARSTA.keys()),
            right=False,
        )
    else:  # Interval de venit
        df_valid['grup'] = pd.cut(
            df_valid['person_income'],
            bins=limite_intervale(INTERVALE_VENIT),
            labels=list(INTERVALE_VENIT.keys()),
            right=False,
        )

    # Păstrăm și înregistrările care nu intră într-un interval definit.
    # Astfel, totalul grupurilor rămâne reconciliabil cu scenariul general.
    df_valid['grup'] = df_valid['grup'].astype("object").fillna("Neclasificat")

    # observed=True: intervalele goale nu apar.
    pe_grup = (
        df_valid.groupby('grup', observed=True)
        .agg(volum=('loan_amnt', 'sum'), rata=('loan_int_rate', 'mean'))
        .reset_index()
    )
    pe_grup['grup'] = pe_grup['grup'].astype(str)
    pe_grup['rata_noua'] = pe_grup['rata'] + delta
    pe_grup = pe_grup[pe_grup['rata_noua'] > 0]  # evităm rate noi <= 0
    pe_grup['volum_estimat'] = pe_grup['volum'] * (pe_grup['rata_noua'] / pe_grup['rata']) ** elast
    pe_grup['variatie'] = pe_grup['volum_estimat'] / pe_grup['volum'] - 1

    # Tipurile de credit se sortează după volum; intervalele rămân în ordinea lor naturală
    # (ex. „Sub 30.000 $” înaintea lui „30.000 - 50.000 $”), cu „Neclasificat” la final
    if criteriu == "Tipul creditului":
        pe_grup = pe_grup.sort_values('volum', ascending=False)
    else:
        intervale = INTERVALE_VARSTA if criteriu == "Interval de vârstă" else INTERVALE_VENIT
        ordine = list(intervale.keys()) + ["Neclasificat"]
        pe_grup = pe_grup.sort_values('grup', key=lambda col: col.map(ordine.index))

    # Scenariul general este suma scenariilor de grup, pentru ca totalurile
    # din raport și din tabelul detaliat să se reconcilieze exact.
    volum_nou = float(pe_grup['volum_estimat'].sum())

    # Trend observat (pe fiecare punct procentual de dobândă) + prognoză
    df_valid['rata_rotunjita'] = df_valid['loan_int_rate'].round()
    istoric = (
        df_valid.groupby('rata_rotunjita')['loan_amnt']
        .sum()
        .reset_index()
        .rename(columns={'rata_rotunjita': 'Rata dobânzii (%)', 'loan_amnt': 'Cerere (volum $)'})
        .sort_values('Rata dobânzii (%)')
    )
    istoric = istoric[istoric['Rata dobânzii (%)'] > 0]

    prognoza = istoric.copy()
    prognoza['Rata nouă (%)'] = prognoza['Rata dobânzii (%)'] + delta
    prognoza = prognoza[prognoza['Rata nouă (%)'] > 0]
    prognoza['Cerere estimată ($)'] = (
        prognoza['Cerere (volum $)']
        * (prognoza['Rata nouă (%)'] / prognoza['Rata dobânzii (%)']) ** elast
    )

    return {
        "rata_medie": rata_medie,
        "rata_noua": rata_medie + delta,
        "volum_baza": volum_baza,
        "nr_baza": len(df_valid),
        "volum_nou": volum_nou,
        "diferenta": volum_nou - volum_baza,
        "variatie": (volum_nou - volum_baza) / volum_baza,
        "pe_grup": pe_grup,
        "istoric": istoric,
        "prognoza": prognoza,
    }

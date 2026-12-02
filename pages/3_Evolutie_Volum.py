import streamlit as st
import plotly.graph_objects as go

from module.data_loader import load_data
from module.filters import filtre_standard, aplica_filtre, opreste_daca_gol
from module.reporting.report_data import INDICATORI_VOLUM, GRANULARITATE, MIN_PERIOADE_TREND, calc_prognoza_volum

df = load_data()

st.title("3. Estimarea volumului de credite pentru perioada următoare")
st.markdown("Estimarea volumului de credite ce se vor acorda in perioada urmatoare, in functie de creditele deja acordate si de trendul estimat")

# Luna fiecărui credit, sub formă de text: "2021-01", "2021-02" ...
luna_credit = df['loan_date'].dt.to_period('M').astype(str)
luni = sorted(luna_credit.unique())

# --- FILTRE (primul filtru este perioada, în locul vârstei) ---
alegeri = filtre_standard(
    df, "c3",
    filtru_stanga_sus=lambda: st.select_slider(
        "Istoricul folosit", options=luni, value=(luni[0], luni[-1]), key="c3_period"
    ),
)
perioada = alegeri["extra"]

# --- SETĂRILE PROGNOZEI (2 rânduri a câte 2) ---
with st.container(border=True):
    st.markdown("**Setări prognoză**")

    p1, p2 = st.columns(2)
    with p1:
        indicator = st.selectbox("Ce estimăm:", list(INDICATORI_VOLUM.keys()), key="c3_indicator")
    with p2:
        granularitate = st.selectbox("Grupează pe:", list(GRANULARITATE.keys()), key="c3_gran")

    p3, p4 = st.columns(2)
    with p3:
        orizont = st.slider("Câte perioade estimăm:", 1, 12, 6, key="c3_orizont")
    with p4:
        tip_chart = st.selectbox(
            "Tipul de grafic:",
            ["Line Chart", "Bar Chart"],
            key="c3_chart",
        )

coloana, format_nr, sufix = INDICATORI_VOLUM[indicator]
cod_perioada, plural = GRANULARITATE[granularitate]

# --- APLICAREA FILTRELOR ---
df_f = aplica_filtre(df[luna_credit.between(perioada[0], perioada[1])], alegeri)
opreste_daca_gol(df_f, "Nu există credite care să corespundă filtrelor selectate.")

# --- ISTORIC, TREND ȘI PROGNOZĂ (calculul se face în stratul comun) ---
rezultat = calc_prognoza_volum(df_f, perioada, cod_perioada, coloana, orizont)

if rezultat is None:
    st.warning(f"Pentru a estima trendul sunt necesare cel puțin {MIN_PERIOADE_TREND} {plural} de istoric. Mărește perioada.")
    st.stop()

istoric = rezultat["istoric"]
prognoza = rezultat["prognoza"]
panta = rezultat["panta"]
media_istorica = rezultat["media_istorica"]
estimare_urmatoare = rezultat["estimare_urmatoare"]
total_estimat = rezultat["total_estimat"]
diferenta = rezultat["diferenta_pct"]

# --- CIFRELE PRINCIPALE ---
col1, col2, col3 = st.columns(3)
col1.metric(f"Media istorică pe {granularitate.lower()}", f"{media_istorica:{format_nr}}{sufix}")
col2.metric(
    f"Estimare {prognoza['Eticheta'].iloc[0]}",
    f"{estimare_urmatoare:{format_nr}}{sufix}",
    f"{diferenta:+.1f}% față de medie",
)
col3.metric(f"Total estimat ({orizont} {plural})", f"{total_estimat:{format_nr}}{sufix}")

# Interpretarea trendului, în cuvinte
directie = {
    "constant": "aproximativ **constant**",
    "creștere": "**în creștere**",
    "scădere": "**în scădere**",
}[rezultat["directie"]]
st.caption(
    f"Trendul este {directie}: în medie {panta:+,.1f}{sufix} pe {granularitate.lower()}. "
    f"Zona colorată arată intervalul în care este probabil să se afle valoarea reală."
)

# --- GRAFICUL ---
fig = go.Figure()

# Zona de incertitudine (între Minim și Maxim)
fig.add_trace(go.Scatter(
    x=prognoza['Eticheta'], y=prognoza['Maxim'],
    mode='lines', line=dict(width=0), hoverinfo='skip', showlegend=False,
))
fig.add_trace(go.Scatter(
    x=prognoza['Eticheta'], y=prognoza['Minim'],
    mode='lines', line=dict(width=0), fill='tonexty',
    fillcolor='rgba(230, 126, 34, 0.15)', hoverinfo='skip', name='Interval probabil',
))

hover_istoric = "<b>%{x}</b><br>Real: %{y:" + format_nr + "}" + sufix + "<extra></extra>"
hover_prognoza = (
    "<b>%{x}</b><br>Estimare: %{y:" + format_nr + "}" + sufix
    + "<br>Interval probabil: %{customdata[0]:" + format_nr + "} – %{customdata[1]:" + format_nr + "}" + sufix
    + "<extra></extra>"
)

if tip_chart == "Line Chart":
    fig.add_trace(go.Scatter(
        x=istoric['Eticheta'], y=istoric[coloana], mode='lines+markers',
        name='Istoric (real)', line=dict(color='#1f4e79'), hovertemplate=hover_istoric,
    ))
    fig.add_trace(go.Scatter(
        x=prognoza['Eticheta'], y=prognoza['Estimare'], mode='lines+markers',
        name='Estimare', line=dict(color='#e67e22', dash='dash'),
        customdata=prognoza[['Minim', 'Maxim']].to_numpy(), hovertemplate=hover_prognoza,
    ))
else:
    fig.add_trace(go.Bar(
        x=istoric['Eticheta'], y=istoric[coloana],
        name='Istoric (real)', marker_color='#1f4e79', hovertemplate=hover_istoric,
    ))
    fig.add_trace(go.Bar(
        x=prognoza['Eticheta'], y=prognoza['Estimare'],
        name='Estimare', marker_color='#e67e22',
        customdata=prognoza[['Minim', 'Maxim']].to_numpy(), hovertemplate=hover_prognoza,
    ))

# Linia de trend peste istoric
fig.add_trace(go.Scatter(
    x=istoric['Eticheta'], y=istoric['Trend'], mode='lines',
    name='Trend', line=dict(color='gray', dash='dot'),
    hovertemplate="<b>%{x}</b><br>Trend: %{y:" + format_nr + "}" + sufix + "<extra></extra>",
))

toate_etichetele = list(istoric['Eticheta']) + list(prognoza['Eticheta'])
fig.update_xaxes(type='category', categoryorder='array', categoryarray=toate_etichetele, title=None)
fig.update_yaxes(title=indicator, rangemode='tozero')
fig.update_layout(
    height=420,
    margin=dict(l=0, r=0, t=30, b=0),
    hoverlabel=dict(font_size=14),
    legend=dict(orientation='h', y=1.1),
)
st.plotly_chart(fig)

# --- TABELUL CU ESTIMĂRI ---
with st.expander("Vezi valorile estimate"):
    tabel = prognoza[['Eticheta', 'Estimare', 'Minim', 'Maxim']].copy()
    tabel.columns = ['Perioada', f'Estimare {indicator}', 'Minim probabil', 'Maxim probabil']
    st.dataframe(tabel.round(0), hide_index=True)

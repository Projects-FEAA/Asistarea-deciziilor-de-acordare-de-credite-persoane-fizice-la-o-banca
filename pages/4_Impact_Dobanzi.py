import streamlit as st
import plotly.graph_objects as go

from module.data_loader import load_data
from module.filters import filtre_standard, aplica_filtre, opreste_daca_gol
from module.reporting.report_data import CRITERII_GRUPARE, calc_impact_dobanda

df = load_data()

st.title("4. Estimarea cererii în funcție de dobândă")
st.markdown("Estimarea cererii de credite în cazul reducerii/creșterii dobânzii")

# --- FILTRE ---
alegeri = filtre_standard(df, "c4")

# --- SETĂRILE PROGNOZEI (în chenar) ---
with st.container(border=True):
    st.markdown("**Setări prognoză**")
    st.caption("Model cu elasticitate constantă: `Volum nou = Volum actual × (Rata nouă / Rata medie) ^ ε`")

    p1, p2 = st.columns(2)
    with p1:
        delta = st.slider(
            "Modificarea dobânzii (puncte procentuale)",
            min_value=-5.0, max_value=5.0, value=1.0, step=0.5, key="c4_delta",
        )
    with p2:
        elast = st.slider(
            "Elasticitatea cererii (ipoteză)",
            min_value=-3.0, max_value=-0.1, value=-1.0, step=0.1, key="c4_elast",
        )

    p3, p4 = st.columns(2)
    with p3:
        criteriu = st.selectbox("Grupează graficul cu bare după:", CRITERII_GRUPARE, key="c4_group")

# --- APLICAREA FILTRELOR ---
# Eliminăm rândurile fără dobândă setată pentru acuratețea analizei matematice
df_valid = aplica_filtre(df.dropna(subset=['loan_int_rate']), alegeri).copy()
opreste_daca_gol(df_valid, "Nu există credite pentru filtrele selectate.")

# --- CALCULUL SIMULĂRII (în stratul comun) ---
impact = calc_impact_dobanda(df_valid, delta, elast, criteriu)
rata_medie = impact["rata_medie"]
volum_baza = impact["volum_baza"]
nr_baza = impact["nr_baza"]
volum_nou = impact["volum_nou"]
diferenta = impact["diferenta"]
pe_grup = impact["pe_grup"]
istoric = impact["istoric"]
prognoza_df = impact["prognoza"]

# --- CIFRELE PRINCIPALE ---
m1, m2, m3 = st.columns(3)
m1.metric("Rata medie actuală", f"{rata_medie:.2f}%")
m2.metric("Rata medie nouă", f"{rata_medie + delta:.2f}%", f"{delta:+.1f} pp")
m3.metric("Cerere estimată (volum $)", f"{volum_nou:,.0f}", f"{diferenta / volum_baza:+.1%}")

# Semnul dolarului se scapă (\\$), altfel Streamlit îl interpretează ca formulă matematică
st.caption(
    f"Bază: {nr_baza:,} credite, volum {volum_baza:,.0f} \\$. "
    f"Cu o modificare de {delta:+.1f} pp și elasticitate {elast}, "
    f"cererea totală ar ajunge la ~{volum_nou:,.0f} \\$ ({diferenta / volum_baza:+.1%})."
)

# --- GRAFICE una lângă alta ---
st.divider()
col_bare, col_linie = st.columns(2)

# Bare: volum curent vs. volum estimat, pe grupul ales
with col_bare:
    st.subheader("Volumul de credite: curent vs. estimat")
    fig_bare = go.Figure()
    fig_bare.add_trace(go.Bar(
        x=pe_grup['grup'],
        y=pe_grup['volum'],
        name='Volum curent',
        marker_color='#1f77b4',
        hovertemplate="%{x}<br>Volum curent: %{y:,.0f} $<extra></extra>",
    ))
    fig_bare.add_trace(go.Bar(
        x=pe_grup['grup'],
        y=pe_grup['volum_estimat'],
        name=f'Volum estimat (Δ={delta:+.1f} pp, ε={elast})',
        marker_color='rgba(255, 0, 0, 0.55)',
        customdata=pe_grup['variatie'],
        hovertemplate=(
            "%{x}<br>Volum estimat: %{y:,.0f} $"
            "<br>Variație: %{customdata:+.1%}<extra></extra>"
        ),
    ))
    fig_bare.update_layout(
        barmode='overlay',
        height=420,
        margin=dict(l=0, r=0, t=30, b=0),
        xaxis_title=criteriu,
        yaxis_title="Volum ($)",
        legend=dict(orientation='h', y=-0.3),
    )
    st.plotly_chart(fig_bare, use_container_width=True)

# Linii: cerere observată (plină) + prognoză (punctată)
with col_linie:
    st.subheader("Cererea observată și prognoza (linie punctată)")
    fig_prog = go.Figure()
    fig_prog.add_trace(go.Scatter(
        x=istoric['Rata dobânzii (%)'],
        y=istoric['Cerere (volum $)'],
        mode='lines+markers',
        name='Cerere observată',
        line=dict(color='#1f77b4', width=3),
        hovertemplate="Dobândă: %{x}%<br>Cerere actuală: %{y:,.0f} $<extra></extra>",
    ))
    fig_prog.add_trace(go.Scatter(
        x=prognoza_df['Rata dobânzii (%)'],
        y=prognoza_df['Cerere estimată ($)'],
        mode='lines+markers',
        name=f'Prognoză (Δ={delta:+.1f} pp, ε={elast})',
        line=dict(color='red', width=3, dash='dot'),
        customdata=prognoza_df['Rata nouă (%)'],
        hovertemplate=(
            "Dobândă actuală: %{x}%<br>"
            "Rata nouă: %{customdata}%<br>"
            "Cerere estimată: %{y:,.0f} $<extra></extra>"
        ),
    ))
    fig_prog.update_layout(
        height=420,
        margin=dict(l=0, r=0, t=30, b=0),
        xaxis_title="Rata dobânzii actuale (%)",
        yaxis_title="Cerere (volum $)",
        legend=dict(orientation='h', y=-0.3),
    )
    st.plotly_chart(fig_prog, use_container_width=True)

# --- TABELUL CU ESTIMĂRI ---
with st.expander("Vezi valorile estimate"):
    tabel = pe_grup[['grup', 'volum', 'rata', 'rata_noua', 'volum_estimat', 'variatie']].copy()
    tabel['variatie'] = tabel['variatie'] * 100
    tabel.columns = [
        criteriu, 'Volum curent ($)', 'Rata medie (%)',
        'Rata nouă (%)', 'Volum estimat ($)', 'Variație (%)',
    ]
    st.dataframe(
        tabel,
        hide_index=True,
        use_container_width=True,
        column_config={
            'Volum curent ($)': st.column_config.NumberColumn(format="localized"),
            'Volum estimat ($)': st.column_config.NumberColumn(format="localized"),
            'Rata medie (%)': st.column_config.NumberColumn(format="%.2f%%"),
            'Rata nouă (%)': st.column_config.NumberColumn(format="%.2f%%"),
            'Variație (%)': st.column_config.NumberColumn(format="%+.1f%%"),
        },
    )

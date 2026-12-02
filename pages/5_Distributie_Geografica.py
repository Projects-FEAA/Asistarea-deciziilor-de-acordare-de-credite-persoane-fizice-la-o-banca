import streamlit as st

from module.data_loader import load_data
from module.geographic.geographic_data import build_geographic_data
from module.geographic.maps import build_bubble_map, build_choropleth

st.title("5. Distribuția geografică a riscului de credit")
st.markdown(
    "Numărul de credite, volumul creditat și rata de neplată pentru cele 42 de unități județene."
)

geography = build_geographic_data(load_data())
if not geography["disponibil"]:
    st.error(geography["nota"])
    st.stop()

st.warning(
    "Datele de localizare sunt sintetice, generate pentru demonstrația proiectului. "
    "Nu reprezintă județele reale de domiciliu ale clienților și nici o statistică oficială "
    "a creditelor pe județe."
)
st.caption(geography["nota"])

df = geography["tabel"]
loans = int(df["loan_count"].sum())
bad = int(df["bad_payers"].sum())
rate = bad / loans if loans else 0
volume = float(df["total_volume"].sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Credite reprezentate", f"{loans:,}")
c2.metric("Rău-platnici", f"{bad:,}")
c3.metric("Rata agregată de neplată", f"{rate:.1%}")
c4.metric("Volum creditat", f"{volume:,.0f} $")

st.subheader("Hartă de intensitate – rata de neplată")
st.plotly_chart(build_choropleth(geography), use_container_width=True)
st.subheader("Cercuri proporționale – numărul de credite")
st.plotly_chart(build_bubble_map(geography), use_container_width=True)

display = df[
    ["county_name", "loan_count", "bad_payers", "default_rate", "total_volume",
     "resident_population_2026", "source", "period"]
].rename(columns={
    "county_name": "Județ",
    "loan_count": "Credite",
    "bad_payers": "Rău-platnici",
    "default_rate": "Rata de neplată",
    "total_volume": "Volum creditat ($)",
    "resident_population_2026": "Populație rezidentă 2026 (pondere)",
    "source": "Metoda alocării",
    "period": "Perioadă analizată",
})
st.dataframe(
    display,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Rata de neplată": st.column_config.NumberColumn(format="%.1f%%"),
        "Volum creditat ($)": st.column_config.NumberColumn(format="%.0f $"),
        "Populație rezidentă 2026 (pondere)": st.column_config.NumberColumn(format="%d"),
    },
)

import streamlit as st

from module.geographic.geographic_data import load_geographic_data
from module.geographic.maps import build_bubble_map, build_choropleth

st.title("5. Distribuția geografică a riscului de credit")
st.markdown("Reprezentarea geografică a volumului creditelor și a ratei de neplată.")

geography = load_geographic_data()
if not geography["disponibil"]:
    st.info("Componenta geografică nu este configurată încă.")
    st.warning(geography["nota"])
    st.markdown(
        """
        **Fișiere necesare:**
        - `data/credit_geography.csv` – indicatori agregați pe județe.
        - `data/romania_counties.geojson` – limitele geografice.

        Schema și regulile sunt documentate în `data/GEOGRAPHY_DATA.md`.
        Nu atribuiți arbitrar județe înregistrărilor și nu prezentați date demonstrative
        drept rezultate reale.
        """
    )
    st.stop()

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

display = df[["county_name", "loan_count", "bad_payers", "default_rate",
              "total_volume", "source", "period"]].rename(columns={
    "county_name": "Județ", "loan_count": "Credite", "bad_payers": "Rău-platnici",
    "default_rate": "Rata de neplată", "total_volume": "Volum creditat ($)",
    "source": "Sursă", "period": "Perioadă",
})
st.dataframe(display, use_container_width=True, hide_index=True,
             column_config={"Rata de neplată": st.column_config.NumberColumn(format="%.1f%%")})

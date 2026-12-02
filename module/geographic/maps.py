"""Hărți interactive pentru distribuția geografică a riscului de credit."""
import plotly.express as px


def build_choropleth(geography):
    if not geography or not geography.get("disponibil"):
        return None
    df = geography["tabel"]
    fig = px.choropleth(
        df, geojson=geography["geojson"], locations="county_code",
        featureidkey="properties.code", color="default_rate", hover_name="county_name",
        hover_data={"loan_count": ":,", "bad_payers": ":,", "total_volume": ":,.0f",
                    "default_rate": ":.1%"},
        color_continuous_scale=["#2E8B57", "#F2C94C", "#C0392B"],
        labels={"default_rate": "Rata de neplată"}, title="Rata de neplată pe județe",
    )
    fig.update_geos(fitbounds="locations", visible=False, showcountries=True)
    fig.update_layout(height=570, margin=dict(l=0, r=0, t=55, b=0),
                      coloraxis_colorbar=dict(tickformat=".0%"))
    return fig


def build_bubble_map(geography):
    if not geography or not geography.get("disponibil"):
        return None
    df = geography["tabel"]
    fig = px.scatter_geo(
        df, lat="latitude", lon="longitude", size="loan_count", color="default_rate",
        hover_name="county_name",
        hover_data={"loan_count": ":,", "bad_payers": ":,", "total_volume": ":,.0f",
                    "default_rate": ":.1%", "latitude": False, "longitude": False},
        color_continuous_scale=["#2E8B57", "#F2C94C", "#C0392B"],
        labels={"loan_count": "Număr credite", "default_rate": "Rata de neplată"},
        title="Volumul creditelor pe județe – cercuri proporționale", scope="europe",
    )
    fig.update_geos(lonaxis_range=[19, 30], lataxis_range=[43, 49],
                    showcountries=True, showland=True, landcolor="#F1F3F5")
    fig.update_layout(height=570, margin=dict(l=0, r=0, t=55, b=0))
    return fig

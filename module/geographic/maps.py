"""Hărți interactive pentru distribuția sintetică a creditelor pe județe."""
import plotly.express as px


def build_choropleth(geography):
    if not geography or not geography.get("disponibil"):
        return None
    df = geography["tabel"]
    values = df["default_rate"].dropna()
    upper = float(values.max()) if not values.empty else 1.0
    fig = px.choropleth(
        df,
        geojson=geography["geojson"],
        locations="county_code",
        featureidkey="properties.code",
        color="default_rate",
        hover_name="county_name",
        hover_data={
            "county_code": True,
            "loan_count": ":,",
            "bad_payers": ":,",
            "total_volume": ":,.0f",
            "default_rate": ":.1%",
        },
        color_continuous_scale=["#2E8B57", "#F2C94C", "#C0392B"],
        range_color=(0, max(0.01, upper)),
        labels={
            "default_rate": "Rata de neplată",
            "loan_count": "Credite",
            "bad_payers": "Rău-platnici",
            "total_volume": "Volum creditat ($)",
        },
        title="Rata de neplată pe județe – distribuție sintetică",
    )
    fig.update_geos(fitbounds="locations", visible=False, showcountries=True)
    fig.update_layout(
        height=600,
        margin=dict(l=0, r=0, t=55, b=0),
        coloraxis_colorbar=dict(tickformat=".0%"),
    )
    return fig


def build_bubble_map(geography):
    if not geography or not geography.get("disponibil"):
        return None
    df = geography["tabel"]
    plotted = df[df["loan_count"] > 0].copy()
    fig = px.scatter_geo(
        plotted,
        lat="latitude",
        lon="longitude",
        size="loan_count",
        color="default_rate",
        hover_name="county_name",
        hover_data={
            "loan_count": ":,",
            "bad_payers": ":,",
            "total_volume": ":,.0f",
            "default_rate": ":.1%",
            "latitude": False,
            "longitude": False,
        },
        color_continuous_scale=["#2E8B57", "#F2C94C", "#C0392B"],
        labels={
            "loan_count": "Număr credite",
            "bad_payers": "Rău-platnici",
            "total_volume": "Volum creditat ($)",
            "default_rate": "Rata de neplată",
        },
        title="Numărul de credite pe județe – cercuri proporționale",
        scope="europe",
    )
    fig.update_geos(
        lonaxis_range=[19, 30],
        lataxis_range=[43, 49],
        showcountries=True,
        showland=True,
        landcolor="#F1F3F5",
    )
    fig.update_layout(height=600, margin=dict(l=0, r=0, t=55, b=0))
    return fig


def build_credit_share_choropleth(geography):
    """Hartă de intensitate: ponderea fiecărui județ în totalul creditelor filtrate."""
    if not geography or not geography.get("disponibil"):
        return None

    df = geography["tabel"]
    values = df["credit_share"].dropna()
    upper = float(values.max()) if not values.empty else 1.0

    fig = px.choropleth(
        df,
        geojson=geography["geojson"],
        locations="county_code",
        featureidkey="properties.code",
        color="credit_share",
        hover_name="county_name",
        hover_data={
            "county_code": True,
            "loan_count": ":,",
            "credit_share": ":.2%",
            "total_volume": ":,.0f",
        },
        color_continuous_scale=["#E8F1FA", "#5B9BD5", "#1F4E79"],
        range_color=(0, max(0.001, upper)),
        labels={
            "credit_share": "Pondere în totalul creditelor",
            "loan_count": "Credite",
            "total_volume": "Volum creditat ($)",
        },
        title="Ponderea fiecărui județ în totalul creditelor",
    )
    fig.update_geos(fitbounds="locations", visible=False, showcountries=True)
    fig.update_layout(
        height=600,
        margin=dict(l=0, r=0, t=55, b=0),
        coloraxis_colorbar=dict(tickformat=".1%"),
    )
    return fig

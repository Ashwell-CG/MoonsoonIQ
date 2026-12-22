"""A tile-free atlas drawn from the project's Maharashtra boundaries and IMD cells."""

from bisect import bisect_left
from datetime import date, timedelta
from html import escape
from math import cos, radians

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from shapely.geometry import shape

from dashboard.services.data_loader import load_daily_rainfall, load_geojson
from dashboard.utils.constants import REGIME_COLORS, REGIME_SHORT_NAMES
from dashboard.utils.chart_theme import FONT_FAMILY, INK, INK_2, INK_3


RAIN_KEY = {
    "No data": "#DDD5CC", "0": "#EDF0F2", ">0–5": "#CFE2F0",
    ">5–20": "#97C1E0", ">20–50": "#5394C8", ">50–100": "#1F5FA6",
    ">100": "#0B2C5C",
}
PAGE = "#FFFFFF"
MARK = "#D4380D"


@st.cache_data(max_entries=16, show_spinner=False)
def rainfall_on(day):
    rainfall = load_daily_rainfall()["rainfall_masked"].sel(time=day)
    return rainfall.transpose("lat", "lon").to_pandas()


def replay_day(control, year):
    first = date(year, 6, 1)
    offset = control.selectbox("Replay day", range(61), index=24,
                               format_func=lambda i: (first + timedelta(days=i)).strftime("%d %b"),
                               key="guide_day")
    return first + timedelta(days=offset)


def atlas_rows(rows, day):
    rows = rows.copy()
    grid = rainfall_on(day.isoformat())
    rows["rain"] = [grid.at[r.latitude, r.longitude] for r in rows.itertuples()]
    rows["amount"] = rows.rain.map(lambda value: "No data" if pd.isna(value) else f"{value:,.1f} mm")
    return rows


@st.cache_data(show_spinner=False)
def boundary_paths(filename):
    paths = []
    for feature in (load_geojson(filename) or {}).get("features", []):
        geometry = shape(feature["geometry"]).simplify(0.012, preserve_topology=True)
        polygons = geometry.geoms if geometry.geom_type == "MultiPolygon" else [geometry]
        for polygon in polygons:
            paths.append("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in polygon.exterior.coords) + " Z")
    return " ".join(paths)


def rain_color(mm):
    colors = list(RAIN_KEY.values())
    return colors[0] if pd.isna(mm) else colors[1 + bisect_left([0, 5, 20, 50, 100], mm)]


def atlas_figure(rows, selected_id, show_rain):
    fig = go.Figure()
    state = boundary_paths("maharashtra_state.geojson")
    if state:
        fig.add_shape(type="path", path=state, line_width=0, fillcolor="#F6F7F8", layer="below")
    colors = list(rows.rain.map(rain_color) if show_rain else rows.regime.map(REGIME_COLORS))
    palette = sorted(set(colors))
    grid = rows.assign(z=[palette.index(c) for c in colors]).pivot(index="latitude", columns="longitude", values="z")
    # Even 0.25° axes: a filtered selection can skip rows, which would stretch its neighbours.
    grid = grid.reindex(index=_axis(grid.index), columns=_axis(grid.columns))
    steps = [(i + j) / len(palette) for i in range(len(palette)) for j in (0, 1)]
    fig.add_trace(go.Heatmap(
        x=grid.columns, y=grid.index, z=grid.values, zmin=-0.5, zmax=len(palette) - 0.5,
        colorscale=[[s, palette[i // 2]] for i, s in enumerate(steps)],
        xgap=1, ygap=1, showscale=False, hoverinfo="skip",
    ))
    # Heatmaps cannot be clicked in Streamlit, so invisible markers carry hover and selection.
    fig.add_trace(go.Scatter(
        x=rows.longitude, y=rows.latitude, mode="markers",
        marker=dict(size=18, symbol="square", opacity=0),
        customdata=rows[["cell_id", "district", "amount", "regime"]].values.tolist(),
        hovertemplate="%{customdata[1]} · %{customdata[0]}<br>Daily rain: %{customdata[2]}<br>%{customdata[3]}<extra></extra>",
        selected=dict(marker=dict(opacity=0)), unselected=dict(marker=dict(opacity=0)),
    ))
    districts = boundary_paths("maharashtra_districts.geojson")
    if districts:
        fig.add_shape(type="path", path=districts, line=dict(color="rgba(20,33,43,.28)", width=0.7))
    if state:
        # Page-coloured mask with the state cut out trims the square cells to the border.
        fig.add_shape(type="path", path="M60,5 L95,5 L95,35 L60,35 Z " + state, fillrule="evenodd",
                      fillcolor=PAGE, line=dict(color=INK, width=1.2))
    cell = rows.loc[selected_id]
    for color, width in ((PAGE, 7), (MARK, 3)):  # white casing keeps the mark visible on laterite cells
        fig.add_shape(type="rect", x0=cell.longitude - .125, x1=cell.longitude + .125,
                      y0=cell.latitude - .125, y1=cell.latitude + .125, line=dict(color=color, width=width))

    def label(x, y, name, color, size):
        halo = ", ".join(f"{dx}px {dy}px 2px #fff" for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        fig.add_annotation(x=x, y=y, text=name, showarrow=False, captureevents=False,
                           font=dict(size=size, color=color, family=FONT_FAMILY, weight=500, shadow=halo))

    label(72.45, 17.4, "Arabian<br>Sea", INK_3, 13)
    for feature in (load_geojson("maharashtra_district_hq.geojson") or {}).get("features", []):
        name = feature["properties"]["DIST_HQ"]
        if name in {"Mumbai", "Pune", "Nagpur", "Nanded"}:
            x, y = feature["geometry"]["coordinates"][:2]
            label(x, y, name, INK, 13)
    axis = dict(showgrid=False, zeroline=False, showline=False, ticks="", tickfont=dict(color=INK_3, size=12), dtick=2)
    fig.update_layout(
        template="none", margin=dict(l=44, r=0, t=4, b=24),
        paper_bgcolor=PAGE, plot_bgcolor=PAGE, showlegend=False,
        clickmode="event+select", dragmode="pan", hovermode="closest",
        xaxis=dict(**axis, range=[71.9, 81.1], ticksuffix="°E", constrain="domain"),
        yaxis=dict(**axis, range=[15.4, 22.2], ticksuffix="°N", scaleanchor="x",
                   scaleratio=1 / cos(radians(19)), constrain="domain"),
        hoverlabel=dict(bgcolor=INK, bordercolor=INK, font=dict(color="#fff", size=13, family=FONT_FAMILY)),
    )
    return fig


def _axis(values):
    first, last = min(values), max(values)
    return [first + 0.25 * i for i in range(round((last - first) / 0.25) + 1)]


def render_atlas(rows, selected_id, day, *, place_key="guide_place", default_layer=0):
    st.html(f'<header class="atlas-title"><h2>Rainfall across Maharashtra</h2>'
            f'<small>{len(rows)} grid cells · {day:%d %B %Y}</small></header>')
    layer = st.radio("Map layer", ["Daily rainfall", "Onset regimes"], horizontal=True, index=default_layer,
                     key="guide_layer", label_visibility="collapsed")
    show_rain = layer == "Daily rainfall"
    if show_rain:
        items = "".join(f'<span><i style="background:{color}"></i>{name}</span>' for name, color in RAIN_KEY.items())
        st.html(f'<div class="atlas-key ramp"><b>mm in one day</b><div>{items}</div></div>')
    else:
        items = "".join(f'<span><i style="background:{color}"></i>{REGIME_SHORT_NAMES[name]}</span>'
                        for name, color in REGIME_COLORS.items())
        st.html(f'<div class="atlas-key"><b>Historical onset regime</b><div>{items}</div></div>')

    def sync_selection():
        points = st.session_state.guide_map.selection.points
        if points and points[-1].get("customdata"):
            cell = points[-1]["customdata"][0]
            if cell in rows.index:
                st.session_state[place_key] = cell
                st.session_state.selected_cell_id = cell

    st.plotly_chart(atlas_figure(rows, selected_id, show_rain), key="guide_map",
                    theme=None, height="stretch", on_select=sync_selection, selection_mode="points",
                    config={"displaylogo": False, "scrollZoom": False,
                            "modeBarButtonsToRemove": ["toImage", "select2d", "lasso2d"]})


def season_strip(series, year, day, onset, place):
    """One stripe per day, 15 May to 15 October, in the same rain steps as the map."""
    start, end = date(year, 5, 15), date(year, 10, 15)
    season = series.loc[start.isoformat():end.isoformat()]
    at = lambda d: ((d - start).days + 0.5) / len(season) * 100
    stripes = "".join(
        f'<i style="background:{rain_color(mm)}" title="{d:%d %b}: {"no data" if pd.isna(mm) else f"{mm:,.1f} mm"}"></i>'
        for d, mm in season.items())
    months = "".join(f'<span style="left:{at(date(year, m, 1)):.2f}%">{date(year, m, 1):%b}</span>' for m in range(6, 11))
    marks = f'<b class="day" style="left:{at(day):.2f}%"></b>'
    onset_text = f"Onset {onset:%d %b}" if onset else "No confirmed onset"
    swatch = '<i class="onset"></i>' if onset else ""
    if onset:
        marks += f'<b class="onset" style="left:{at(onset):.2f}%"></b>'
    return (f'<figure class="season"><figcaption><strong>{escape(place)}, {year} season</strong>'
            f'<span class="season-key">{swatch}{onset_text}'
            f'<i class="day"></i>Map day {day:%d %b}</span></figcaption>'
            f'<div class="season-track" role="img" aria-label="Daily rainfall 15 May to 15 October. {onset_text}. Map day {day:%d %b}.">'
            f'<div class="season-days">{stripes}</div>{marks}</div><div class="season-months">{months}</div></figure>')

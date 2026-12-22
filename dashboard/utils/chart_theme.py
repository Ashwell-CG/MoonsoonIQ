"""Shared Plotly styling for consistent dashboard analytics.

A registered ``miq`` template carries axis, grid, legend and title defaults so
every chart looks the same while callers remain free to override per-axis
settings (template values merge; they do not clash with explicit kwargs).
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

FONT_FAMILY = "Archivo, system-ui, sans-serif"

# Chart palette (kept in step with the tokens in field_guide.css).
INK = "#14212B"
INK_2 = "#465560"
INK_3 = "#5F6E79"
CHART_PRIMARY = "#1F5FA6"
CHART_PRIMARY_SOFT = "#A9CBE5"
CHART_WARNING = "#C08A1E"
CHART_DANGER = "#B3361E"

_AXIS = dict(
    gridcolor="#E8ECEF",
    linecolor="#B9C3CA",
    zerolinecolor="#B9C3CA",
    tickfont=dict(size=12, color=INK_3),
    title=dict(font=dict(size=12, color=INK_3)),
    automargin=True,
)

pio.templates["miq"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT_FAMILY, color=INK_2, size=12),
        title=dict(font=dict(size=15, color=INK, family=FONT_FAMILY), x=0, xref="container", xanchor="left",
                   subtitle=dict(font=dict(size=13, color=INK_3))),
        colorway=[CHART_PRIMARY, CHART_WARNING, CHART_DANGER],
        xaxis=dict(**_AXIS, showgrid=False),
        yaxis=_AXIS,
        bargap=0.25,
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0),
        margin=dict(l=8, r=8, t=64, b=40),
        hoverlabel=dict(bgcolor=INK, bordercolor=INK, font=dict(color="#FFFFFF", size=13, family=FONT_FAMILY)),
    )
)

PLOTLY_LAYOUT = {
    "template": "plotly_white+miq",
    "paper_bgcolor": "rgba(255, 255, 255, 0)",
    "plot_bgcolor": "rgba(255, 255, 255, 0)",
    "font": {"family": FONT_FAMILY, "color": INK_2, "size": 12},
}


def render_chart(fig):
    fig.update_annotations(font_color=INK_2)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displayModeBar": False})

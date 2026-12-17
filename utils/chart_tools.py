"""Deterministic visualizations; no extra Groq calls and no generated Python execution."""
import pandas as pd
import plotly.express as px

PALETTE = ["#44CEBB", "#8CA7FF", "#F4BB70", "#B8A2FF", "#78CDEF", "#F38F9D"]

def chart_columns(df):
    numeric = list(df.select_dtypes(include="number").columns)
    categorical = [col for col in df.columns if col not in numeric]
    return categorical, numeric

def auto_chart(df):
    if df.empty or len(df) < 2:
        return None
    categorical, numeric = chart_columns(df)
    if categorical and numeric:
        x, y = categorical[0], numeric[0]
        values = df[x].dropna().astype(str)
        if not values.empty and values.str.match(r"^\d{4}-\d{2}(-\d{2})?(\s.*)?$").all():
            ordered = df.sort_values(x)
            fig = px.line(ordered, x=x, y=y, markers=True, color_discrete_sequence=PALETTE)
        else:
            fig = px.bar(df, x=x, y=y, color_discrete_sequence=PALETTE)
    elif len(numeric) >= 2:
        fig = px.scatter(df, x=numeric[0], y=numeric[1], color_discrete_sequence=PALETTE)
    else:
        return None
    return style_chart(fig)

def style_chart(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=20,r=20,t=22,b=25),
                      font=dict(color="#D9E4F0"), height=350)
    fig.update_xaxes(gridcolor="#26354B")
    fig.update_yaxes(gridcolor="#26354B")
    return fig

def build_chart(df, kind, x, y):
    if kind == "Bar":
        fig = px.bar(df, x=x, y=y, color_discrete_sequence=PALETTE)
    elif kind == "Line":
        fig = px.line(df.sort_values(x), x=x, y=y, markers=True, color_discrete_sequence=PALETTE)
    else:
        fig = px.scatter(df, x=x, y=y, color_discrete_sequence=PALETTE)
    return style_chart(fig)

def safe_csv(df):
    # Prevent formula injection when opening exported user-generated strings in Excel.
    def sanitize(value):
        return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
    copy = df.copy()
    for idx in range(len(copy.columns)):
        copy.isetitem(idx, copy.iloc[:, idx].map(sanitize))
    copy.columns = [sanitize(str(col)) for col in copy.columns]
    return copy.to_csv(index=False).encode("utf-8-sig")

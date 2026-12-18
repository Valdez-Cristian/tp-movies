import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import COLORES, SECUENCIAL, ficha, leer, leer_eda, mrz, nota, num, paises

CATS = {"Films": ("Películas", COLORES[0]), "TV": ("Series", COLORES[1])}
GLOBAL = {"Films (English)": COLORES[0], "Films (Non-English)": COLORES[2],
          "TV (English)": COLORES[1], "TV (Non-English)": COLORES[3]}
NOMBRE_GLOBAL = {"Films (English)": "Películas en inglés", "Films (Non-English)": "Películas en otros idiomas",
                 "TV (English)": "Series en inglés", "TV (Non-English)": "Series en otros idiomas"}

c = paises()
sem = leer_eda("netflix_semanas")
pa = leer_eda("netflix_paises").merge(c[["iso2", "iso3"]], on="iso2")
perm = leer_eda("netflix_permanencia")
pp = leer("passport")

mrz("D<ARG DATOS NETFLIX TOP 10", f"{sem.week.nunique()}SEMANAS<<{len(pa)}PAISES<<2021<2026")
st.title("Netflix Top 10")
st.html('<p class="lede">La base de todo el análisis: cada semana, en cada país, los 10 títulos más vistos en '
        'películas y los 10 en series.</p>')

with st.container(border=True):
    izq, der = st.columns([3, 2], gap="large")
    with izq:
        ficha({"Fuente": "netflix.com/tudum/top10", "Unidad": "país × semana × puesto (10 películas + 10 series)",
               "Período": f"{sem.week.min():%d/%m/%Y} a {sem.week.max():%d/%m/%Y}",
               "Países": f"{len(pa)} (se excluye Rusia: Netflix salió en marzo de 2022)",
               "Títulos-temporada distintos": num(len(pp), ",.0f")})
    with der:
        st.metric("Filas por país y semana", "20")
        rango = str(pa.semanas.max()) if pa.semanas.nunique() == 1 else f"{pa.semanas.min()} a {pa.semanas.max()}"
        st.metric("Semanas por país", rango, help="Semanas con datos en cada país.")

# --- variedad semanal ---
st.header("Cuántos títulos distintos entran por semana")
fig = go.Figure()
for cat, (nom, color) in CATS.items():
    d = sem[sem.category == cat]
    fig.add_trace(go.Scatter(x=d.week, y=d.titulos, name=nom, mode="lines", line=dict(color=color, width=2),
                             hovertemplate=nom + ": %{y} títulos<extra></extra>"))
fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), hovermode="x unified",
                  yaxis=dict(title="Títulos distintos entre los 93 países", rangemode="tozero"), xaxis_title=None,
                  legend=dict(orientation="h", y=1.1, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota(f"Con 93 países y 10 puestos podría haber hasta 930 títulos por semana; hay entre "
     f"{sem.titulos.min()} y {sem.titulos.max()}. Muchos títulos se repiten entre países, y eso es lo que "
     "permite medir parecidos.")

# --- qué tan local es cada país ---
st.header("Qué tan local es el Top 10 de cada país")
fig = px.choropleth(pa, locations="iso3", color="pct_exclusivos", hover_name="name",
                    color_continuous_scale=SECUENCIAL, range_color=[0, pa.pct_exclusivos.max()],
                    hover_data={"iso3": False, "pct_exclusivos": ":.1%", "titulos": True},
                    labels={"pct_exclusivos": "Títulos exclusivos", "titulos": "Títulos distintos"})
fig.update_geos(projection_type="natural earth", showframe=False, showcoastlines=False, showland=True,
                landcolor="#DCE3DC", showcountries=True, countrycolor="#F3F5F1", bgcolor="rgba(0,0,0,0)",
                lataxis_range=[-50, 75])
fig.update_traces(marker_line_color="#F3F5F1", marker_line_width=0.6)
fig.update_layout(separators=",.", height=430, margin=dict(l=0, r=0, t=0, b=0),
                  coloraxis_colorbar=dict(title=None, tickformat=".0%", thickness=12, len=0.6))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
top = pa.nlargest(5, "pct_exclusivos")
nota("Proporción de los títulos de cada país que no entraron al Top 10 de ningún otro. Los más locales: "
     + ", ".join(f"{n} ({num(p, '.0%')})" for n, p in zip(top.name, top.pct_exclusivos)) + ".")

# --- alcance y permanencia ---
izq, der = st.columns(2, gap="large")
with izq:
    st.subheader("A cuántos países llega un título")
    # una sola serie: apilar sobre escala log deforma las partes
    cnt = pp.groupby("n_paises").size()
    fig = go.Figure(go.Bar(x=cnt.index, y=cnt.values, marker_color=COLORES[0],
                           hovertemplate="%{x} países: %{y} títulos<extra></extra>"))
    fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), bargap=0.1,
                      yaxis=dict(type="log", dtick=1, title="Títulos (escala log)"), xaxis_title="Países")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    nota(f"Mediana: {num(pp.n_paises.median(), '.0f')} países. "
         f"{num((pp.n_paises == 1).mean(), '.0%')} de los títulos entra en un solo país, y "
         f"{num((pp.n_paises == len(pa)).sum(), ',.0f')} en los {len(pa)}.")
with der:
    st.subheader("Cuántas semanas se queda")
    p2 = perm.assign(semanas=perm.semanas.clip(upper=20)).groupby(["category", "semanas"]).n.sum().reset_index()
    fig = go.Figure()
    for cat, (nom, color) in CATS.items():
        d = p2[p2.category == cat]
        fig.add_trace(go.Bar(x=d.semanas, y=d.n, name=nom, marker_color=color,
                             hovertemplate=nom + "<br>%{x} semanas: %{y} entradas<extra></extra>"))
    fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), barmode="group",
                      bargap=0.2, bargroupgap=0.05, yaxis_title="Título en un país",
                      xaxis=dict(title="Semanas en el Top 10 del país (20 = 20 o más)", dtick=2),
                      legend=dict(orientation="h", y=1.12, x=0, title=None))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    una = perm.query("semanas == 1").n.sum() / perm.n.sum()
    nota(f"{num(una, '.0%')} de las veces un título dura una sola semana en el Top 10 de un país.")

# --- Top 10 global ---
st.header("El Top 10 global")
nota("Lista aparte, con horas vistas, en cuatro rankings: películas y series, en inglés y en otros idiomas "
     "(en el gráfico, promedio móvil de 8 semanas). "
     "Solo se usa para describir cada título (horas, mejor puesto); los bloques salen del Top 10 por país.")
gs = leer_eda("global_semanas")
fig = go.Figure()
for cat, color in GLOBAL.items():
    # promedio móvil de 8 semanas: las series semanales se cruzan tanto que no se leen
    d = gs[gs.category == cat].assign(horas=lambda x: x.horas.rolling(8, min_periods=4).mean())
    fig.add_trace(go.Scatter(x=d.week, y=d.horas / 1e6, name=NOMBRE_GLOBAL[cat], mode="lines",
                             line=dict(color=color, width=2),
                             hovertemplate=NOMBRE_GLOBAL[cat] + ": %{y:.0f} M h<extra></extra>"))
fig.update_layout(separators=",.", height=340, margin=dict(l=0, r=10, t=10, b=0), hovermode="x unified",
                  yaxis=dict(title="Horas vistas (millones)", rangemode="tozero"), xaxis_title=None,
                  legend=dict(orientation="h", y=1.12, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

gt = leer_eda("global_top").assign(Lista=lambda d: d.category.map(NOMBRE_GLOBAL), horas=lambda d: d.horas / 1e6)
st.dataframe(gt[["titulo", "Lista", "horas", "semanas"]], hide_index=True, width="stretch", column_config={
    "titulo": "Título", "semanas": st.column_config.NumberColumn("Semanas en el Top 10 global"),
    "horas": st.column_config.ProgressColumn("Horas vistas (millones)", min_value=0,
                                             max_value=float(gt.horas.max()), format="%.0f")})
nota("Los 20 títulos con más horas sumadas mientras estuvieron en el Top 10 global.")

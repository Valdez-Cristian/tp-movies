import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import COLORES, RAW, ficha, leer, mrz, nota, num, paises, presencia, sellos

VIAJA = 6  # umbral por defecto de "viaja" (pipeline/passport.py)
c = paises()
pp = leer("passport")
# nombres cortos de countries.parquet primero; los de ISO ("United Kingdom of Great Britain...") solo de respaldo
iso_nombre = pd.read_csv(RAW / "iso_regions.csv", keep_default_na=False).set_index("alpha-2").name.to_dict()
iso_nombre.update(c.set_index("iso2").name)


def titulo(t: str) -> str:
    show, temporada = t.split(" | ", 1)
    return show if temporada == "N/A" else temporada


mrz("P<ARG PASAPORTE DE UN TITULO", f"{len(pp)}TITULOS<<UMBRAL<{VIAJA}<BLOQUES")
st.title("El pasaporte de un título")
st.html('<p class="lede">Cada título junta un sello por bloque de gusto donde entró al Top 10. '
        f'La mayoría se queda en uno solo; los que juntan {VIAJA} o más de 8 son los que viajan.</p>')

# --- buscador ---
orden = pp.sort_values(["n_paises", "vistas_ventana"], ascending=False)
t = st.selectbox("Buscá un título o temporada", orden.t, format_func=titulo,
                 help="Ordenados por cantidad de países donde entraron al Top 10.")
r = pp.set_index("t").loc[t]
pres = presencia()
llego = c.set_index("iso2").loc[lambda d: d.index.isin(pres.loc[pres.t == t, "iso2"])]

with st.container(border=True):
    izq, der = st.columns([2, 3], gap="large")
    with izq:
        st.subheader(titulo(t))
        tipo = "Película" if r.kind == "Films" else "Serie"
        origen = iso_nombre.get(r.origin_country, "sin dato") if pd.notna(r.origin_country) else "sin dato"
        filas = {"Tipo": tipo, "Origen": origen,
                 "Idioma": r.original_language if pd.notna(r.original_language) else "sin dato",
                 "Géneros": r.genres.replace(",", ", ") if pd.notna(r.genres) else "sin dato",
                 "Nota IMDb": num(r.rating, ".1f") if pd.notna(r.rating) else "sin dato",
                 "Primera semana en un Top 10": r.first_week.strftime("%d/%m/%Y"),
                 "Disponible en todo el mundo": {True: "Sí", False: "No"}.get(r.es_global, "sin dato")}
        ficha(filas)
    with der:
        a, b, v = st.columns(3)
        a.metric("Bloques", f"{r.n_bloques} de 8")
        b.metric("Países", f"{r.n_paises} de {len(c)}")
        v.metric("Vistas", f"{num(r.vistas_ventana / 1e6, '.1f')} M" if pd.notna(r.vistas_ventana) else "sin dato",
                 help="Semestre de entrada al Top 10 y el siguiente, según los reportes \"What We Watched\".")
        st.html(sellos(set(llego.bloque_gusto_nombre), detalle=False))
        if pd.notna(r.prob_viaja):
            nota(f"El modelo, sin ver cómo le fue, le daba <b>{num(r.prob_viaja, '.0%')}</b> de chances de llegar a "
                 f"{VIAJA}+ bloques (predicción fuera de muestra, solo para estrenos 2025–26).")

with st.expander(f"Los {len(llego)} países donde entró al Top 10"):
    for nom, g in llego.groupby("bloque_gusto_nombre"):
        st.markdown(f"**{nom}:** {', '.join(sorted(g.name))}")

# --- quién viaja ---
st.header("Quién viaja")
pp["viaja"] = pp.n_bloques >= VIAJA
o = (pp.dropna(subset=["origin_country"]).groupby("origin_country")
     .agg(n=("t", "size"), tasa=("viaja", "mean")).query("n >= 100").sort_values("tasa"))
o["País"] = o.index.map(lambda x: iso_nombre.get(x, x))
fig = go.Figure(go.Bar(x=o.tasa, y=o.País, orientation="h", marker_color=COLORES[0], customdata=o.n,
                       hovertemplate="%{y}<br>%{x:.0%} llega a " + str(VIAJA) + "+ bloques"
                                     "<br>%{customdata} títulos<extra></extra>"))
fig.update_layout(separators=",.", height=max(320, 24 * len(o)), margin=dict(l=0, r=10, t=10, b=0), bargap=0.3,
                  xaxis=dict(tickformat=".0%", title=f"Títulos que llegan a {VIAJA}+ bloques"), yaxis_title=None)
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota("Orígenes con al menos 100 títulos. Lo estadounidense y británico es lo que más cruza; Corea es el primer "
     "origen no anglófono. Lo japonés, indio y del sudeste asiático casi no sale de su bloque.")

st.header("Viajar y ser visto van juntos")
vw = pp.dropna(subset=["vistas_ventana"]).groupby("n_bloques").vistas_ventana.agg(["median", "size"])
fig = go.Figure(go.Bar(x=vw.index, y=vw["median"] / 1e6, marker_color=COLORES[0], customdata=vw["size"],
                       hovertemplate="%{x} bloques<br>Mediana %{y:.1f} M vistas<br>%{customdata} títulos<extra></extra>"))
fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), bargap=0.35,
                  xaxis=dict(title="Bloques alcanzados", dtick=1), yaxis_title="Mediana de vistas (millones)")
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota(f"{num(vw['size'].sum(), ',.0f')} títulos con vistas en los reportes de Netflix: la mediana pasa de "
     f"{num(vw['median'].iloc[0] / 1e6, '.1f')} M con {vw.index[0]} bloque a {num(vw['median'].iloc[-1] / 1e6, '.0f')} M "
     f"con {vw.index[-1]}.")

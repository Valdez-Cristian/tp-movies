import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import COLORES, RAW, ficha, leer, leer_eda, mrz, nota, num, paises

KIND = {"Films": ("Películas", COLORES[0]), "TV": ("Series", COLORES[1])}
iso_nombre = pd.read_csv(RAW / "iso_regions.csv", keep_default_na=False).set_index("alpha-2").name.to_dict()
iso_nombre.update(paises().set_index("iso2").name)  # nombres cortos primero


def barras(s: pd.Series, titulo_x: str, fmt: str = ",.0f", alto: int = 360, log: bool = False) -> None:
    """Barras horizontales de una sola serie, de mayor a menor."""
    s = s.sort_values()
    fig = go.Figure(go.Bar(x=s.values, y=s.index, orientation="h", marker_color=COLORES[0],
                           hovertemplate="%{y}: %{x:" + fmt + "}<extra></extra>"))
    fig.update_layout(separators=",.", height=alto, margin=dict(l=0, r=10, t=10, b=0), bargap=0.3,
                      xaxis=dict(title=titulo_x, type="log" if log else "linear"), yaxis_title=None)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


nt = leer("netflix_titles")
tm = leer("tmdb")
pp = leer("passport")

mrz("D<ARG DATOS IMDB TMDB", f"{len(nt)}TITULOS<<CRUCE<POR<NOMBRE")
st.title("IMDb y TMDB")
st.html('<p class="lede">El Top 10 solo trae el nombre del título. IMDb le agrega género, año y nota; TMDB, '
        'el país de origen, el idioma, si es original de Netflix y la sinopsis.</p>')

# --- IMDb ---
st.header("IMDb")
izq, der = st.columns([2, 3], gap="large")
with izq:
    ficha({"Fuente": "datasets.imdbws.com", "Archivos": "title.basics y title.ratings",
           "Uso": "géneros, año, nota, votos y la clave tconst para consultar TMDB",
           "Licencia": "uso personal y no comercial"})
    st.markdown("**El cruce con Netflix** es por nombre normalizado (sin acentos, mayúsculas ni puntuación), "
                "eligiendo el título más votado del tipo correcto.")
    for k, (nom, _) in KIND.items():
        d = nt[nt.kind == k]
        st.metric(f"{nom} con IMDb", num(d.tconst.notna().mean(), ".1%"), help=f"{num(len(d), ',.0f')} títulos")
with der:
    tipos = leer_eda("imdb_tipos").set_index("tipo").titulos
    barras(tipos, "Títulos en IMDb (escala log)", log=True, alto=340)
    nota(f"{num(tipos.sum(), ',.0f')} títulos en IMDb, la mayoría episodios sueltos. El cruce busca solo entre "
         "películas y series.")

izq, der = st.columns(2, gap="large")
with izq:
    st.subheader("Nota de IMDb")
    fig = go.Figure()
    for k, (nom, color) in KIND.items():
        fig.add_trace(go.Histogram(x=nt.loc[nt.kind == k, "rating"], name=nom, marker_color=color,
                                   xbins=dict(start=1, end=10, size=0.25),
                                   hovertemplate=nom + "<br>Nota %{x}: %{y} títulos<extra></extra>"))
    fig.update_layout(separators=",.", height=300, margin=dict(l=0, r=10, t=10, b=0), barmode="group", bargap=0.1,
                      xaxis_title="Nota", yaxis_title="Títulos", legend=dict(orientation="h", y=1.12, x=0, title=None))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    nota(f"Mediana {num(nt.rating.median(), '.1f')}. Votos por título: mediana "
         f"{num(nt.votes.median(), ',.0f')}, máximo {num(nt.votes.max(), ',.0f')}.")
with der:
    st.subheader("Año de estreno")
    y = nt.year.dropna()
    fig = go.Figure(go.Histogram(x=y[y >= 1980], xbins=dict(size=1), marker_color=COLORES[0],
                                 hovertemplate="%{x}: %{y} títulos<extra></extra>"))
    fig.update_layout(separators=",.", height=300, margin=dict(l=0, r=10, t=10, b=0), bargap=0.1,
                      xaxis_title="Año (desde 1980)", yaxis_title="Títulos")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    nota(f"Mediana {num(y.median(), '.0f')}; la mitad central va de {num(y.quantile(.25), '.0f')} a "
         f"{num(y.quantile(.75), '.0f')}. El más viejo es de {num(y.min(), '.0f')}: el Top 10 también levanta clásicos.")

st.subheader("Géneros")
gen = nt.genres.dropna().str.split(",").explode().value_counts()
barras(gen.head(15), "Títulos (un título puede tener hasta 3 géneros)", alto=400)

# --- TMDB ---
st.header("TMDB")
series = tm[tm.media == "tv"]
izq, der = st.columns([2, 3], gap="large")
with izq:
    ficha({"Fuente": "api.themoviedb.org, consultado por tconst",
           "Títulos": f"{num(len(tm), ',.0f')} ({num((tm.media == 'movie').sum(), ',.0f')} películas, "
                      f"{num((tm.media == 'tv').sum(), ',.0f')} series)",
           "Con sinopsis": num(tm.overview.fillna("").str.len().gt(0).mean(), ".1%"),
           "Con keywords": num(tm.keywords.map(lambda k: k is not None and len(k) > 0).mean(), ".1%"),
           "Series originales de Netflix": f"{num(series.netflix_original.eq(True).sum(), ',.0f')} de "
                                           f"{num(len(series), ',.0f')}"})
    nota("En películas TMDB casi nunca lista a Netflix como productora: \"original\" solo se usa en series, que "
         "es lo que define los bloques de gusto.")
with der:
    tabs = st.tabs(["País de origen", "Idioma original"])
    with tabs[0]:
        o = tm.origin_country.value_counts().head(15)
        barras(o.rename(index=lambda x: iso_nombre.get(x, x)), "Títulos", alto=380)
    with tabs[1]:
        barras(tm.original_language.value_counts().head(15), "Títulos (código ISO 639-1)", alto=380)

# --- tabla final ---
st.header("La tabla del pasaporte")
nota("Todo se junta en un título (o temporada) por fila, con a cuántos países y bloques de gusto llegó. "
     "Es la tabla que usan las páginas de resultados.")
res = pp.groupby("kind").agg(
    titulos=("t", "size"), imdb=("tconst", lambda s: s.notna().mean()),
    origen=("origin_country", lambda s: s.notna().mean()), global_=("es_global", lambda s: s.notna().mean()),
    vistas=("vistas_ventana", lambda s: s.notna().mean()), paises=("n_paises", "median"),
    viaja=("n_bloques", lambda s: (s >= 6).mean())).rename(index=lambda k: KIND[k][0])
st.dataframe(res, width="stretch", column_config={
    "_index": "Tipo", "titulos": st.column_config.NumberColumn("Títulos", format="localized"),
    "imdb": st.column_config.NumberColumn("Con IMDb", format="percent"),
    "origen": st.column_config.NumberColumn("Con origen", format="percent"),
    "global_": st.column_config.NumberColumn("Con disponibilidad", format="percent"),
    "vistas": st.column_config.NumberColumn("Con vistas", format="percent"),
    "paises": st.column_config.NumberColumn("Países (mediana)", format="%d"),
    "viaja": st.column_config.NumberColumn("Llega a 6+ bloques", format="percent")})

fig = go.Figure()
cnt = pp.groupby(["kind", "n_bloques"]).size().rename("n").reset_index()
for k, (nom, color) in KIND.items():
    d = cnt[cnt.kind == k]
    fig.add_trace(go.Bar(x=d.n_bloques, y=d.n, name=nom, marker_color=color,
                         hovertemplate=nom + "<br>%{x} bloques: %{y} títulos<extra></extra>"))
fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), barmode="group", bargap=0.25,
                  bargroupgap=0.05, xaxis=dict(title="Bloques de gusto alcanzados", dtick=1), yaxis_title="Títulos",
                  legend=dict(orientation="h", y=1.12, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota("La mayoría se queda en un solo bloque. Llegar a 6 o más de los 8 es el umbral por defecto de \"viaja\".")

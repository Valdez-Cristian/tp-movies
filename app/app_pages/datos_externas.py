import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import COLORES, RAW, SECUENCIAL, ficha, leer, leer_eda, mrz, nota, num, paises

HOFSTEDE = {"pdi": "Distancia al poder", "idv": "Individualismo", "mas": "Masculinidad",
            "uai": "Evitación de la incertidumbre", "ltowvs": "Orientación a largo plazo", "ivr": "Indulgencia"}

c = paises()
e = leer_eda("engagement")
pr = leer("pairs")

mrz("D<ARG DATOS VISTAS Y FUENTES", f"{e.semestre.nunique()}REPORTES<<CEPII<HOFSTEDE<BM<ONU")
st.title("Vistas y fuentes externas")
st.html('<p class="lede">Los reportes semestrales de Netflix agregan cuánto se vio cada título. CEPII, Hofstede, '
        'el Banco Mundial y la ONU describen a cada par de países para explicar por qué se parecen.</p>')

# --- What We Watched ---
st.header("Reportes \"What We Watched\"")
izq, der = st.columns([1, 1], gap="large")
with izq:
    ficha({"Fuente": "reportes semestrales de Netflix", "Período": f"{e.semestre.min()} a {e.semestre.max()}",
           "Filas": num(len(e), ",.0f"), "Qué trae": "horas vistas, duración, vistas y si está disponible en "
                                                     "todo el mundo", "Corte": "solo títulos con más de 50 mil vistas"})
with der:
    nota("Vistas = horas ÷ duración. El reporte 2023H1 no trae duración: se toma la del mismo título en otro "
         "reporte, y el que no aparece en otro queda sin vistas. 2023H1 mezcla películas y series en una sola hoja.")
res = e.groupby("semestre").agg(filas=("horas", "size"), horas=("horas", lambda s: s.sum() / 1e9),
                                con_vistas=("vistas", lambda s: s.notna().mean()), es_global=("es_global", "mean"))
st.dataframe(res, width="stretch", column_config={
    "_index": "Semestre", "filas": st.column_config.NumberColumn("Títulos", format="localized"),
    "horas": st.column_config.NumberColumn("Horas (miles de millones)", format="%.1f"),
    "con_vistas": st.column_config.NumberColumn("Con vistas", format="percent"),
    "es_global": st.column_config.NumberColumn("Disponible en todo el mundo", format="percent")})

st.subheader("Pocos títulos concentran las vistas")
v = e.dropna(subset=["vistas"]).query("vistas > 0")
# histograma en log10 sobre eje lineal (las barras en eje log quedan como líneas); bins anchos porque los
# reportes redondean las vistas
fig = go.Figure()
for g, (nom, color) in {True: ("Disponible en todo el mundo", COLORES[0]),
                        False: ("Solo en algunos países", COLORES[1])}.items():
    fig.add_trace(go.Histogram(x=np.log10(v.loc[v.es_global == g, "vistas"]), name=nom, marker_color=color,
                               xbins=dict(size=0.2), hovertemplate=nom + "<br>%{y} títulos<extra></extra>"))
ticks = range(int(np.log10(v.vistas.min())), int(np.log10(v.vistas.max())) + 1)
fig.update_layout(separators=",.", height=330, margin=dict(l=0, r=10, t=10, b=0), barmode="group", bargap=0.1,
                  bargroupgap=0, xaxis=dict(title="Vistas en el semestre (escala log)", tickvals=list(ticks),
                                            ticktext=[num(10 ** t, ",.0f") for t in ticks]),
                  yaxis_title="Títulos × semestre", legend=dict(orientation="h", y=1.12, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
top1 = v.vistas.nlargest(int(len(v) * 0.01)).sum() / v.vistas.sum()
nota(f"Mediana de {num(v.vistas.median() / 1e3, ',.0f')} mil vistas por título y semestre. El 1 % más visto "
     f"junta el {num(top1, '.0%')} de todas las vistas. Lo disponible en todo el mundo se ve más: mediana "
     f"{num(v.loc[v.es_global, 'vistas'].median() / 1e6, '.1f')} M contra "
     f"{num(v.loc[~v.es_global, 'vistas'].median() / 1e6, '.2f')} M.")

# --- fuentes externas ---
st.header("Fuentes que describen a los países")
nota(f"Se usan para explicar la similitud entre los {num(len(pr), ',.0f')} pares que forman los {len(c)} países.")
t1, t2, t3, t4 = st.tabs(["CEPII: distancia e idioma", "Hofstede: cultura", "Banco Mundial: ingreso",
                          "ONU: migración y regiones"])

with t1:
    ficha({"Fuente": "CEPII GeoDist (2004)", "Pares en la base": "50.176",
           "Variables": "distancia ponderada por población, frontera, idioma oficial y hablado común, lazo colonial",
           "Ajuste": "Serbia y Rumania se mapean a sus códigos de 2004 (YUG, ROM)"})
    izq, der = st.columns(2, gap="large")
    with izq:
        km = np.exp(pr.log_distancia)
        fig = go.Figure(go.Histogram(x=km, nbinsx=40, marker_color=COLORES[0],
                                     hovertemplate="%{x} km: %{y} pares<extra></extra>"))
        fig.update_layout(separators=",.", height=300, margin=dict(l=0, r=10, t=10, b=0), bargap=0.1,
                          xaxis_title="Distancia entre países (km)", yaxis_title="Pares")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with der:
        binarias = {"Comparten idioma hablado": "idioma_hablado", "Comparten idioma oficial": "idioma_oficial",
                    "Tienen lazo colonial": "lazo_colonial", "Comparten frontera": "frontera"}
        b = pd.Series({k: pr[v].mean() for k, v in binarias.items()}).sort_values()
        fig = go.Figure(go.Bar(x=b.values, y=b.index, orientation="h", marker_color=COLORES[0],
                               text=[num(x, ".1%") for x in b.values], textposition="outside",
                               hovertemplate="%{y}: %{x:.1%} de los pares<extra></extra>"))
        fig.update_layout(separators=",.", height=300, margin=dict(l=0, r=10, t=10, b=0), bargap=0.4,
                          xaxis=dict(tickformat=".0%", title="Pares de países", range=[0, b.max() * 1.3]),
                          yaxis_title=None)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    nota("Frontera y lazo colonial son raros entre estos países: pocas observaciones para estimar su efecto.")

with t2:
    hof = pd.read_csv(RAW / "hofstede.csv", sep=";", na_values="#NULL!").dropna()
    h = c.merge(hof, left_on="hofstede", right_on="country")[["name", *HOFSTEDE]].set_index("name")
    ficha({"Fuente": "geerthofstede.com (2015)", "Dimensiones": "6, de 0 a 100",
           "Cobertura": f"{len(h)} de los {len(c)} países con las 6 dimensiones",
           "Distancia cultural": "distancia euclídea entre las dimensiones estandarizadas"})
    st.dataframe(h.rename(columns=HOFSTEDE).sort_index(), width="stretch", height=420, column_config={
        "_index": "País", **{n: st.column_config.ProgressColumn(n, min_value=0, max_value=100, format="%d")
                             for n in HOFSTEDE.values()}})
    faltan = sorted(set(c.name) - set(h.index))
    nota(f"Sin dato ({len(faltan)}): {', '.join(faltan)}. Por eso el modelo con Hofstede usa menos pares.")

with t3:
    ficha({"Fuente": "api.worldbank.org", "Variable": "PBI per cápita PPA 2023 (US$)",
           "Cobertura": f"{c.gdp_pc.notna().sum()} de {len(c)} países",
           "Faltan": ", ".join(sorted(c.loc[c.gdp_pc.isna(), "name"]))})
    fig = px.choropleth(c, locations="iso3", color="gdp_pc", hover_name="name", color_continuous_scale=SECUENCIAL,
                        hover_data={"iso3": False, "gdp_pc": ":,.0f"}, labels={"gdp_pc": "PBI per cápita PPA"})
    fig.update_geos(projection_type="natural earth", showframe=False, showcoastlines=False, showland=True,
                    landcolor="#DCE3DC", showcountries=True, countrycolor="#F3F5F1", bgcolor="rgba(0,0,0,0)",
                    lataxis_range=[-50, 75])
    fig.update_traces(marker_line_color="#F3F5F1", marker_line_width=0.6)
    fig.update_layout(separators=",.", height=400, margin=dict(l=0, r=0, t=0, b=0),
                      coloraxis_colorbar=dict(title=None, thickness=12, len=0.6))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    nota(f"Mediana US$ {num(c.gdp_pc.median(), ',.0f')}; va de {num(c.gdp_pc.min(), ',.0f')} a "
         f"{num(c.gdp_pc.max(), ',.0f')}. En el modelo entra como diferencia de ingreso entre los dos países.")

with t4:
    izq, der = st.columns(2, gap="large")
    with izq:
        ficha({"Migración": "ONU DESA 2024, stock de migrantes por origen y destino, sumado en los dos sentidos",
               "Regiones": "ONU (lukes/ISO-3166): región y subregión"})
        con = pr.log_migracion.gt(0).mean()
        nota(f"{num(con, '.0%')} de los pares tiene algún migrante registrado entre los dos países; el resto es "
             "cero. En el modelo entra en escala log.")
        mig = np.log10(np.expm1(pr.loc[pr.log_migracion > 0, "log_migracion"]))
        fig = go.Figure(go.Histogram(x=mig, marker_color=COLORES[0], xbins=dict(size=0.25),
                                     hovertemplate="%{y} pares<extra></extra>"))
        ticks = range(0, int(mig.max()) + 1)
        fig.update_layout(separators=",.", height=280, margin=dict(l=0, r=10, t=10, b=0), bargap=0.1,
                          xaxis=dict(title="Migrantes entre los dos países (escala log)", tickvals=list(ticks),
                                     ticktext=[num(10 ** t, ",.0f") for t in ticks]), yaxis_title="Pares")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with der:
        reg = c.region.replace("", "Sin región").fillna("Sin región").value_counts()
        fig = go.Figure(go.Bar(x=reg.values, y=reg.index, orientation="h", marker_color=COLORES[0],
                               text=reg.values, textposition="outside",
                               hovertemplate="%{y}: %{x} países<extra></extra>"))
        fig.update_layout(separators=",.", height=280, margin=dict(l=0, r=10, t=10, b=0), bargap=0.4,
                          xaxis=dict(title="Países", range=[0, reg.max() * 1.2]), yaxis=dict(title=None, autorange="reversed"))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        nota("Taiwán no tiene región en la lista de la ONU.")

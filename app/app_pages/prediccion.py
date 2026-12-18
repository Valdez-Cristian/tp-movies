import plotly.graph_objects as go
import streamlit as st

from common import COLORES, leer, mrz, nota, num

VIAJA = 6
ESCENARIOS = {"titulo_nuevo": "Todo lo que se sabe antes del estreno",
              "sin_disponibilidad": "Sin saber si sale en todo el mundo",
              "solo_origen_idioma": "Solo origen e idioma"}
TIPOS = {"peliculas": ("Películas", COLORES[0]), "series": ("Series", COLORES[1])}
GRUPOS = {"disponibilidad": "Disponible en todo el mundo", "generos": "Géneros", "origen": "País de origen",
          "bloque_origen": "Bloque de origen", "idioma": "Idioma"}

mrz("V<ARG VA A VIAJAR", "PREDICCION<PREVIA<AL<ESTRENO<<2025<2026")
st.title("¿Va a viajar?")
st.html('<p class="lede">Un modelo entrenado con estrenos hasta 2024 predice, con datos previos al estreno, si '
        f'un título va a llegar a {VIAJA} o más de los 8 bloques. Lo probamos con lo que se estrenó en 2025 y 2026.</p>')

esc = st.segmented_control("Qué sabe el modelo", list(ESCENARIOS), format_func=ESCENARIOS.get,
                           default="titulo_nuevo") or "titulo_nuevo"
pm = leer("passport_model").query("escenario == @esc")

cols = st.columns(2, gap="large")
for col, (sub, (nom, _)) in zip(cols, TIPOS.items()):
    r = pm.query("subconjunto == @sub and umbral == @VIAJA").iloc[0]
    with col, st.container(border=True):
        st.subheader(nom)
        st.markdown(f"Ordena bien un par viaja/no viaja el **{num(r.auc, '.0%')}** de las veces "
                    f"(AUC {num(r.auc)}, IC95 % {num(r.ic95_lo)}–{num(r.ic95_hi)}).  \n"
                    f"Del 10 % que marca, viajan **{num(r.precision_top10, '.0%')}**: {num(r.lift_top10, '.1f')} "
                    f"veces el promedio ({num(r.tasa_base, '.0%')}).")

st.header("Con cualquier umbral")
fig = go.Figure()
for sub, (nom, color) in TIPOS.items():
    d = pm.query("subconjunto == @sub").sort_values("umbral")
    fig.add_trace(go.Scatter(x=d.umbral, y=d.auc, name=nom, mode="lines+markers", line=dict(color=color, width=2),
                             marker=dict(size=8, line=dict(color="#F3F5F1", width=2)),
                             hovertemplate=nom + "<br>%{x}+ bloques<br>AUC %{y:.2f}<extra></extra>"))
fig.add_hline(y=0.5, line=dict(color="#A9B3AB", dash="dot", width=1), annotation_text="azar",
              annotation_position="bottom right")
fig.update_layout(separators=",.", height=340, margin=dict(l=0, r=10, t=10, b=0), yaxis=dict(range=[0.45, 1], title="AUC"),
                  xaxis=dict(title="Viaja si llega a N o más bloques", dtick=1),
                  legend=dict(orientation="h", y=1.1, x=0, title=None), hovermode="x unified")
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

st.header("Qué pesa en la predicción")
imp = leer("passport_importance").query("escenario == @esc and objetivo == 'bloques'")
orden = imp.groupby("grupo").importancia.mean().sort_values().index
fig = go.Figure()
for sub, (nom, color) in TIPOS.items():
    d = imp.query("subconjunto == @sub").set_index("grupo").reindex(orden)
    fig.add_trace(go.Bar(x=d.importancia, y=[GRUPOS.get(g, g) for g in d.index], name=nom, orientation="h",
                         marker_color=color, hovertemplate=nom + "<br>%{y}: %{x:.3f}<extra></extra>"))
fig.update_layout(separators=",.", height=320, margin=dict(l=0, r=10, t=10, b=0), barmode="group", bargap=0.3, bargroupgap=0.08,
                  xaxis_title="AUC que se pierde al mezclar la variable", yaxis_title=None,
                  legend=dict(orientation="h", y=1.12, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota("Estar disponible en todo el mundo es lo que más pesa, muy por encima del origen y el género. "
     "La nota de IMDb no suma en películas y en series apenas 0,01, y además se conoce después del estreno.")

st.header("También predice cuánto se va a ver")
pv = leer("passport_views").query("escenario == @esc").set_index("subconjunto")
cols = st.columns(2, gap="large")
for col, (sub, (nom, _)) in zip(cols, TIPOS.items()):
    r = pv.loc[sub]
    col.metric(f"{nom}: Spearman con las vistas", num(r.spearman),
               help=f"IC95 % {num(r.ic95_lo)}–{num(r.ic95_hi)}, R² {num(r.r2)}, "
                    f"{num(r.n_test, ',.0f')} títulos de prueba.")
nota("Mismas variables, ahora para ordenar los títulos por vistas (log) en los reportes \"What We Watched\".")

st.header("Qué historias viajan")
fam = leer("story_families").sort_values("tasa_viaje_train")
fam["Historia"] = fam.keywords_top.str.split(", ").str[:3].str.join(", ")
fig = go.Figure(go.Bar(x=fam.tasa_viaje_train, y=fam.Historia, orientation="h", marker_color=COLORES[0],
                       customdata=fam[["n_train", "ejemplos"]],
                       hovertemplate="%{y}<br>%{x:.0%} llega a " + str(VIAJA) + "+ bloques<br>%{customdata[0]} "
                                     "títulos<br>%{customdata[1]}<extra></extra>"))
fig.update_layout(separators=",.", height=760, margin=dict(l=0, r=10, t=10, b=0), bargap=0.3, yaxis_title=None,
                  xaxis=dict(tickformat=".0%", title=f"Títulos que llegan a {VIAJA}+ bloques (entrenamiento)"))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota("30 familias de historias, agrupando las sinopsis de TMDB por significado. Ciencia ficción, terror y espías "
     "viajan; comedia romántica, sitcom y drama médico se quedan en casa. Como variable del modelo no suma sobre "
     "el género: la historia ya está casi toda en el género.")

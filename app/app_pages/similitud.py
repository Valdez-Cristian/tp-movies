import plotly.graph_objects as go
import streamlit as st

from common import COLORES, leer, mrz, nota, num, paises

VARIABLES = {"dist_cultural": "Distancia cultural (Hofstede)", "log_distancia": "Distancia geográfica",
             "idioma_oficial": "Idioma oficial común", "idioma_hablado": "Idioma hablado común",
             "misma_subregion": "Misma subregión", "mismo_continente": "Mismo continente",
             "dif_ingreso": "Diferencia de ingreso", "frontera": "Frontera común",
             "lazo_colonial": "Pasado colonial", "log_migracion": "Migración entre ambos"}
GRIS = "#A9B3AB"

c = paises()
nombre = c.set_index("iso2").name
pr = leer("pairs")

mrz("V<ARG QUE UNE A DOS PAISES", "CULTURA<IDIOMA<DISTANCIA<<LICENCIA")
st.title("Qué une a dos países")
st.html('<p class="lede">Dos países se parecen si les entran los mismos títulos. Medimos cuánto explica cada '
        'factor esa similitud, y cuánto la tapa el catálogo que se licencia por territorio.</p>')

# --- qué explica la similitud ---
st.header("Lo que pesa")
con_h = st.toggle("Incluir distancia cultural de Hofstede", value=True,
                  help="Hofstede cubre 57 países con ingreso: el modelo baja de 3.741 a 1.596 pares.")
modelo = "con_hofstede" if con_h else "base"
m = leer("model").query("grupo == 'originales' and modelo == @modelo").copy()
m["Variable"] = m.variable.map(VARIABLES)
m["significativa"] = m.p_qap < 0.05
m = m.sort_values("aporte_unico")
fig = go.Figure(go.Bar(x=m.aporte_unico, y=m.Variable, orientation="h",
                       marker_color=[COLORES[0] if s else GRIS for s in m.significativa],
                       customdata=m[["p_qap", "r2_sola"]],
                       hovertemplate="%{y}<br>Aporte único %{x:.3f}<br>p QAP %{customdata[0]:.3f}"
                                     "<br>R² sola %{customdata[1]:.3f}<extra></extra>"))
fig.update_layout(separators=",.", height=380, margin=dict(l=0, r=10, t=10, b=0), bargap=0.35,
                  xaxis_title="Aporte único (R² que se pierde al sacarla)", yaxis_title=None)
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota(f"R² del modelo completo: {num(m.r2_total.iloc[0])} sobre {num(m.n_pares.iloc[0], ',.0f')} pares. En azul, las variables "
     "significativas (p QAP &lt; 0,05, permutando países); en gris, las que no aportan. Con el mismo catálogo para "
     "todos, la cultura pesa más que la geografía; migración, frontera y pasado colonial no suman.")

# --- un país y sus vecinos de gusto ---
st.header("Los vecinos de gusto de un país")
iso = st.selectbox("País", sorted(c.iso2, key=nombre.get), format_func=nombre.get,
                   index=sorted(c.iso2, key=nombre.get).index("AR"))
mios = pr[(pr.i == iso) | (pr.j == iso)].assign(otro=lambda d: d.i.where(d.j == iso, d.j))
top = mios.nlargest(12, "sim_originales").assign(País=lambda d: d.otro.map(nombre)).iloc[::-1]
fig = go.Figure()
for x0, x1, y in zip(top.sim_licenciadas, top.sim_originales, top.País):
    fig.add_shape(type="line", x0=x0, x1=x1, y0=y, y1=y, line=dict(color="#C8D2C9", width=2))
for colname, etiqueta, color in (("sim_originales", "Gusto (originales)", COLORES[0]),
                                 ("sim_licenciadas", "Catálogo (licenciadas)", COLORES[1])):
    fig.add_trace(go.Scatter(x=top[colname], y=top.País, mode="markers", name=etiqueta,
                             marker=dict(size=11, color=color, line=dict(color="#F3F5F1", width=2)),
                             hovertemplate="%{y}<br>" + etiqueta + " %{x:.2f}<extra></extra>"))
fig.update_layout(separators=",.", height=430, margin=dict(l=0, r=10, t=10, b=0), xaxis_title="Similitud (correlación de presencia)",
                  legend=dict(orientation="h", y=1.08, x=0, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
nota(f"Los 12 países más parecidos a {nombre[iso]} por gusto. La distancia entre los dos puntos es la brecha de "
     "licencia: cuánto se parecerían si tuvieran el mismo catálogo.")

# --- brecha de licencia ---
st.header("Dónde licenciar en bloque")
nota("Pares de países con gusto parecido y catálogo distinto: el mismo contenido podría venderse a los dos.")
br = pr.nlargest(15, "brecha_licencia").assign(Par=lambda d: d.i.map(nombre) + " y " + d.j.map(nombre))
st.dataframe(br[["Par", "sim_originales", "sim_licenciadas", "brecha_licencia"]], hide_index=True, width="stretch",
             column_config={
                 "sim_originales": st.column_config.NumberColumn("Similitud de gusto", format="%.2f"),
                 "sim_licenciadas": st.column_config.NumberColumn("Similitud de catálogo", format="%.2f"),
                 "brecha_licencia": st.column_config.ProgressColumn("Brecha", min_value=0,
                                                                    max_value=float(pr.brecha_licencia.max()),
                                                                    format="%.2f")})

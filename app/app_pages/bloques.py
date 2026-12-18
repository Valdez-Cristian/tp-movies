import plotly.express as px
import streamlit as st

from common import bloques, mrz, nota, paises, sellos

c = paises()
mrz("V<ARG BLOQUES DEL STREAMING", f"{len(c)}PAISES<<{c.bloque_gusto.nunique()}BLOQUES<<2021<2026")
st.title("Bloques de gusto")
st.html('<p class="lede">Agrupamos 93 países según qué series originales de Netflix les entran al Top 10. '
        'Los originales se estrenan en todo el mundo a la vez, así que miden gusto y no catálogo.</p>')

vista = st.segmented_control("Agrupar por", ["Gusto", "Mercado"], default="Gusto", key="vista",
                             help="Gusto: solo series originales de Netflix. Mercado: todos los títulos, "
                                  "incluido el contenido licenciado, que cambia según el país.")
col = "bloque_mercado" if vista == "Mercado" else "bloque_gusto"
b = bloques(col)

fig = px.choropleth(c, locations="iso3", color=f"{col}_nombre", hover_name="name",
                    color_discrete_map=dict(zip(b.nombre, b.color)),
                    category_orders={f"{col}_nombre": list(b.nombre)},
                    hover_data={"iso3": False, f"{col}_nombre": True, "estabilidad": ":.2f" if col == "bloque_gusto" else False},
                    labels={f"{col}_nombre": "Bloque", "estabilidad": "Estabilidad"})
fig.update_traces(marker_line_color="#F3F5F1", marker_line_width=0.6)
fig.update_geos(projection_type="natural earth", showframe=False, showcoastlines=False, showcountries=True, showland=True,
                countrycolor="#F3F5F1", landcolor="#DCE3DC", bgcolor="rgba(0,0,0,0)", lataxis_range=[-50, 75])
fig.update_layout(separators=",.", height=470, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=-0.02, title=None))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

if vista == "Mercado":
    nota("Con todos los títulos el mapa se reordena: Japón y Corea se funden con el sudeste asiático, Turquía pasa "
         "a Europa, Francia se va con sus territorios y los bálticos dejan la anglosfera. El licenciamiento por "
         "territorio separa audiencias que tienen gusto parecido.")
else:
    nota("Lo que no es obvio: Japón, Corea y Taiwán van aparte del sudeste asiático; la anglosfera se une a "
         "nórdicos, bálticos y Sudáfrica; y África, el Caribe y los territorios franceses forman un bloque propio, "
         "unido por el contenido sudafricano y nigeriano.")

st.header("Los ocho sellos")
if col == "bloque_gusto":
    nota("Estabilidad: en qué fracción de 100 submuestras de títulos el país queda con los mismos compañeros de bloque.")
st.html(sellos(col=col))

st.subheader("Países bisagra")
bis = c.nsmallest(6, "estabilidad")[["name", "bloque_gusto_nombre", "estabilidad"]]
st.dataframe(bis, hide_index=True, width="content", column_config={
    "name": "País", "bloque_gusto_nombre": "Bloque de gusto",
    "estabilidad": st.column_config.ProgressColumn("Estabilidad", min_value=0, max_value=1, format="%.2f")})
nota("Son los que menos se quedan en su bloque cuando cambia la muestra: están entre dos gustos.")

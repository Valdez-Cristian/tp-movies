import streamlit as st

from common import mrz, nota, paises

# (hipótesis, cómo se pone a prueba, por qué importa, página donde se responde)
HIPOTESIS = [
    ("Los países se agrupan en bloques de gusto estables, y esos bloques no son simplemente continentes o idiomas.",
     "Agrupamos los países (k-means) según qué series originales les entran al Top 10, elegimos la cantidad de "
     "bloques con silhouette y medimos la estabilidad de cada país en 100 submuestras de títulos.",
     "Un contenido producido para un país puede pensarse para todo su bloque.",
     "app_pages/bloques.py"),
    ("La cercanía cultural explica la similitud de gusto mejor que la distancia geográfica, y la migración, la "
     "frontera y el pasado colonial también acercan gustos.",
     "Regresión sobre todos los pares de países: similitud contra distancia, idioma, región, ingreso, migración, "
     "colonia y distancia cultural de Hofstede. Aporte único de cada variable y p-valores por permutación (QAP).",
     "Dice con qué criterio agrupar mercados cuando no hay datos de audiencia.",
     "app_pages/similitud.py"),
    ("El licenciamiento por territorio separa a países que tienen un gusto parecido.",
     "Comparamos los bloques de gusto (solo originales) con los de mercado (todos los títulos), y por cada par de "
     "países la similitud con originales contra la similitud con títulos licenciados.",
     "Si se confirma, hay pares de países donde conviene licenciar en bloque.",
     "app_pages/similitud.py"),
    ("Algunos orígenes cruzan bloques mucho más que otros.",
     "Para cada título contamos a cuántos de los 8 bloques llegó y comparamos la proporción que llega a 6 o más "
     "según el país de origen.",
     "Indica qué producciones extranjeras tienen público más allá de su región.",
     "app_pages/pasaporte.py"),
    ("Se puede anticipar antes del estreno si un título va a cruzar bloques.",
     "Un modelo entrenado con estrenos hasta 2024 y probado con los de 2025–26, solo con datos previos al estreno: "
     "origen, idioma, géneros, si es original y si está disponible en todo el mundo. Se mide con AUC y lift, "
     "con y sin la disponibilidad global.",
     "Permite priorizar promoción y doblaje antes de saber cómo le va.",
     "app_pages/prediccion.py"),
    ("Los títulos que cruzan más bloques también se ven más.",
     "Cruzamos los bloques alcanzados con las vistas de los reportes \"What We Watched\" (correlación de "
     "Spearman) y probamos si el mismo modelo ordena los títulos por vistas.",
     "Si alcance y volumen van juntos, predecir uno sirve para el otro.",
     "app_pages/pasaporte.py"),
    ("El tipo de historia define si un título viaja, más allá del género.",
     "Agrupamos las sinopsis de TMDB en 30 familias de historias (embeddings) y medimos cuánto suman al modelo "
     "por encima de los géneros de IMDb.",
     "Separa lo que viaja por la trama de lo que viaja por la etiqueta de género.",
     "app_pages/prediccion.py"),
]

c = paises()
mrz("P<ARG PASAPORTE CULTURAL", f"{len(c)}PAISES<<NETFLIX<TOP10<<2021<2026")
st.title("Pasaporte cultural")
st.html('<p class="lede">¿Qué países tienen el mismo gusto, por qué, y qué contenido cruza fronteras? '
        'Lo respondemos con el Top 10 semanal de Netflix en 93 países durante cinco años y medio.</p>')

st.header("La idea")
izq, der = st.columns(2, gap="large")
with izq:
    st.markdown("Cada semana Netflix publica los 10 títulos más vistos de cada país. **Dos países se parecen si "
                "les entran los mismos títulos.**  \n\nPero el Top 10 mezcla dos cosas: lo que la gente elige "
                "y lo que hay disponible, porque el catálogo licenciado cambia de un país a otro.")
with der:
    st.markdown("Las **series originales de Netflix** se estrenan en todo el mundo a la vez, con el mismo "
                "catálogo para todos. Si dos países coinciden en los originales, es gusto.  \n\nPor eso "
                "medimos el gusto con los originales y el mercado con todos los títulos; la diferencia entre "
                "ambos es el efecto del licenciamiento.")

st.header("Las hipótesis")
nota("Siete afirmaciones que la app pone a prueba. Cada una lleva a la página donde está la evidencia.")
for i, (h, como, importa, pagina) in enumerate(HIPOTESIS, 1):
    with st.container(border=True):
        num, cuerpo = st.columns([1, 11], gap="small")
        num.html(f'<span class="hip-num">H{i}</span>')
        with cuerpo:
            st.markdown(f"**{h}**")
            st.markdown(f"*Cómo la ponemos a prueba:* {como}  \n*Por qué importa:* {importa}")
            st.page_link(pagina, label="Ver la evidencia", icon=":material/arrow_forward:")

st.header("El recorrido")
st.markdown("1. **Datos:** qué trae cada base, cuánto cubre y cómo se cruzan entre sí.\n"
            "2. **Resultados:** bloques de gusto, qué los une, el pasaporte de cada título y la predicción.")
izq, der = st.columns(2)
izq.page_link("app_pages/datos_netflix.py", label="Empezar por los datos", icon=":material/database:")
der.page_link("app_pages/bloques.py", label="Ir directo a los bloques", icon=":material/public:")

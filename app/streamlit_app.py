"""Pasaporte cultural: los bloques del streaming. Correr con `uv run streamlit run app/streamlit_app.py`."""
import streamlit as st

st.set_page_config(page_title="Pasaporte cultural", page_icon=":material/travel_explore:", layout="wide")

st.html("""<style>
/* franja MRZ: el único gesto tipográfico fuerte; el resto queda sobrio */
.mrz { font-family: "Martian Mono", monospace; font-size: clamp(.62rem, 1.45vw, 1.05rem); letter-spacing: .14em;
       line-height: 1.7; color: #172340; background: repeating-linear-gradient(135deg, #E4EAE3 0 2px, #EDF1EC 2px 7px);
       border-top: 2px solid #172340; border-bottom: 2px solid #172340; padding: .55rem .9rem; margin: 0 0 .4rem;
       overflow-x: auto; white-space: nowrap; }
.nota { color: #4A5670; font-size: .92rem; max-width: 70ch; margin: .1rem 0 .6rem; }
.lede { font-size: 1.18rem; line-height: 1.55; max-width: 62ch; margin: 0 0 1rem; }

/* sellos de visa, uno por bloque: tinta del bloque en el borde, texto siempre en tinta de texto */
.sellos { align-items: start; display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 1.1rem 1rem; margin: .6rem 0 1rem; }
.sellos.compactos { grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: .8rem; }
.sello { border: 3px double var(--tinta); outline: 1px solid var(--tinta); outline-offset: 3px; border-radius: 10px;
         padding: .7rem .8rem .6rem; transform: rotate(var(--giro)); display: flex; flex-direction: column; gap: .3rem;
         background: color-mix(in srgb, var(--tinta) 7%, transparent); }
.sello-nombre { font-weight: 800; font-size: 1.02rem; line-height: 1.2; color: #172340; }
.sello-nombre::before { content: ""; display: inline-block; width: .7em; height: .7em; border-radius: 50%;
                        background: var(--tinta); margin-right: .4em; vertical-align: .02em; }
.sello-paises { font-size: .84rem; line-height: 1.4; color: #2B3756; }
.sello-dato { font-size: .78rem; color: #4A5670; }
.sello.sin-tinta { border-color: #C8D2C9; outline-color: #C8D2C9; background: transparent; transform: none; opacity: .75; }
.sello.sin-tinta .sello-nombre { color: #6B7489; font-weight: 600; }
.sello.sin-tinta .sello-nombre::before { background: transparent; box-shadow: inset 0 0 0 2px #A9B3AB; }
/* número de hipótesis: referencia que se usa en todo el informe (H1…H7) */
.hip-num { font-weight: 800; font-size: 1.9rem; line-height: 1; color: #7A1F3D; }
/* ficha del pasaporte: pares dato/valor */
.ficha { padding: 0; margin-left: 0 !important; display: grid; grid-template-columns: max-content 1fr; gap: .35rem 1rem; margin: .2rem 0 0; font-size: .95rem; }
.ficha dt { color: #4A5670; } .ficha dd { margin: 0; font-weight: 600; }
@media (prefers-reduced-motion: no-preference) {
  .sello:not(.sin-tinta) { animation: estampar .38s cubic-bezier(.3, 1.6, .5, 1) both; }
  .sello:nth-child(2) { animation-delay: .05s } .sello:nth-child(3) { animation-delay: .1s }
  .sello:nth-child(4) { animation-delay: .15s } .sello:nth-child(5) { animation-delay: .2s }
  .sello:nth-child(6) { animation-delay: .25s } .sello:nth-child(7) { animation-delay: .3s }
  .sello:nth-child(8) { animation-delay: .35s }
}
@keyframes estampar { from { opacity: 0; transform: scale(1.35) rotate(var(--giro)); } }
</style>""")

pg = st.navigation({
    "Introducción": [
        st.Page("app_pages/hipotesis.py", title="Preguntas e hipótesis", icon=":material/help:", default=True)],
    "Datos": [
        st.Page("app_pages/datos_netflix.py", title="Netflix Top 10", icon=":material/leaderboard:"),
        st.Page("app_pages/datos_titulos.py", title="IMDb y TMDB", icon=":material/movie:"),
        st.Page("app_pages/datos_externas.py", title="Vistas y fuentes externas", icon=":material/database:")],
    "Resultados": [
        st.Page("app_pages/bloques.py", title="Bloques de gusto", icon=":material/public:"),
        st.Page("app_pages/similitud.py", title="Qué los une", icon=":material/compare_arrows:"),
        st.Page("app_pages/pasaporte.py", title="Pasaporte de un título", icon=":material/approval:"),
        st.Page("app_pages/prediccion.py", title="¿Va a viajar?", icon=":material/flight_takeoff:")],
})
with st.sidebar:
    st.caption("Netflix Top 10 semanal de 93 países, julio 2021 a diciembre 2026, cruzado con IMDb, TMDB, "
               "CEPII, Hofstede, Banco Mundial y ONU.")
pg.run()

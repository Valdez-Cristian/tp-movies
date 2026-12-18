"""Datos y piezas compartidas por las páginas: carga cacheada, nombres y colores de bloques, sellos."""
from html import escape
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
OUT, RAW = ROOT / "data" / "processed", ROOT / "data" / "raw"

# paleta categórica validada (ver .streamlit/config.toml); el slot sigue a la entidad, no al rango
COLORES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
# k-means renumera los bloques en cada corrida: se nombran por un país ancla (iso2, nombre, slot de color)
ANCLAS = {
    "bloque_gusto": [("JP", "Asia oriental", 0), ("MX", "Latinoamérica", 1), ("DE", "Europa continental", 2),
                     ("TH", "Sudeste asiático", 3), ("NG", "África y Caribe", 4), ("US", "Anglosfera y nórdicos", 5),
                     ("IN", "Asia del Sur", 6), ("SA", "Medio Oriente y norte de África", 7)],
    "bloque_mercado": [("JP", "Asia oriental y sudeste", 0), ("MX", "Latinoamérica", 1),
                       ("DE", "Europa continental", 2), ("FR", "Francia y ultramar", 3),
                       ("NG", "África anglófona y Caribe", 4), ("US", "Anglosfera y nórdicos", 5),
                       ("IN", "Asia del Sur", 6), ("SA", "Medio Oriente y norte de África", 7)],
}


@st.cache_data
def leer(nombre: str) -> pd.DataFrame:
    return pd.read_parquet(OUT / f"{nombre}.parquet")


# rampa secuencial azul de la paleta validada (claro → oscuro)
SECUENCIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def leer_eda(nombre: str) -> pd.DataFrame:
    """Resumen de pipeline/eda.py; si falta, la página explica cómo generarlo en vez de romperse."""
    if not (OUT / "eda" / f"{nombre}.parquet").exists():
        st.error("Faltan los resúmenes del EDA. Generalos con `uv run python pipeline/eda.py` y recargá la página.")
        st.stop()
    return leer(f"eda/{nombre}")


def ficha(filas: dict) -> None:
    """Pares dato/valor, como la ficha de un pasaporte."""
    st.html('<dl class="ficha">' + "".join(f"<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>"
                                           for k, v in filas.items()) + "</dl>")


@st.cache_data
def paises() -> pd.DataFrame:
    """countries.parquet con nombre y color de bloque para gusto y mercado."""
    c = leer("countries").set_index("iso2")
    for col, anclas in ANCLAS.items():
        nombres = {c.at[iso, col]: (n, COLORES[s]) for iso, n, s in anclas}
        # si una corrida nueva junta dos anclas en un bloque, mejor fallar que pintar mal
        assert len(nombres) == c[col].nunique() == len(anclas), f"anclas de {col} no separan los bloques"
        c[f"{col}_nombre"] = c[col].map(lambda b: nombres[b][0])
        c[f"{col}_color"] = c[col].map(lambda b: nombres[b][1])
    return c.reset_index()


def bloques(col: str = "bloque_gusto") -> pd.DataFrame:
    """Un bloque por fila, en el orden de las anclas: nombre, color, países, estabilidad."""
    c = paises()
    orden = [n for _, n, _ in ANCLAS[col]]
    b = c.groupby(f"{col}_nombre").agg(color=(f"{col}_color", "first"), n=("iso2", "size"),
                                       estabilidad=("estabilidad", "mean"),
                                       paises=("name", lambda s: ", ".join(sorted(s))))
    return b.loc[orden].rename_axis("nombre").reset_index()


@st.cache_data
def presencia() -> pd.DataFrame:
    """(título-temporada, país) de cada entrada al Top 10; mismo armado de clave que blocks.py."""
    return duckdb.sql(f"""
        SELECT DISTINCT show_title || ' | ' || season_title AS t, country_iso2 AS iso2
        FROM read_csv('{RAW / 'netflix_countries.tsv'}', delim='\t', header=true)""").df()


def sellos(alcanzados: set[str] | None = None, col: str = "bloque_gusto", detalle: bool = True) -> str:
    """HTML de los sellos de visa de cada bloque; si se pasa `alcanzados`, los otros quedan sin tinta."""
    html = []
    for i, r in bloques(col).iterrows():
        sin_tinta = alcanzados is not None and r.nombre not in alcanzados
        extra = (f'<span class="sello-paises">{escape(r.paises)}</span>'
                 f'<span class="sello-dato">{r.n} países'
                 # la estabilidad se midió solo para los bloques de gusto
                 + (f', estabilidad {num(r.estabilidad)}' if col == "bloque_gusto" else "")
                 + '</span>') if detalle else ""
        html.append(f'<div class="sello{" sin-tinta" if sin_tinta else ""}" style="--tinta:{r.color};--giro:{(i % 3 - 1) * 1.6}deg">'
                    f'<span class="sello-nombre">{escape(r.nombre)}</span>{extra}</div>')
    return f'<div class="sellos{" compactos" if not detalle else ""}">{"".join(html)}</div>'


def mrz(*lineas: str) -> None:
    """Franja legible por máquina, como la de un pasaporte: el titular de cada página."""
    filas = "".join(f"<div>{escape(l.upper().replace(' ', '<')[:44].ljust(44, '<'))}</div>" for l in lineas)
    st.html(f'<div class="mrz" aria-hidden="true">{filas}</div>')


def num(x: float, fmt: str = ".2f") -> str:
    """Número con separadores en castellano: 1.596 y 0,46."""
    return format(x, fmt).replace(",", "_").replace(".", ",").replace("_", ".")


def nota(texto: str) -> None:
    st.html(f'<p class="nota">{texto}</p>')

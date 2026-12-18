# Pasaporte cultural: los bloques del streaming

¿Qué países tienen el mismo gusto, por qué, y qué contenido cruza fronteras?
Cruza el Netflix Top 10 semanal de 93 países (2021–2026) con IMDb, TMDB y fuentes externas
(CEPII, Hofstede, regiones ONU, Banco Mundial, migración ONU) y los reportes "What We Watched" de Netflix.

- **Bloques de gusto:** países agrupados (k-means, 8 bloques, con estabilidad por submuestreo) según qué series originales de Netflix les entran al Top 10.
  Los originales están en todo el mundo a la vez, así que miden gusto y no catálogo.
- **Bloques de mercado:** lo mismo con todos los títulos; la diferencia con los de gusto es el efecto del licenciamiento.
- **Qué explica la similitud:** modelo de pares de países (distancia, cultura, idioma, región, ingreso, migración),
  con aporte único de cada variable y p-valores por permutación (QAP).
- **Brecha de licencia:** pares con gusto parecido pero catálogo distinto.
- **Mapa de historias:** sinopsis de TMDB agrupadas en familias (embeddings); se usan en el pasaporte para ver qué
  historias viajan y en un índice de huecos de catálogo (alta demanda, baja oferta) que no validó (ver `idea.md`).
- **Pasaporte:** a cuántos países y bloques llega cada título, y un modelo que predice si un título va a cruzar
  N+ bloques con datos previos al estreno, por separado para películas y series y para cada umbral de 2 a 8
  (validación temporal: entrena hasta 2024, prueba 2025–26).
  Con las vistas de los reportes de Netflix, el mismo modelo predice además el volumen (log de vistas).

## Cómo correrlo

```bash
uv sync
uv run python pipeline/download.py   # Netflix, IMDb y fuentes externas (~300 MB)
uv run python pipeline/match.py      # cruce Netflix ↔ IMDb
echo 'TMDB_API_KEY=tu_key' > .env
uv run python pipeline/tmdb.py       # TMDB: origen, idioma, si es original (reanudable)
uv run python pipeline/blocks.py     # bloques, modelo y pasaporte (~40 s)
uv run python pipeline/passport.py   # ¿qué títulos cruzan bloques? (~3 min; la 1ª vez ~8)
uv run python pipeline/stories.py    # mapa de historias: huecos de catálogo (TMDB por título, reanudable)
uv run python pipeline/eda.py        # resúmenes del EDA para la app (~1 min)
```

Para explorar los datos y resultados en una app (necesita `data/processed/`, incluido `eda/`, y `data/raw/`):

```bash
uv run streamlit run app/streamlit_app.py
uv run --with pytest pytest app/tests   # prueba de humo de cada página
```

Resultados detallados, con todas las tablas y un EDA de cada fuente: [`RESULTADOS.md`](RESULTADOS.md).

Salidas en `data/processed/`: `countries`, `pairs`, `model`, `passport`, `k_choice`, `passport_model`, `passport_importance`, `passport_views`, `story_families` (parquet).
`stories.py` escribe en `data/processed/stories/` (CSV y figuras). Para medir la precisión del cruce, completá
la columna `correcto` (S/N) de `auditoria_cruce.csv` y volvé a correrlo.

## Limitaciones

- Rusia queda afuera: Netflix salió en marzo 2022.
- "Original de Netflix" solo se detecta en series (network en TMDB). Para películas y series se usa además
  "disponible en todo el mundo" de los reportes "What We Watched" (desde 2023; cubre ~83% de los títulos).
- El cruce Netflix ↔ IMDb es por nombre (87%).
- Hofstede cubre 59 de los 93 países; el PBI falta en Taiwán y territorios franceses.
- Datos de IMDb: uso personal/no comercial.
- `stories.py` solo usa películas y cruza con TMDB por título (sin IMDb): 79% de los cruces son de calidad "media"
  (título exacto, año de cine anterior al de Netflix) y hay 582 tmdb_id con más de un título en el mismo semestre.
  Falta la auditoría manual (`auditoria_cruce.csv`). El reporte 2023H1 no trae duración: se toma la de otros
  reportes y se pierden 3.413 registros sin duración conocida.
- Vistas del pasaporte: suma del semestre en que el título entra al Top 10 y el siguiente (solo títulos que entran
  entre 2023H1 y 2025H2); se cruzan por título normalizado (86–87%). Para 2023H1 se usa la duración de otro reporte.
- Los reportes agrupan en "Other" los títulos con menos de 50 mil vistas: la oferta de cada familia está subestimada.
- La primera corrida de `passport.py` calcula los embeddings de las sinopsis en CPU (~5 min); después usa el caché.

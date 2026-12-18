"""Paso 2: une los títulos del Netflix Top 10 con IMDb.

Salida: data/processed/netflix_titles.parquet, con métricas por título del Top 10, el tconst
de IMDb (clave para consultar TMDB), géneros, nota, votos y año.
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"


def imdb(name: str) -> str:
    # IMDb usa \N como nulo y no escapa comillas: quote='' evita que una comilla rompa filas
    return (f"read_csv('{RAW / name}.tsv.gz', delim='\t', quote='', escape='', "
            f"nullstr='\\N', header=true, all_varchar=true)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order=false")
    # títulos comparables: sin acentos, mayúsculas ni puntuación ("Guillermo del Toro’s" = "...Toro's")
    con.execute("CREATE MACRO norm(s) AS regexp_replace(lower(strip_accents(s)), '[^a-z0-9]', '', 'g')")

    con.execute(f"""
    CREATE TABLE basics AS
    SELECT tconst, titleType, primaryTitle, originalTitle,
           TRY_CAST(startYear AS INT) AS year, TRY_CAST(runtimeMinutes AS INT) AS runtime, genres
    FROM {imdb('title.basics')}
    WHERE titleType IN ('movie', 'tvMovie', 'tvSeries', 'tvMiniSeries', 'tvSpecial')
    """)
    con.execute(f"""
    CREATE TABLE titles AS
    SELECT b.*, CAST(r.averageRating AS DOUBLE) AS rating, CAST(r.numVotes AS INT) AS votes,
           CASE WHEN titleType IN ('tvSeries', 'tvMiniSeries') THEN 'TV' ELSE 'Films' END AS kind
    FROM basics b JOIN {imdb('title.ratings')} r USING (tconst)
    """)

    # Métricas Netflix por título. Global trae horas/vistas; países trae el alcance.
    nf_global = f"read_csv('{RAW / 'netflix_global.tsv'}', delim='\t', header=true)"
    nf_countries = f"read_csv('{RAW / 'netflix_countries.tsv'}', delim='\t', header=true)"
    con.execute(f"""
    CREATE TABLE nf AS
    WITH g AS (
        SELECT show_title, split_part(category, ' ', 1) AS kind,
               bool_or(category LIKE '%Non-English%') AS non_english,
               min(week) AS first_week, count(DISTINCT week) AS global_weeks,
               sum(weekly_hours_viewed) AS hours_viewed, min(weekly_rank) AS best_global_rank
        FROM {nf_global} GROUP BY ALL
    ), c AS (
        SELECT show_title, category AS kind, count(DISTINCT country_iso2) AS countries,
               count(*) AS country_weeks, min(week) AS first_week_c
        FROM {nf_countries} GROUP BY ALL
    )
    SELECT show_title, kind, coalesce(g.non_english, false) AS non_english,
           least(g.first_week, c.first_week_c) AS first_week,
           coalesce(g.global_weeks, 0) AS global_weeks, coalesce(g.hours_viewed, 0) AS hours_viewed,
           g.best_global_rank, coalesce(c.countries, 0) AS countries,
           coalesce(c.country_weeks, 0) AS country_weeks
    FROM g FULL JOIN c USING (show_title, kind)
    """)

    # shortcut: cruce por título normalizado y tipo, eligiendo el más votado
    # con año <= primera semana en el Top 10. Falla con títulos traducidos; si la tasa de
    # cruce no alcanza, sumar title.akas.
    con.execute("""
    CREATE TABLE nf_matched AS
    WITH names AS (  -- una fila por nombre normalizado: permite un join por igualdad (rápido)
        SELECT DISTINCT tconst, kind, year, votes, norm(name) AS key
        FROM titles, unnest([primaryTitle, originalTitle]) AS u(name)
    ), cand AS (
        SELECT n.*, t.tconst, row_number() OVER (
            PARTITION BY n.show_title, n.kind ORDER BY t.votes DESC) AS rk
        FROM nf n JOIN names t
          ON n.kind = t.kind AND norm(n.show_title) = t.key
         AND (t.year IS NULL OR t.year <= year(n.first_week))
    )
    SELECT n.*, c.tconst, t.genres, t.rating, t.votes, t.year FROM nf n
    LEFT JOIN (SELECT * FROM cand WHERE rk = 1) c USING (show_title, kind)
    LEFT JOIN titles t ON t.tconst = c.tconst
    """)
    con.execute(f"COPY nf_matched TO '{OUT / 'netflix_titles.parquet'}'")
    total, matched = con.execute(
        "SELECT count(*), count(tconst) FROM nf_matched").fetchone()
    print(f"Netflix: {matched}/{total} títulos cruzados con IMDb ({matched / total:.0%})")


if __name__ == "__main__":
    main()

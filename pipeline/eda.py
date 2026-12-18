"""Paso 7: resúmenes del EDA para la app (lee los crudos pesados una sola vez).

Salidas en data/processed/eda:
  netflix_semanas.parquet   por semana y categoría: títulos distintos y países con datos
  netflix_paises.parquet    por país: semanas, títulos distintos y % de títulos que solo entraron ahí
  netflix_permanencia.parquet  semanas que pasa un título en el Top 10 de un país (conteo por semanas)
  global_semanas.parquet    Top 10 global: horas vistas por semana y lista (películas/series, inglés/no inglés)
  global_top.parquet        los 20 títulos con más horas en el Top 10 global
  imdb_tipos.parquet        títulos de IMDb por tipo
  engagement.parquet        reportes "What We Watched": una fila por título y semestre (horas, vistas, global)
"""
import duckdb

from passport import OUT, RAW, engagement

EDA = OUT / "eda"


def main() -> None:
    EDA.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.sql(f"CREATE VIEW top AS SELECT * FROM read_csv('{RAW / 'netflix_countries.tsv'}', delim='\t', header=true) "
            "WHERE country_iso2 <> 'RU'")  # igual que blocks.py: Netflix salió de Rusia en 2022
    con.sql(f"CREATE VIEW glb AS SELECT * FROM read_csv('{RAW / 'netflix_global.tsv'}', delim='\t', header=true)")
    sal = {
        "netflix_semanas": """SELECT week, category, count(DISTINCT show_title || ' | ' || season_title) AS titulos,
                                     count(DISTINCT country_iso2) AS paises FROM top GROUP BY ALL ORDER BY week""",
        # pct_exclusivos: de los títulos distintos del país, cuántos no entraron al Top 10 de ningún otro
        "netflix_paises": """WITH t AS (SELECT show_title || ' | ' || season_title AS t, count(DISTINCT country_iso2) AS n
                                        FROM top GROUP BY 1),
                                  p AS (SELECT DISTINCT country_iso2, country_name, week,
                                               show_title || ' | ' || season_title AS t FROM top)
                             SELECT country_iso2 AS iso2, any_value(country_name) AS name,
                                    count(DISTINCT week) AS semanas, count(DISTINCT p.t) AS titulos,
                                    count(DISTINCT p.t) FILTER (WHERE t.n = 1) / count(DISTINCT p.t) AS pct_exclusivos
                             FROM p JOIN t USING (t) GROUP BY 1""",
        "netflix_permanencia": """SELECT category, semanas, count(*) AS n FROM (
                                      SELECT category, country_iso2, show_title, season_title, count(*) AS semanas
                                      FROM top GROUP BY ALL) GROUP BY ALL ORDER BY ALL""",
        "global_semanas": "SELECT week, category, sum(weekly_hours_viewed) AS horas FROM glb GROUP BY ALL ORDER BY week",
        "global_top": """SELECT CASE WHEN season_title = 'N/A' THEN show_title ELSE season_title END AS titulo,
                                any_value(category) AS category, sum(weekly_hours_viewed) AS horas, count(*) AS semanas
                         FROM glb GROUP BY show_title, season_title ORDER BY horas DESC LIMIT 20""",
        "imdb_tipos": f"""SELECT titleType AS tipo, count(*) AS titulos
                          FROM read_csv('{RAW / 'title.basics.tsv.gz'}', delim='\t', header=true, quote='',
                                        all_varchar=true) GROUP BY 1 ORDER BY 2 DESC""",
    }
    for nombre, q in sal.items():
        d = con.sql(q).df()
        assert len(d), f"{nombre} vacío"
        d.to_parquet(EDA / f"{nombre}.parquet")
        print(f"{nombre}: {len(d)} filas")

    e = engagement()[["sem", "es_global", "horas", "vistas"]]
    e["semestre"] = (e["sem"] // 2).astype(str) + "H" + (e["sem"] % 2 + 1).astype(str)
    assert e.semestre.min() == "2023H1", e.semestre.min()
    e.drop(columns="sem").to_parquet(EDA / "engagement.parquet")
    print(f"engagement: {len(e)} filas")


if __name__ == "__main__":
    main()

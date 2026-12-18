"""Paso 4: bloques culturales del streaming y qué los explica.

Dos países se parecen si les entran los mismos títulos al Top 10 (correlación de presencia).
Se calcula con tres conjuntos: todos los títulos, series originales de Netflix (mismo catálogo
en todo el mundo: mide gusto) y series licenciadas (catálogo distinto por país).

Salidas en data/processed:
  countries.parquet  país, región ONU, coordenadas, bloque de gusto/mercado y estabilidad del bloque
  k_choice.parquet   silhouette y acuerdo entre métodos para cada número de bloques (justifica K)
  pairs.parquet      un par de países por fila: similitudes, variables externas, esperado y residuo
  model.parquet      peso de cada variable en la similitud (beta, aporte único, p-valor QAP)
  passport.parquet   un título por fila: origen, idioma, géneros, en cuántos países y bloques entró
"""
import json
import zipfile
from itertools import combinations
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
K = 8  # ver k_choice.parquet: buen silhouette con k-means (0.294) y ~75% de acuerdo con el jerárquico
NPERM = 200
NBOOT = 100  # submuestras de títulos para medir la estabilidad de cada país en su bloque
EXCLUIR = {"RU"}  # Netflix salió de Rusia en marzo 2022: solo 35 semanas de datos
CEPII_FIX = {"SRB": "YUG", "ROU": "ROM"}  # CEPII es de 2004
HOF_FIX = {"United States": "U.S.A.", "United Kingdom": "Great Britain", "South Korea": "Korea South",
           "Czech Republic": "Czech Rep", "Slovakia": "Slovak Rep", "Dominican Republic": "Dominican Rep"}
VARS = ["misma_subregion", "mismo_continente", "log_distancia", "frontera", "idioma_oficial",
        "idioma_hablado", "lazo_colonial", "dif_ingreso", "log_migracion"]


def presence(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Una fila por (país, título-temporada) que entró al Top 10, con datos de TMDB e IMDb."""
    return con.sql(f"""
    SELECT c.country_iso2 AS c, c.show_title || ' | ' || c.season_title AS t, c.category AS kind,
           min(c.week) AS first_week, any_value(n.tconst) AS tconst,
           any_value(tm.netflix_original) AS netflix_original,
           any_value(tm.origin_country) AS origin_country,
           any_value(tm.original_language) AS original_language,
           any_value(n.genres) AS genres, any_value(n.rating) AS rating
    FROM read_csv('{RAW / 'netflix_countries.tsv'}', delim='\t', header=true) c
    LEFT JOIN '{OUT / 'netflix_titles.parquet'}' n ON n.show_title = c.show_title AND n.kind = c.category
    LEFT JOIN '{OUT / 'tmdb.parquet'}' tm USING (tconst)
    WHERE c.country_iso2 NOT IN ({','.join(f"'{x}'" for x in EXCLUIR)})
    GROUP BY 1, 2, 3
    """).df()


def similarity(p: pd.DataFrame) -> pd.DataFrame:
    m = p.assign(v=1).pivot_table(index="c", columns="t", values="v", fill_value=0)
    return pd.DataFrame(np.corrcoef(m.values), m.index, m.index)


def dist(s: pd.DataFrame) -> np.ndarray:
    d = 1 - s.values
    np.fill_diagonal(d, 0)
    return d


def blocks(s: pd.DataFrame, k: int = K, n_init: int = 50) -> pd.Series:
    """K-means sobre coordenadas MDS clásicas (k-means necesita puntos, no una matriz de similitud)."""
    d = dist(s)
    j = np.eye(len(d)) - 1 / len(d)
    w, v = np.linalg.eigh(-0.5 * j @ d ** 2 @ j)
    emb = v[:, -10:] * np.sqrt(np.clip(w[-10:], 0, None))
    return pd.Series(KMeans(k, n_init=n_init, random_state=0).fit_predict(emb) + 1, s.index)


def k_choice(s: pd.DataFrame) -> pd.DataFrame:
    d = dist(s)
    z = linkage(squareform(d, checks=False), "average")
    rows = []
    for k in range(4, 13):
        km, h = blocks(s, k), fcluster(z, k, "maxclust")
        rows.append({"k": k, "silhouette_kmeans": silhouette_score(d, km, metric="precomputed"),
                     "silhouette_jerarquico": silhouette_score(d, h, metric="precomputed"),
                     "acuerdo_ari": adjusted_rand_score(km, h), "min_paises_bloque": km.value_counts().min()})
    return pd.DataFrame(rows)


def stability(p: pd.DataFrame, base: pd.Series, rng) -> pd.Series:
    """Fracción de submuestras (80% de los títulos) en que el país queda con los mismos compañeros de bloque."""
    titles = p.t.unique()
    together = np.zeros((len(base),) * 2)
    for _ in range(NBOOT):
        sub = p[p.t.isin(rng.choice(titles, int(0.8 * len(titles)), replace=False))]
        lab = blocks(similarity(sub), n_init=10).reindex(base.index).values
        together += lab[:, None] == lab[None, :]
    together /= NBOOT
    mates = (base.values[:, None] == base.values[None, :]) & ~np.eye(len(base), dtype=bool)
    return pd.Series([together[i, mates[i]].mean() if mates[i].any() else np.nan
                      for i in range(len(base))], base.index)


def countries(names: dict[str, str]) -> pd.DataFrame:
    reg = pd.read_csv(RAW / "iso_regions.csv", keep_default_na=False).set_index("alpha-2")
    geo = pd.read_excel(RAW / "geo_cepii.xls").drop_duplicates("iso3").set_index("iso3")
    gdp = {r["countryiso3code"]: r["value"] for r in json.load(open(RAW / "gdp_pc.json"))[1] if r["value"]}
    hof = pd.read_csv(RAW / "hofstede.csv", sep=";", na_values="#NULL!").dropna().set_index("country")
    df = pd.DataFrame({"iso2": list(names), "name": list(names.values())})
    df["iso3"] = df.iso2.map(reg["alpha-3"])
    df["m49"] = df.iso2.map(reg["country-code"]).astype(int)
    df["region"] = df.iso2.map(reg["region"])
    df["subregion"] = df.iso2.map(reg["sub-region"])
    df["cepii"] = df.iso3.replace(CEPII_FIX)
    df["lat"] = df.cepii.map(geo.lat)
    df["lon"] = df.cepii.map(geo.lon)
    df["gdp_pc"] = df.iso3.map(gdp)
    df["hofstede"] = df.name.replace(HOF_FIX).where(lambda s: s.isin(hof.index))
    assert df.iso3.notna().all() and df.lat.notna().all(), df[df.lat.isna()]
    assert df.hofstede.dropna().is_unique
    return df.set_index("iso2")


def pairs(cty: pd.DataFrame) -> pd.DataFrame:
    with zipfile.ZipFile(RAW / "dist_cepii.zip") as z:
        dist = pd.read_excel(z.open(z.namelist()[0])).set_index(["iso_o", "iso_d"])
    hof = pd.read_csv(RAW / "hofstede.csv", sep=";", na_values="#NULL!").dropna().set_index("country")
    dims = ["pdi", "idv", "mas", "uai", "ltowvs", "ivr"]
    hz = (hof[dims] - hof[dims].mean()) / hof[dims].std()
    mig = pd.read_excel(RAW / "migrant_stock.xlsx", "Table 1", header=10, engine="calamine")
    mig = mig.iloc[:, [4, 6, 14]].set_axis(["dest", "orig", "stock"], axis=1).dropna()  # col 14: 2024, ambos sexos
    mig = mig.astype({"dest": int, "orig": int}).set_index(["dest", "orig"]).stock

    rows = []
    for i, j in combinations(sorted(cty.index), 2):
        a, b = cty.loc[i], cty.loc[j]
        d = dist.loc[(a.cepii, b.cepii)]
        rows.append({
            "i": i, "j": j,
            "misma_subregion": int(a.subregion == b.subregion), "mismo_continente": int(a.region == b.region),
            "log_distancia": np.log(d.distw if pd.notna(d.distw) else d.dist),
            "frontera": int(d.contig), "idioma_oficial": int(d.comlang_off), "idioma_hablado": int(d.comlang_ethno),
            "lazo_colonial": int(d.colony or d.comcol),
            "dif_ingreso": abs(np.log(a.gdp_pc) - np.log(b.gdp_pc)),
            "log_migracion": np.log1p(mig.get((a.m49, b.m49), 0) + mig.get((b.m49, a.m49), 0)),
            "dist_cultural": (np.linalg.norm(hz.loc[a.hofstede] - hz.loc[b.hofstede])
                              if pd.notna(a.hofstede) and pd.notna(b.hofstede) else np.nan),
        })
    return pd.DataFrame(rows)


def ols(x: np.ndarray, y: np.ndarray) -> tuple[float, np.ndarray]:
    a = np.column_stack([np.ones(len(y)), x])
    b = np.linalg.lstsq(a, y, rcond=None)[0]
    return 1 - (y - a @ b).var() / y.var(), b


def explain(pr: pd.DataFrame, sim: pd.DataFrame, cols: list[str], rng) -> pd.DataFrame:
    """Peso de cada variable. Aporte único = cuánto R² se pierde al sacarla.
    p-valor por QAP: se permutan los países de la matriz de similitud (los pares no son independientes)."""
    df = pr.dropna(subset=cols)
    x = df[cols].values
    x = (x - x.mean(0)) / x.std(0)
    keys = sorted(set(df.i) | set(df.j))
    ix = {k: n for n, k in enumerate(keys)}
    sm = sim.loc[keys, keys].values
    ii, jj = df.i.map(ix).values, df.j.map(ix).values

    def stats(y):
        full, b = ols(x, y)
        return full, b[1:], np.array([full - ols(np.delete(x, k, 1), y)[0] for k in range(len(cols))])

    full, beta, uniq = stats(sm[ii, jj])
    null = [stats(sm[p[ii], p[jj]]) for p in (rng.permutation(len(keys)) for _ in range(NPERM))]
    return pd.DataFrame({
        "variable": cols, "beta_std": beta, "aporte_unico": uniq,
        "p_qap": [(np.array([n[2][k] for n in null]) >= uniq[k]).mean() for k in range(len(cols))],
        "r2_sola": [ols(x[:, [k]], sm[ii, jj])[0] for k in range(len(cols))],
        "r2_total": full, "p_qap_total": np.mean([n[0] >= full for n in null]), "n_pares": len(df),
    })


def main() -> None:
    rng = np.random.default_rng(0)
    con = duckdb.connect()
    p = presence(con)
    names = dict(con.sql(f"SELECT DISTINCT country_iso2, country_name FROM "
                         f"read_csv('{RAW / 'netflix_countries.tsv'}', delim='\t', header=true)").fetchall())
    names = {k: v for k, v in names.items() if k not in EXCLUIR}

    tv = p[p.kind == "TV"]
    sims = {"todos": similarity(p),
            "originales": similarity(tv[tv.netflix_original == True]),  # noqa: E712 (columna con nulos)
            "licenciadas": similarity(tv[tv.netflix_original == False])}  # noqa: E712

    orig = tv[tv.netflix_original == True]  # noqa: E712
    cty = countries(names)
    cty["bloque_gusto"] = blocks(sims["originales"])
    cty["bloque_mercado"] = blocks(sims["todos"])
    cty["estabilidad"] = stability(orig, cty.bloque_gusto, rng)
    kc = k_choice(sims["originales"])
    assert cty.bloque_gusto["AR"] == cty.bloque_gusto["UY"] and cty.bloque_gusto["US"] == cty.bloque_gusto["CA"]

    pr = pairs(cty)
    for g, s in sims.items():
        pr[f"sim_{g}"] = [s.at[i, j] for i, j in zip(pr.i, pr.j)]
    pr["brecha_licencia"] = pr.sim_originales - pr.sim_licenciadas
    # esperado según geografía e idioma (originales): el residuo marca afinidades inesperadas
    base = pr.dropna(subset=VARS)
    _, b = ols(base[VARS].values, base.sim_originales.values)
    pr.loc[base.index, "esperado"] = np.column_stack([np.ones(len(base)), base[VARS].values]) @ b
    pr["residuo"] = pr.sim_originales - pr.esperado
    assert len(pr) == len(cty) * (len(cty) - 1) // 2 and pr.sim_originales.between(-1, 1).all()

    model = pd.concat([
        explain(pr, sims[g], cols, rng).assign(grupo=g, modelo=m)
        for g in sims for m, cols in (("base", VARS), ("con_hofstede", VARS + ["dist_cultural"]))
    ])

    # pasaporte: a cuántos países y bloques de gusto llegó cada título
    pp = p.assign(bloque=p.c.map(cty.bloque_gusto)).groupby("t").agg(
        kind=("kind", "first"), tconst=("tconst", "first"), netflix_original=("netflix_original", "first"),
        origin_country=("origin_country", "first"), original_language=("original_language", "first"),
        genres=("genres", "first"), rating=("rating", "first"), first_week=("first_week", "min"),
        n_paises=("c", "nunique"), n_bloques=("bloque", "nunique")).reset_index()

    OUT.mkdir(parents=True, exist_ok=True)
    cty.reset_index().to_parquet(OUT / "countries.parquet")
    kc.to_parquet(OUT / "k_choice.parquet")
    pr.to_parquet(OUT / "pairs.parquet")
    model.to_parquet(OUT / "model.parquet")
    pp.to_parquet(OUT / "passport.parquet")

    print(f"{len(cty)} países · {len(pr)} pares · {len(pp)} títulos")
    print("\nElección de K:\n" + kc.round(3).to_string(index=False))
    print(f"\nEstabilidad media: {cty.estabilidad.mean():.2f} · menos estables: "
          + ", ".join(f"{cty.name[i]} {v:.2f}" for i, v in cty.estabilidad.nsmallest(8).items()))
    for col in ("bloque_gusto", "bloque_mercado"):
        print(f"\n{col}:")
        for k, g in cty.groupby(col):
            print(f"  {k}: {', '.join(g.name)}")
    print("\n" + model[model.modelo == "base"].pivot(index="variable", columns="grupo", values="aporte_unico")
          .round(4).sort_values("originales", ascending=False).to_string())


if __name__ == "__main__":
    main()

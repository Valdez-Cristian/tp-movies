"""Paso 5: ¿este título va a cruzar fronteras culturales?

Predice si un título llega a N o más de los bloques de gusto, con lo que se sabe antes del estreno: origen,
idioma, tipo, géneros, si está disponible en todo el mundo (reportes "What We Watched" de Netflix), si es
original, de qué historia trata (familia de sinopsis de TMDB) y, para continuaciones, cómo viajó la temporada anterior.
Validación temporal: entrena con estrenos hasta 2024 y prueba con 2025 en adelante.
Películas y series se modelan por separado: tienen tasas de viaje y señales distintas.

Salidas en data/processed:
  passport_model.parquet       AUC, precisión y lift por escenario, subconjunto y umbral de bloques (en el umbral
                               por defecto: IC95 % y diferencia pareada contra titulo_nuevo)
  passport_importance.parquet  qué pesa en la predicción (importancia por permutación, por grupo de variables;
                               objetivo = bloques o vistas)
  passport_views.parquet       modelo de vistas: Spearman (con IC95 %), R² y lift por escenario y subconjunto
  passport.parquet             se le agrega es_global, vistas_ventana, familia y prob_viaja (solo títulos de prueba: fuera de muestra)
  story_families.parquet       cada familia de historias: keywords más comunes, tamaño y tasa de viaje en train
  story_emb.parquet            caché de embeddings por tconst (se recalcula solo lo nuevo)
"""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import r2_score, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
VIAJA_BLOQUES = 6  # umbral por defecto; passport_model.parquet trae todos de 2 a 8
UMBRALES = range(2, 9)
CORTE = pd.Timestamp("2025-01-01")
MARGEN_SEMANAS = 8  # títulos recientes todavía no tuvieron tiempo de viajar
TOP_ORIGEN, TOP_IDIOMA = 20, 15
NPERM_IMP = 10
N_BOOT = 1000  # remuestreos del test para los intervalos de confianza
N_FAMILIAS = 30  # familias de historias (k-means); con menos se vuelven géneros, con más quedan chicas
MODELO_EMB = "all-MiniLM-L6-v2"


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())


def semestre(fecha: pd.Series) -> pd.Series:
    """Índice de semestre: 2023H1 → 4046, 2023H2 → 4047."""
    return fecha.dt.year * 2 + (fecha.dt.month > 6).astype(int)


def engagement() -> pd.DataFrame:
    """Una fila por título y reporte semestral de Netflix: título normalizado, semestre, si está disponible
    en todo el mundo y vistas (horas / duración)."""
    rows = []
    for f in sorted(RAW.glob("engagement_*.xlsx")):
        anio, h = f.stem.split("_")[1].split("H")
        x = pd.ExcelFile(f, engine="calamine")
        for sheet in x.sheet_names:
            d = pd.read_excel(x, sheet, header=None)
            # el encabezado no está siempre en la misma fila (el formato cambió entre reportes)
            h_row = d.index[d.apply(lambda r: r.astype(str).str.contains("Available Globally").any(), axis=1)][0]
            d = d.iloc[h_row + 1:].set_axis(d.iloc[h_row], axis=1)
            rows.append(pd.DataFrame({
                "key": d["Title"].astype(str).str.split(" // ").str[0].map(norm),
                "sem": int(anio) * 2 + int(h) - 1,
                "es_global": d["Available Globally?"].eq("Yes"),
                "horas": pd.to_numeric(d["Hours Viewed"], errors="coerce"),
                "minutos": d["Runtime"].astype(str).str.extract(r"^(\d+):(\d\d)").astype(float)
                           .pipe(lambda m: m[0] * 60 + m[1]) if "Runtime" in d else np.nan}))
    assert rows, "faltan los reportes engagement_*.xlsx: correr pipeline/download.py"
    e = pd.concat(rows, ignore_index=True)
    # 2023H1 no trae duración: se toma la del mismo título en otro reporte (si no aparece, queda sin vistas)
    e["minutos"] = e.minutos.fillna(e.groupby("key").minutos.transform("median"))
    e["vistas"] = e.horas / (e.minutos / 60)
    return e


def global_availability(e: pd.DataFrame) -> pd.Series:
    """Título normalizado → disponible en todo el mundo."""
    # shortcut: si algún reporte lo marca global, se toma como global (la disponibilidad puede cambiar en el tiempo)
    return e.groupby("key").es_global.any()


def vistas_ventana(key: pd.Series, s0: pd.Series, e: pd.DataFrame) -> pd.Series:
    """Vistas en el semestre en que el título entra al Top 10 y el siguiente: ventana fija, así un título de
    2023 y uno de 2025 se comparan igual. NaN si la ventana cae fuera de los reportes o el título no figura."""
    v = e.groupby(["key", "sem"]).vistas.sum(min_count=1)
    v0 = pd.Series(list(zip(key, s0)), index=key.index).map(v)
    v1 = pd.Series(list(zip(key, s0 + 1)), index=key.index).map(v)
    tot = v0.fillna(0) + v1.fillna(0)  # un semestre ausente = menos de 50 mil vistas (queda en "Other")
    dentro = (s0 >= e["sem"].min()) & (s0 + 1 <= e["sem"].max())
    return tot.where(dentro & key.isin(e.key) & (tot > 0))


def embeddings(textos: pd.Series) -> pd.DataFrame:
    """tconst → embedding de "sinopsis + keywords" (MiniLM, normalizado). Caché en story_emb.parquet."""
    cache = OUT / "story_emb.parquet"
    old = pd.read_parquet(cache) if cache.exists() else pd.DataFrame()
    nuevos = textos[~textos.index.isin(old.index)]
    if len(nuevos):
        from sentence_transformers import SentenceTransformer  # import pesado: solo si hay algo que calcular
        e = SentenceTransformer(MODELO_EMB).encode(nuevos.tolist(), batch_size=64, normalize_embeddings=True)
        old = pd.concat([old, pd.DataFrame(e, index=nuevos.index).rename(columns=str)])
        old.to_parquet(cache)
    return old.loc[textos.index]


def historia(pp: pd.DataFrame, train: pd.Series, y: pd.Series) -> pd.Series:
    """Familia de historias de cada título: k-means sobre los embeddings de su sinopsis, ajustado solo con train.
    -1 = sin sinopsis en TMDB."""
    tm = pd.read_parquet(OUT / "tmdb.parquet").drop_duplicates("tconst").set_index("tconst")
    tm = tm[tm.overview.notna()]
    kw = tm.keywords.map(lambda k: f" Themes and keywords: {', '.join(k)}." if len(k) else "")
    emb = embeddings(tm.overview + kw)
    ok = pp.tconst.isin(emb.index)
    e = emb.loc[pp.tconst[ok]].values
    km = KMeans(N_FAMILIAS, n_init=10, random_state=0).fit(e[train[ok].values])
    fam = pd.Series(-1, index=pp.index)
    fam[ok] = km.predict(e)
    # descripción de cada familia (solo con train) para poder leerlas
    tr = pp[train & ok].assign(familia=fam, y=y).sort_values("n_bloques", ascending=False)  # ejemplos: los que más viajaron
    top_kw = tr.tconst.map(tm.keywords).groupby(tr.familia).agg(
        lambda s: ", ".join(pd.Series([k for l in s for k in l]).value_counts().index[:6]))
    pd.DataFrame({"keywords_top": top_kw, "n_train": tr.groupby("familia").size(),
                  "tasa_viaje_train": tr.groupby("familia").y.mean(),
                  "ejemplos": tr.groupby("familia").t.agg(lambda s: " · ".join(s.str.split(" | ", regex=False).str[0][:3]))}
                 ).rename_axis("familia").reset_index().to_parquet(OUT / "story_families.parquet")
    return fam


def features(pp: pd.DataFrame, cty: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Variables por grupo (la importancia se mide por grupo, no por columna suelta)."""
    origen = pp.origin_country.where(pp.origin_country.isin(pp.origin_country.value_counts().index[:TOP_ORIGEN]), "otro")
    idioma = pp.original_language.where(
        pp.original_language.isin(pp.original_language.value_counts().index[:TOP_IDIOMA]), "otro")
    bloque_origen = pp.origin_country.map(cty.set_index("iso2").bloque_gusto).fillna(0).astype(int)
    # temporada anterior de la misma serie: cuántos bloques alcanzó (solo se conoce si estrenó antes)
    show = pp.t.str.split(" | ", regex=False).str[0]
    prev = pp.assign(show=show).sort_values("first_week").groupby(["show", "kind"]).n_bloques.shift()
    return {
        "origen": pd.get_dummies(origen, prefix="origen").astype(int),
        "bloque_origen": pd.get_dummies(bloque_origen, prefix="bloque_origen").astype(int),
        "idioma": pd.get_dummies(idioma, prefix="idioma").assign(ingles=(pp.original_language == "en").astype(int)),
        "disponibilidad": pd.DataFrame({"disponible_global": pp.es_global.astype(float),  # NaN si no figura
                                        "original_netflix": pp.netflix_original.astype(float)}),  # NaN en películas
        "generos": pp.genres.fillna("").str.get_dummies(sep=",").add_prefix("genero_"),
        "nota_imdb": pp[["rating"]],
        "temporada_anterior": pd.DataFrame({"bloques_temporada_anterior": prev.reindex(pp.index)}),
    }


NUEVO = ["origen", "bloque_origen", "idioma", "disponibilidad", "generos"]
ESCENARIOS = {
    "solo_origen_idioma": ["origen", "bloque_origen", "idioma"],
    "titulo_nuevo": NUEVO,
    # sin "disponible en todo el mundo" ni "original": por si se objeta que no se conoce antes del estreno
    "sin_disponibilidad": [g for g in NUEVO if g != "disponibilidad"],
    "titulo_nuevo_con_nota": NUEVO + ["nota_imdb"],
    "continuacion": NUEVO + ["nota_imdb", "temporada_anterior"],
    "titulo_nuevo_con_historia": NUEVO + ["historia"],
}


def fit(x: pd.DataFrame, y: pd.Series):
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                          min_samples_leaf=40, l2_regularization=1.0, random_state=0).fit(x, y)


def intervalos(preds: dict, score, ref: str = "titulo_nuevo") -> pd.DataFrame:
    """IC95 % por bootstrap del test para cada (escenario, subconjunto), y de la diferencia contra el escenario de
    referencia sobre los MISMOS títulos remuestreados (bootstrap pareado). preds: (esc, sub) → (índice, y, p)."""
    rng, out = np.random.default_rng(0), []
    for (esc, sub), (idx, y, p) in preds.items():
        r = preds.get((ref, sub))
        pareado = r is not None and esc != ref and idx.equals(r[0])
        sc, dif = [], []
        for _ in range(N_BOOT):
            i = rng.integers(0, len(y), len(y))
            if y[i].min() == y[i].max():
                continue
            sc.append(score(y[i], p[i]))
            if pareado:
                dif.append(sc[-1] - score(y[i], r[2][i]))
        lo, hi = np.percentile(sc, [2.5, 97.5])
        fila = {"escenario": esc, "subconjunto": sub, "ic95_lo": lo, "ic95_hi": hi}
        if pareado:
            fila |= {f"dif_vs_{ref}": score(y, p) - score(y, r[2]),
                     "dif_ic95_lo": np.percentile(dif, 2.5), "dif_ic95_hi": np.percentile(dif, 97.5)}
        out.append(fila)
    return pd.DataFrame(out)


def rho(y, p) -> float:
    return spearmanr(p, y).statistic


def precision_top(y: np.ndarray, p: np.ndarray, frac: float = 0.1) -> float:
    top = np.argsort(-p)[: max(1, int(frac * len(p)))]
    return y[top].mean()


def auc(m, x, y) -> float:
    return roc_auc_score(y, m.predict_proba(x)[:, 1])


def r2(m, x, y) -> float:
    return r2_score(y, m.predict(x))


def importance(m, xt: pd.DataFrame, yt: np.ndarray, groups: dict, gs: list[str], rng, score=auc) -> list[dict]:
    """Puntaje (AUC o R²) que se pierde al mezclar todas las columnas de un grupo a la vez."""
    base = score(m, xt, yt)
    out = []
    for g in gs:
        cols, drops = groups[g].columns, []
        for _ in range(NPERM_IMP):
            xp = xt.copy()
            xp[cols] = xt[cols].values[rng.permutation(len(xt))]
            drops.append(base - score(m, xp, yt))
        out.append({"grupo": g, "importancia": np.mean(drops)})
    return out


def modelo_vistas(pp: pd.DataFrame, groups: dict, train: pd.Series, test: pd.Series,
                  subsets: dict, rng) -> tuple[pd.DataFrame, list[dict]]:
    """Volumen además de alcance: predice log10(vistas en la ventana) con lo que se sabe antes del estreno."""
    y = np.log10(pp.vistas_ventana)
    metrics, imp, preds = [], [], {}
    for esc, gs in ESCENARIOS.items():
        if esc == "continuacion":
            continue
        x = pd.concat([groups[g] for g in gs], axis=1).astype(float)
        for sub, mask in subsets.items():
            tr, te = train & mask & y.notna(), test & mask & y.notna()
            m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                              min_samples_leaf=40, l2_regularization=1.0, random_state=0)
            m.fit(x[tr], y[tr])
            p, yt = m.predict(x[te]), y[te].values
            top_real = yt >= np.quantile(yt, 0.9)
            preds[(esc, sub)] = (pp.index[te], yt, p)
            metrics.append({"escenario": esc, "subconjunto": sub, "spearman": spearmanr(p, yt).statistic,
                            "r2": r2_score(yt, p), "lift_top10": precision_top(top_real.astype(int), p) / 0.1,
                            "n_train": int(tr.sum()), "n_test": int(te.sum())})
            if esc == "titulo_nuevo_con_historia":
                imp += [r | {"escenario": esc, "subconjunto": sub, "objetivo": "vistas"}
                        for r in importance(m, x[te], yt, groups, gs, rng, score=r2)]
    return pd.DataFrame(metrics).merge(intervalos(preds, rho), on=["escenario", "subconjunto"]), imp


def main() -> None:
    pp = pd.read_parquet(OUT / "passport.parquet")
    cty = pd.read_parquet(OUT / "countries.parquet")
    show, season = pp.t.str.split(" | ", regex=False).str[0], pp.t.str.split(" | ", regex=False).str[1]
    key = season.where(pp.kind == "TV", show).map(norm)
    eng = engagement()
    pp["es_global"] = key.map(global_availability(eng))
    pp["vistas_ventana"] = vistas_ventana(key, semestre(pp.first_week), eng)

    inicio, fin = pp.first_week.min(), pp.first_week.max()
    # censura: títulos ya presentes al empezar el dataset o estrenados al final
    ok = (pp.first_week > inicio) & (pp.first_week <= fin - pd.Timedelta(weeks=MARGEN_SEMANAS))
    train, test = ok & (pp.first_week < CORTE), ok & (pp.first_week >= CORTE)
    assert pp.first_week[train].max() < pp.first_week[test].min()
    groups = features(pp, cty)
    pp["familia"] = historia(pp, train, (pp.n_bloques >= VIAJA_BLOQUES).astype(int))
    groups["historia"] = pd.get_dummies(pp.familia, prefix="familia").astype(int)
    subsets = {"peliculas": pp.kind == "Films", "series": pp.kind == "TV"}
    has_prev = groups["temporada_anterior"].iloc[:, 0].notna()
    rng = np.random.default_rng(0)

    metrics, imp, preds = [], [], {}
    for esc, gs in ESCENARIOS.items():
        x = pd.concat([groups[g] for g in gs], axis=1).astype(float)
        for sub, mask in subsets.items():
            if esc == "continuacion":
                if sub == "peliculas":
                    continue
                mask = mask & has_prev  # solo series con temporada anterior conocida
            tr, te = train & mask, test & mask
            for k in UMBRALES:
                y = (pp.n_bloques >= k).astype(int)
                yt = y[te].values
                if y[tr].nunique() < 2 or yt.min() == yt.max():
                    continue
                m = fit(x[tr], y[tr])
                p = m.predict_proba(x[te])[:, 1]
                prec = precision_top(yt, p)
                metrics.append({"escenario": esc, "subconjunto": sub, "umbral": k, "auc": roc_auc_score(yt, p),
                                "precision_top10": prec, "tasa_base": yt.mean(), "lift_top10": prec / yt.mean(),
                                "n_train": int(tr.sum()), "n_test": int(te.sum())})
                if k == VIAJA_BLOQUES:
                    preds[(esc, sub)] = (pp.index[te], yt, p)
                    imp += [r | {"escenario": esc, "subconjunto": sub, "objetivo": "bloques"}
                            for r in importance(m, x[te], yt, groups, gs, rng)]
                    if esc == "titulo_nuevo":
                        pp.loc[te, "prob_viaja"] = p

    mv, imp_v = modelo_vistas(pp, groups, train, test, subsets, rng)
    metrics = pd.DataFrame(metrics).merge(intervalos(preds, roc_auc_score).assign(umbral=VIAJA_BLOQUES),
                                          on=["escenario", "subconjunto", "umbral"], how="left")
    imp = pd.DataFrame(imp + imp_v)
    assert metrics.auc.between(0.5, 1).all(), metrics[metrics.auc < 0.5]
    assert mv.spearman.gt(0).all(), mv
    metrics.to_parquet(OUT / "passport_model.parquet")
    mv.to_parquet(OUT / "passport_views.parquet")
    imp.to_parquet(OUT / "passport_importance.parquet")
    pp.to_parquet(OUT / "passport.parquet")

    cov = pp[ok].groupby("kind").es_global.apply(lambda s: s.notna().mean())
    print(f"Cobertura de 'disponible en todo el mundo': {cov.round(2).to_dict()} · "
          f"train hasta {CORTE.date()}, test después")
    d = metrics[metrics.umbral == VIAJA_BLOQUES]
    cols_ic = ["auc", "ic95_lo", "ic95_hi", "dif_vs_titulo_nuevo", "dif_ic95_lo", "dif_ic95_hi"]
    print(f"\nUmbral {VIAJA_BLOQUES}+ bloques, IC95 % (bootstrap del test; dif. pareada contra titulo_nuevo):\n"
          + d.set_index(["subconjunto", "escenario"])[cols_ic].sort_index().round(3).to_string())
    print(f"\nUmbral {VIAJA_BLOQUES}+ bloques:\n"
          + d.pivot(index="escenario", columns="subconjunto", values=["auc", "lift_top10"])
          .reindex(list(ESCENARIOS)).round(3).to_string())
    print("\nAUC del título nuevo según el umbral:\n"
          + metrics[metrics.escenario == "titulo_nuevo"].pivot(index="umbral", columns="subconjunto",
                                                                values=["auc", "tasa_base", "lift_top10"])
          .round(3).to_string())
    ih = imp[imp.escenario == "titulo_nuevo_con_historia"]
    print("\nImportancia, título nuevo con historia (AUC perdido al mezclar el grupo):\n"
          + ih[ih.objetivo == "bloques"].pivot(index="grupo", columns="subconjunto", values="importancia")
          .round(3).to_string())

    # volumen vs alcance
    v = pp[ok & pp.vistas_ventana.notna()]
    rho = v.groupby("kind").apply(lambda g: spearmanr(g.n_bloques, g.vistas_ventana).statistic)
    print(f"\nVistas (semestre de entrada al Top 10 + el siguiente): {len(v)} títulos con dato "
          f"({v.kind.value_counts().to_dict()}) · Spearman bloques vs vistas: {rho.round(2).to_dict()}")
    print("\nModelo de vistas, IC95 % del Spearman (dif. pareada contra titulo_nuevo):\n"
          + mv.set_index(["subconjunto", "escenario"])[["spearman", "ic95_lo", "ic95_hi", "dif_vs_titulo_nuevo",
                                                        "dif_ic95_lo", "dif_ic95_hi"]].sort_index().round(3).to_string())
    print("\nModelo de vistas (log10), test 2025:\n"
          + mv.pivot(index="escenario", columns="subconjunto", values=["spearman", "r2", "lift_top10"])
          .round(3).to_string())
    print("\nImportancia en vistas, título nuevo con historia (R² perdido al mezclar el grupo):\n"
          + ih[ih.objetivo == "vistas"].pivot(index="grupo", columns="subconjunto", values="importancia")
          .round(3).to_string())


if __name__ == "__main__":
    main()

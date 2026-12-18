"""Paso 3: enriquece los títulos de Netflix con TMDB (país de origen, idioma, keywords, si es original).

Necesita TMDB_API_KEY en el entorno o en .env (sirve la key v3 o el token v4).
Guarda cada respuesta en data/raw/tmdb.jsonl: si se corta, al relanzarlo sigue donde quedó.
"""
import asyncio
import json
import os
from pathlib import Path

import duckdb
import httpx

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
CACHE = RAW / "tmdb.jsonl"
API = "https://api.themoviedb.org/3"


def api_key() -> str:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == "TMDB_API_KEY":
                os.environ.setdefault("TMDB_API_KEY", v.strip().strip("'\""))
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        raise SystemExit("Falta TMDB_API_KEY (en .env o en el entorno)")
    return key


async def get(client: httpx.AsyncClient, path: str, **params) -> dict:
    for attempt in range(5):
        r = await client.get(path, params=params)
        if r.status_code == 429:
            await asyncio.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()
    return {}


async def fetch_one(client: httpx.AsyncClient, sem: asyncio.Semaphore, tconst: str) -> dict:
    async with sem:
        found = await get(client, f"/find/{tconst}", external_source="imdb_id")
        for media, key in (("movie", "movie_results"), ("tv", "tv_results")):
            if found.get(key):
                tmdb_id = found[key][0]["id"]
                detail = await get(client, f"/{media}/{tmdb_id}",
                                   append_to_response="keywords")
                return {"tconst": tconst, "media": media, "detail": detail}
        return {"tconst": tconst, "media": None, "detail": None}


async def download(tconsts: list[str]) -> None:
    done = set()
    if CACHE.exists():
        done = {json.loads(line)["tconst"] for line in CACHE.open()}
    todo = [t for t in tconsts if t not in done]
    print(f"TMDB: {len(done)} en caché, {len(todo)} por descargar")
    if not todo:
        return

    key = api_key()
    auth = ({"headers": {"Authorization": f"Bearer {key}"}} if len(key) > 40
            else {"params": {"api_key": key}})
    sem = asyncio.Semaphore(20)  # TMDB tolera ~40 req/s
    async with httpx.AsyncClient(base_url=API, timeout=30, **auth) as client:
        with CACHE.open("a") as f:
            tasks = [fetch_one(client, sem, t) for t in todo]
            for i, coro in enumerate(asyncio.as_completed(tasks), 1):
                try:
                    f.write(json.dumps(await coro) + "\n")
                except httpx.HTTPError as e:  # un título fallido no frena el resto; se reintenta al relanzar
                    print(f"error: {e}")
                if i % 500 == 0:
                    f.flush()
                    print(f"  {i}/{len(todo)}")


def flatten() -> None:
    rows = []
    for line in CACHE.open():
        rec = json.loads(line)
        d = rec["detail"]
        if not d:
            continue
        rows.append({
            "tconst": rec["tconst"], "tmdb_id": d["id"], "media": rec["media"],
            "original_language": d.get("original_language"),
            "origin_country": (d.get("origin_country")
                               or [c["iso_3166_1"] for c in d.get("production_countries", [])]
                               or [None])[0],
            # solo confiable en series (network); en películas TMDB casi nunca lista a Netflix como productora
            "netflix_original": ("Netflix" in [n["name"] for n in d.get("networks", [])])
                                if rec["media"] == "tv" else None,
            "overview": d.get("overview") or None,
            "keywords": [k["name"] for k in
                         d.get("keywords", {}).get("keywords" if rec["media"] == "movie" else "results", [])],
        })
    con = duckdb.connect()
    con.execute("CREATE TABLE tmdb AS SELECT unnest($d, recursive := true)", {"d": rows})
    con.execute(f"COPY tmdb TO '{OUT / 'tmdb.parquet'}'")
    print(f"TMDB: {len(rows)} títulos")


if __name__ == "__main__":
    tconsts = [r[0] for r in duckdb.sql(
        f"SELECT tconst FROM '{OUT / 'netflix_titles.parquet'}' WHERE tconst IS NOT NULL").fetchall()]
    asyncio.run(download(tconsts))
    flatten()

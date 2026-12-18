"""Paso 1: descarga los archivos crudos a data/raw.

Netflix Top 10 (por país y global), IMDb (géneros y notas) y fuentes externas para explicar
la similitud entre países: CEPII (distancia, idioma, colonias), Hofstede (cultura),
regiones ONU, PBI per cápita (Banco Mundial) y stock de migrantes (ONU).
Además los reportes "What We Watched" de Netflix, que marcan qué títulos están disponibles en todo el mundo.
"""
import asyncio
from pathlib import Path

import httpx

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
FILES = {
    "netflix_countries.tsv": "https://www.netflix.com/tudum/top10/data/all-weeks-countries.tsv",
    "netflix_global.tsv": "https://www.netflix.com/tudum/top10/data/all-weeks-global.tsv",
    **{f"{n}.tsv.gz": f"https://datasets.imdbws.com/{n}.tsv.gz"
       for n in ["title.basics", "title.ratings"]},
    "dist_cepii.zip": "http://www.cepii.fr/distance/dist_cepii.zip",
    "geo_cepii.xls": "http://www.cepii.fr/distance/geo_cepii.xls",
    "hofstede.csv": "https://geerthofstede.com/wp-content/uploads/2016/08/6-dimensions-for-website-2015-08-16.csv",
    "iso_regions.csv": "https://raw.githubusercontent.com/lukes/ISO-3166-Countries-with-Regional-Codes/master/all/all.csv",
    "gdp_pc.json": "https://api.worldbank.org/v2/country/all/indicator/NY.GDP.PCAP.PP.CD?format=json&date=2023&per_page=400",
    "migrant_stock.xlsx": "https://www.un.org/development/desa/pd/sites/www.un.org.development.desa.pd/"
                          "files/undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx",
    # Netflix "What We Watched": horas por título y si está disponible en todo el mundo (semestral, desde 2023)
    **{f"engagement_{k}.xlsx": f"https://assets.ctfassets.net/4cd45et68cgf/{v}" for k, v in {
        "2023H1": "1HyknFM84ISQpeua6TjM7A/97a0a393098937a8f29c9d29c48dbfa8/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2023Jan-Jun.xlsx",
        "2023H2": "inuAnzotdsAEgbInGLzH5/1be323ba419b2af3a96bffa29acc31a3/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2023Jul-Dec.xlsx",
        "2024H1": "2PoZlfdc46dH2gQvI8eUzI/9db5840720c47acfcf7b89ffe2402860/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2024Jan-Jun.xlsx",
        "2024H2": "6XSmoEjBjVMPRtYybT9d1E/8c0b0b2645b8712d5597b0bdbe0d64e2/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2024Jul-Dec.xlsx",
        "2025H1": "mplcXj5ulHDfbCPCr0f0I/5dbb6ec09f03df89706476e380e9b8bd/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2025Jan-Jun.xlsx",
        "2025H2": "2vdDPGLKA0XX2cjF2APJFn/7f1c367b39ed73a6a588751d3c5d0252/"
                  "What_We_Watched_A_Netflix_Engagement_Report_2025Jul-Dec__6_.xlsx",
        "2026H1": "40WGcHJa9vRua31kU6Gbz5/43b15c7fbd6924392fc80e885839e39f/"
                  "Netflix-s_What_We_Watched_Report_2026Jan-Jun__1_.xlsx",
    }.items()},
}


async def fetch(client: httpx.AsyncClient, name: str, url: str) -> None:
    dest = RAW / name
    if dest.exists():
        print(f"ya existe {name}")
        return
    tmp = dest.with_suffix(".part")
    async with client.stream("GET", url) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            async for chunk in r.aiter_bytes(1 << 20):
                f.write(chunk)
    tmp.rename(dest)  # solo renombra si la descarga terminó: nunca queda un archivo a medias
    print(f"descargado {name} ({dest.stat().st_size / 1e6:.0f} MB)")


async def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0"}  # Netflix responde 403 sin User-Agent de navegador
    async with httpx.AsyncClient(headers=headers, timeout=None, follow_redirects=True) as client:
        await asyncio.gather(*(fetch(client, n, u) for n, u in FILES.items()))


if __name__ == "__main__":
    asyncio.run(main())

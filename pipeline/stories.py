"""Mapa de historias: huecos en el catálogo de películas de Netflix (alta demanda probada, baja oferta).

Porta el notebook de Colab (pruebas.json) al pipeline. Lee los reportes "What We Watched" de data/raw
(pipeline/download.py), cruza cada película con TMDB por título (caché en data/raw/tmdb_stories.json, reanudable),
agrupa las sinopsis en familias (embeddings + UMAP + HDBSCAN) y valida el índice de huecos en el tiempo:
backtest interno (corte 2023 → 2024) y holdout final (corte 2024 → 2025-26).

Salidas en data/processed/stories/: embudo, auditoría del cruce, validación, familias candidatas, figuras.
Auditoría manual: completá la columna "correcto" (S/N) de auditoria_cruce.csv y volvé a correr.
"""
import os, re, json, time, math, glob, warnings, unicodedata, difflib, datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import numpy as np
import pandas as pd
import httpx
import matplotlib
matplotlib.use('Agg')  # sin ventana: las figuras se guardan en OUT_DIR
import matplotlib.pyplot as plt
from tqdm.auto import tqdm

warnings.filterwarnings('ignore')
SEED = 42
rng = np.random.default_rng(SEED)

from tmdb import ROOT, RAW, api_key

RAW_DIR = str(RAW)
OUT_DIR = str(ROOT / 'data' / 'processed' / 'stories')
CACHE_PATH = str(RAW / 'tmdb_stories.json')   # aparte de tmdb.jsonl: este cruce es por título, no por tconst
os.makedirs(OUT_DIR, exist_ok=True)

# ---- TODOS los parámetros del método en un solo lugar. No tocarlos después de ver el holdout final. ----
P = dict(
    MODELO_EMB='all-MiniLM-L6-v2',
    USAR_TFIDF=False,            # solo para pruebas sin internet
    UMBRAL_VECINOS=0.52,         # similitud coseno para "historia parecida"
    MIN_COHORTE=25,              # tamaño mínimo para usar la mediana de una cohorte
    UMAP_N_NEIGHBORS=15, UMAP_DIM_CLUSTER=15,
    HDB_MIN_CLUSTER=15, HDB_MIN_SAMPLES=5, HDB_METODO='eom',
    MIN_N_FAMILIA=10,            # una familia necesita >= 10 títulos para ser candidata
    K_SHRINK=5,                  # contracción de la demanda hacia 0 (= mediana de su cohorte)
    PESOS=dict(demanda=0.5, baja_oferta=0.3, baja_saturacion=0.2),
    TOP_K=3,
    # Filtro de viabilidad (se define SOLO con datos de entrenamiento)
    MAX_PCT_FRANQUICIA=0.5,      # se descarta la familia si más de la mitad son franquicias/secuelas
    MAX_PRESUPUESTO_MEDIANO=80e6,
    MIN_COBERTURA_PRESUPUESTO=0.30,   # el criterio de presupuesto solo aplica si TMDB lo informa en >=30 %
    N_BOOT=5000, N_PERM=5000, N_SENS=500,
    MIN_TEST_FAM=5,
    TOL_FECHA_DIAS=14,
)
CALIDAD_ACEPTADA = ('alta', 'media')

# ============================================================
# 1. CARGA DE LOS REPORTES "WHAT WE WATCHED" (todos los semestres)
# ============================================================
def periodo_idx(p):
    a, h = p.split('H')
    return int(a) * 2 + int(h) - 1

def fin_periodo(p):
    a, h = p.split('H')
    return pd.Timestamp(int(a), 6, 30) if h == '1' else pd.Timestamp(int(a), 12, 31)

def parse_runtime(x):
    """Duración en minutos. Acepta '1:49', '1:49:00', datetime.time o timedelta."""
    if isinstance(x, datetime.time):
        return x.hour * 60 + x.minute
    if isinstance(x, datetime.timedelta):
        return x.total_seconds() / 60
    m = re.fullmatch(r'\s*(\d+):(\d{2})(?::\d{2})?\s*', str(x))
    return int(m[1]) * 60 + int(m[2]) if m else np.nan

def detectar_periodo(path):
    """Primero busca el texto 'January to June 2026' dentro de la hoja; si no, usa el nombre del archivo."""
    raw = pd.read_excel(path, sheet_name=0, header=None, nrows=8, engine='calamine')
    txt = ' '.join(str(v) for v in raw.values.ravel() if pd.notna(v))
    m = re.search(r'(January|July)\s+to\s+(June|December)\s+(20\d\d)', txt, re.I)
    if m:
        return f"{m[3]}H{1 if m[1].lower() == 'january' else 2}"
    m = re.search(r'(20\d\d)\D{0,3}(Jan|Jul)', os.path.basename(path), re.I)
    if m:
        return f"{m[1]}H{1 if m[2].lower() == 'jan' else 2}"
    raise ValueError(f'No pude detectar el semestre de {path}')

PATRON_TV = re.compile(r'(?::\s*(?:season|temporada)\s*\d+|limited series|miniseries|\bseason\s+\d+\b)', re.I)

def cargar_reporte(path):
    periodo = detectar_periodo(path)
    xl = pd.ExcelFile(path, engine='calamine')
    hojas_peli = [s for s in xl.sheet_names if re.search(r'movie|film', s, re.I)]
    solo_pelis = bool(hojas_peli)
    hoja = hojas_peli[0] if solo_pelis else ('Engagement' if 'Engagement' in xl.sheet_names else xl.sheet_names[0])
    raw = pd.read_excel(xl, sheet_name=hoja, header=None)
    h = next((i for i, r in raw.iterrows()
              if 'title' in [str(v).strip().lower() for v in r.values]
              and any('hours' in str(v).lower() for v in r.values)), None)
    if h is None:
        raise ValueError(f'Sin encabezado estándar en {path}')
    df = raw.iloc[h + 1:].copy()
    df.columns = [str(c).strip().lower() for c in raw.iloc[h].values]
    mapa = {}
    for c in df.columns:
        if c == 'title': mapa[c] = 'titulo_raw'
        elif 'available' in c: mapa[c] = 'disponible_global'
        elif 'release' in c: mapa[c] = 'estreno_netflix'
        elif 'hours' in c: mapa[c] = 'horas'
        elif 'runtime' in c: mapa[c] = 'runtime_raw'
        elif c == 'views': mapa[c] = 'vistas_rep'
    df = df.rename(columns=mapa)
    df = df[[c for c in ['titulo_raw', 'disponible_global', 'estreno_netflix', 'horas', 'runtime_raw', 'vistas_rep'] if c in df.columns]]
    df['periodo'] = periodo
    df['archivo'] = os.path.basename(path)
    df['solo_pelis_hoja'] = solo_pelis
    return df

archivos = sorted(glob.glob(os.path.join(RAW_DIR, 'engagement_*.xlsx')))
assert archivos, f'No hay reportes en {RAW_DIR}: correr pipeline/download.py'
por_periodo = {}
for f in archivos:
    d = cargar_reporte(f)
    p = d['periodo'].iloc[0]
    if p in por_periodo:
        print(f'⚠️ Semestre {p} duplicado ({os.path.basename(f)}): me quedo con el primero.')
        continue
    por_periodo[p] = d
PERIODOS = sorted(por_periodo, key=periodo_idx)
ESPERADOS = [f'{a}H{h}' for a in range(2023, 2027) for h in (1, 2)]
ESPERADOS = [p for p in ESPERADOS if periodo_idx(p) <= periodo_idx(PERIODOS[-1])]
faltan = [p for p in ESPERADOS if p not in PERIODOS]
print('Semestres cargados:', PERIODOS)
print('Semestres que FALTAN:', faltan if faltan else 'ninguno ✅')
if faltan:
    print('⚠️ Cada semestre faltante recorta las vistas de los estrenos de esa época. Cargalos si existen; si no, declaralo como limitación.')

raw_all = pd.concat(por_periodo.values(), ignore_index=True)
print(f'Filas leídas: {len(raw_all):,}')

# ============================================================
# 1.2 LIMPIEZA BÁSICA: filas basura, series, títulos bilingües, runtime
# ============================================================
n0 = len(raw_all)
df = raw_all.copy()
df['titulo_raw'] = df['titulo_raw'].astype(str).str.strip()
df['horas'] = pd.to_numeric(df['horas'], errors='coerce')
df['vistas_rep'] = pd.to_numeric(df['vistas_rep'], errors='coerce')

es_otros = df['titulo_raw'].str.fullmatch(r'Other (Movies|Shows)', case=False)
horas_other = df.loc[es_otros, 'horas'].sum()
es_nota = df['titulo_raw'].str.startswith('*') | (df['titulo_raw'].str.len() > 200) | df['horas'].isna() | df['titulo_raw'].isin(['nan', ''])
df = df[~es_otros & ~es_nota].copy()
n_basura = n0 - len(df)

# En reportes viejos (una sola hoja con series y películas) se filtran las series
df['es_serie'] = (~df['solo_pelis_hoja']) & df['titulo_raw'].str.contains(PATRON_TV)
n_series = int(df['es_serie'].sum())
df = df[~df['es_serie']].copy()

def separar_titulo(t):
    """Formato oficial: 'Título en inglés // Título original'. El inglés va PRIMERO."""
    partes = [p.strip() for p in str(t).split('//') if p.strip()]
    en = re.sub(r'\s*\((?:dubbed|subtitled|\d{4})[^)]*\)\s*$', '', partes[0], flags=re.I).strip()
    orig = partes[1] if len(partes) > 1 else ''
    return en, orig

tt = df['titulo_raw'].map(separar_titulo)
df['titulo_en'] = [t[0] for t in tt]
df['titulo_orig'] = [t[1] for t in tt]
df['runtime_min'] = df['runtime_raw'].map(parse_runtime) if 'runtime_raw' in df else np.nan
# 2023H1 no trae duración ni vistas: se toma la duración de Netflix del mismo título en otro reporte
df['runtime_min'] = df['runtime_min'].fillna(df.groupby('titulo_en')['runtime_min'].transform('median'))
df['estreno_netflix'] = pd.to_datetime(df.get('estreno_netflix'), errors='coerce')
df['anio_netflix'] = df['estreno_netflix'].dt.year
# Vistas reescaladas = horas / duración (la duración de NETFLIX, la misma con la que ellos definen "vistas")
df['vistas'] = np.where(df['runtime_min'] > 0, df['horas'] / (df['runtime_min'] / 60.0), df['vistas_rep'])
df['vistas'] = df['vistas'].fillna(df['vistas_rep'])
n_peliculas = len(df)
sin_vistas = df.loc[~(df['vistas'] > 0), 'periodo'].value_counts()
df = df[df['vistas'] > 0].copy()

print(f'Filas: {n0:,} → sin basura/"Other"/notas: {n0 - n_basura:,} → sin series (reportes viejos): {n_peliculas:,} '
      f'→ con vistas calculables: {len(df):,}')
print('Sin duración ni vistas (se descartan), por semestre:', sin_vistas.to_dict())
print(f'Horas agrupadas en "Other" (<50k views, no analizables): {horas_other:,.0f}')
print('Registros por semestre:'); print(df['periodo'].value_counts().sort_index().to_string())

# ============================================================
# 2. CRUCE CON TMDB (con verificación y caché versionado)
# ============================================================
TMDB_KEY = api_key()
SESION = httpx.Client()
if len(TMDB_KEY) > 40:  # token v4 (como en tmdb.py)
    SESION.headers['Authorization'] = f'Bearer {TMDB_KEY}'
    TMDB_PARAMS_BASE = {}
else:
    TMDB_PARAMS_BASE = {'api_key': TMDB_KEY}

def tmdb_get(ruta, **params):
    q = {**TMDB_PARAMS_BASE, **params}
    for intento in range(6):
        try:
            r = SESION.get('https://api.themoviedb.org/3' + ruta, params=q, timeout=20)
        except httpx.TransportError:
            time.sleep(1.5 * (intento + 1)); continue
        if r.status_code == 429:
            time.sleep(float(r.headers.get('Retry-After', 2)) + intento); continue
        if r.status_code == 404:
            return None
        if r.status_code >= 500:
            time.sleep(1.5 * (intento + 1)); continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f'TMDB no responde: {ruta}')

def norm(t):
    t = unicodedata.normalize('NFKD', str(t or '')).encode('ascii', 'ignore').decode().casefold()
    return re.sub(r'[\W_]+', '', t)

def similitud(consultas, m):
    ts = [norm(m.get('title')), norm(m.get('original_title'))]
    pares = [difflib.SequenceMatcher(None, q, t).ratio() for q in consultas for t in ts if q and t]
    return max(pares) if pares else 0.0

def detalle(tmdb_id):
    d = tmdb_get(f'/movie/{tmdb_id}', language='en-US', append_to_response='keywords')
    return d or {}

def runtime_compatible(rt_tmdb, rt_net):
    if not rt_tmdb or not rt_net or np.isnan(rt_net):
        return None
    return abs(rt_tmdb - rt_net) <= max(10, 0.15 * rt_net)

def buscar_en_tmdb(item):
    """item: dict(titulo_en, titulo_orig, anio, fin, runtime). Devuelve el mejor candidato con su calidad."""
    consultas_txt = [t for t in (item['titulo_en'], item['titulo_orig']) if t]
    consultas = [norm(t) for t in consultas_txt]
    fin = pd.Timestamp(item['fin'])
    anio = item['anio'] if item['anio'] is not None and not (isinstance(item['anio'], float) and np.isnan(item['anio'])) else None
    vistos, cands = set(), []

    def juntar(res):
        for m in res or []:
            if m['id'] in vistos:
                continue
            vistos.add(m['id'])
            f = pd.to_datetime(m.get('release_date') or None, errors='coerce')
            cands.append(dict(
                id=m['id'], sim=similitud(consultas, m), fecha=f,
                anio_tmdb=int(f.year) if pd.notna(f) else None,
                imposible=bool(pd.notna(f) and f > fin + pd.Timedelta(days=P['TOL_FECHA_DIAS'])),
                pop=m.get('popularity', 0) or 0))

    for q in consultas_txt:
        if anio:
            r = tmdb_get('/search/movie', query=q, language='en-US', include_adult='false', primary_release_year=int(anio))
            juntar(r['results'] if r else [])
        r = tmdb_get('/search/movie', query=q, language='en-US', include_adult='false')
        juntar(r['results'] if r else [])
        if any(c['sim'] >= 0.92 and not c['imposible'] and anio and c['anio_tmdb'] and abs(c['anio_tmdb'] - anio) <= 1 for c in cands):
            break

    posibles = [c for c in cands if not c['imposible']]
    n_imposibles = len(cands) - len(posibles)
    if not posibles:
        return dict(match_quality='sin_resultado', n_candidatos=len(cands), n_imposibles=n_imposibles)

    for c in posibles:
        c['exacto'] = c['sim'] >= 0.92
        c['anio_ok'] = bool(anio and c['anio_tmdb'] and abs(c['anio_tmdb'] - anio) <= 1)
    posibles.sort(key=lambda c: (c['exacto'], c['anio_ok'], c['sim'], math.log1p(c['pop'])), reverse=True)
    exactos = [c for c in posibles if c['exacto']]

    det, elegido = None, posibles[0]
    # Desempate: varios títulos exactos y sin año confiable -> mirar cuál tiene la duración más parecida
    if len(exactos) > 1 and not (elegido['anio_ok']) and not np.isnan(item['runtime'] if item['runtime'] is not None else np.nan):
        mejor, mejor_dif = None, 1e9
        for c in exactos[:3]:
            d = detalle(c['id'])
            dif = abs((d.get('runtime') or 0) - item['runtime']) if d.get('runtime') else 1e9
            if dif < mejor_dif:
                mejor, mejor_dif, det = c, dif, d
        if mejor is not None:
            elegido = mejor
    if det is None or det.get('id') != elegido['id']:
        det = detalle(elegido['id'])

    if not elegido['exacto']:
        calidad = 'baja'
    elif anio:
        if elegido['anio_ok']:
            calidad = 'alta'
        elif elegido['anio_tmdb'] and elegido['anio_tmdb'] < anio:
            calidad = 'media'       # estreno en cine anterior a la fecha de Netflix: plausible
        else:
            calidad = 'baja'
    else:
        calidad = 'media'           # título exacto, sin año de Netflix para verificar
    rt_ok = runtime_compatible(det.get('runtime'), item['runtime'])
    if rt_ok is False:
        calidad = {'alta': 'media', 'media': 'baja'}.get(calidad, calidad)

    kws = [k['name'] for k in (det.get('keywords') or {}).get('keywords', [])]
    return dict(
        match_quality=calidad, runtime_ok=rt_ok, n_candidatos=len(cands), n_imposibles=n_imposibles, sim=elegido['sim'],
        tmdb_id=det.get('id'), tmdb_title=det.get('title'), tmdb_release_date=det.get('release_date'),
        sinopsis=det.get('overview'), keywords=kws, generos=[g['name'] for g in det.get('genres', [])],
        idioma=det.get('original_language'), paises=[c.get('iso_3166_1') for c in det.get('production_countries', [])],
        runtime_tmdb=det.get('runtime'), rating=det.get('vote_average'), votos=det.get('vote_count'),
        presupuesto=(det.get('budget') or None),
        coleccion=bool(det.get('belongs_to_collection')),
        productoras=[c['name'] for c in det.get('production_companies', [])])

def cargar_cache(path):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}

def guardar_cache(cache, path):
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(cache, f)
    os.replace(tmp, path)

# Consultas únicas: (título inglés, título original, año Netflix). La restricción de fecha usa el PRIMER semestre donde aparece.
df['idx_periodo'] = df['periodo'].map(periodo_idx)
primero = df.groupby(['titulo_en', 'titulo_orig', 'anio_netflix'], dropna=False).agg(
    primer_periodo=('periodo', lambda s: min(s, key=periodo_idx)),
    runtime=('runtime_min', 'median')).reset_index()
primero['fin'] = primero['primer_periodo'].map(fin_periodo)

def clave(r):
    a = '' if pd.isna(r['anio_netflix']) else int(r['anio_netflix'])
    return f"{r['titulo_en']}|{r['titulo_orig'] or ''}|{a}|{r['primer_periodo']}"
primero['clave'] = primero.apply(clave, axis=1)

cache = cargar_cache(CACHE_PATH)
pend = [r for _, r in primero.iterrows() if r['clave'] not in cache]
print(f'Consultas únicas: {len(primero):,} | ya en caché: {len(primero) - len(pend):,} | pendientes: {len(pend):,}')

def tarea(r):
    item = dict(titulo_en=r['titulo_en'], titulo_orig=r['titulo_orig'],
                anio=None if pd.isna(r['anio_netflix']) else int(r['anio_netflix']),
                fin=r['fin'], runtime=r['runtime'])
    try:
        return r['clave'], buscar_en_tmdb(item)
    except Exception as e:            # los errores NO se guardan en el caché: se reintentan en la próxima corrida
        return r['clave'], {'_error': str(e)}

if pend:
    errores, muestras = 0, []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(tarea, r) for r in pend]
        for i, fu in enumerate(tqdm(as_completed(futs), total=len(futs), desc='TMDB')):
            k, res = fu.result()
            if '_error' in res:
                errores += 1
                if len(muestras) < 3: muestras.append(res['_error'])
            else:
                cache[k] = res
            if (i + 1) % 500 == 0:
                guardar_cache(cache, CACHE_PATH)
    guardar_cache(cache, CACHE_PATH)
    print(f'Listo. Errores a reintentar (volvé a correr el script (sigue desde el caché)): {errores}')
    if muestras: print('Ejemplos de error:', muestras)
    assert errores < 0.02 * len(pend), 'Demasiados errores contra TMDB: revisá la API key / la conexión y volvé a correr el script (sigue desde el caché).'

# ============================================================
# 2.2 CALIDAD DEL CRUCE + AUDITORÍA MANUAL
# ============================================================
reg = pd.DataFrame([{**cache[k], 'clave': k} for k in primero['clave'] if k in cache])
reg = primero.merge(reg, on='clave', how='left')
reg['match_quality'] = reg['match_quality'].fillna('sin_cache')
calidad = reg['match_quality'].value_counts()
print('Calidad del cruce (consultas únicas):'); print((calidad / len(reg) * 100).round(1).astype(str).add(' %').to_string())
print('Candidatos descartados por estrenarse DESPUÉS del período del reporte:', int(reg['n_imposibles'].fillna(0).sum()))
print('Duración TMDB incompatible con la de Netflix:', int((reg['runtime_ok'] == False).sum()))

# 100 cruces al azar para revisar a mano: 50 'alta' y 50 'media'/'baja'
aud = pd.concat([
    reg[reg.match_quality == 'alta'].sample(min(50, (reg.match_quality == 'alta').sum()), random_state=SEED),
    reg[reg.match_quality.isin(['media', 'baja'])].sample(min(50, reg.match_quality.isin(['media', 'baja']).sum()), random_state=SEED)])
aud = aud[['titulo_en', 'titulo_orig', 'anio_netflix', 'tmdb_title', 'tmdb_release_date', 'match_quality', 'tmdb_id']].copy()
aud['url_tmdb'] = 'https://www.themoviedb.org/movie/' + aud['tmdb_id'].astype('Int64').astype(str)
aud['correcto'] = ''   # <-- completá S / N a mano
AUD_PATH = os.path.join(OUT_DIR, 'auditoria_cruce.csv')
if not os.path.exists(AUD_PATH):
    aud.to_csv(AUD_PATH, index=False)
    print('Guardé', AUD_PATH, '→ completá la columna "correcto" con S/N y volvé a correr el script.')

# 2.3 Precisión medida de la auditoría (se calcula cuando el CSV tiene al menos 20 filas S/N)
a = pd.read_csv(AUD_PATH)
a = a[a['correcto'].astype(str).str.upper().isin(['S', 'N'])]
if len(a) >= 20:
    def wilson(k, n, z=1.96):
        p = k / n
        c = (p + z * z / (2 * n)) / (1 + z * z / n)
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        return c - h, c + h
    for q, g in a.groupby('match_quality'):
        k = (g['correcto'].str.upper() == 'S').sum()
        lo, hi = wilson(k, len(g))
        print(f'Precisión de cruces "{q}": {k}/{len(g)} = {k/len(g):.0%} (IC95 % {lo:.0%}–{hi:.0%})')
else:
    print('Todavía no completaste la auditoría (necesito al menos 20 filas con S/N). Seguimos igual, pero reportá la precisión en la presentación cuando la tengas.')

# ============================================================
# 3. TABLA DE REGISTROS Y TABLA POR TÍTULO (tmdb_id)
# ============================================================
rec = df.copy()
rec['clave'] = rec.merge(primero[['titulo_en', 'titulo_orig', 'anio_netflix', 'clave']],
                         on=['titulo_en', 'titulo_orig', 'anio_netflix'], how='left')['clave'].values
rec = rec.merge(reg.drop(columns=['titulo_en', 'titulo_orig', 'anio_netflix', 'primer_periodo', 'runtime', 'fin']),
                on='clave', how='left')
rec['tiene_match'] = rec['match_quality'].isin(CALIDAD_ACEPTADA) & rec['tmdb_id'].notna()
rec['tiene_sinopsis'] = rec['sinopsis'].fillna('').str.strip().str.len() > 15
rec['tiene_keywords'] = rec['keywords'].apply(lambda x: isinstance(x, list) and len(x) > 0)

# Alerta de falsos cruces: un mismo tmdb_id para varios títulos distintos de Netflix dentro de un semestre
dup = rec[rec.tiene_match].groupby(['tmdb_id', 'periodo'])['titulo_raw'].nunique()
print(f'tmdb_id con más de un título de Netflix en el mismo semestre (revisar): {(dup > 1).sum()}')

valid = rec[rec.tiene_match].copy()
V = valid.groupby(['tmdb_id', 'periodo'])['vistas'].sum().unstack()
V.columns = ['v_' + c for c in V.columns]
for p in PERIODOS:
    if 'v_' + p not in V:
        V['v_' + p] = np.nan

meta = valid.groupby('tmdb_id').agg(
    titulo=('tmdb_title', 'first'), titulo_netflix=('titulo_raw', 'first'),
    sinopsis=('sinopsis', 'first'), keywords=('keywords', 'first'), generos=('generos', 'first'),
    idioma=('idioma', 'first'), paises=('paises', 'first'), runtime_tmdb=('runtime_tmdb', 'first'),
    rating=('rating', 'first'), votos=('votos', 'first'), presupuesto=('presupuesto', 'first'),
    coleccion=('coleccion', 'first'), productoras=('productoras', 'first'),
    tmdb_release_date=('tmdb_release_date', 'first'), estreno_netflix=('estreno_netflix', 'min'),
    disponible_global=('disponible_global', lambda s: 'Yes' if (s.astype(str).str.strip().str.lower() == 'yes').any() else 'No'),
    n_semestres=('periodo', 'nunique'), calidad_cruce=('match_quality', lambda s: 'alta' if (s == 'alta').any() else 'media'))
T = meta.join(V).reset_index()

fecha = pd.to_datetime(T['tmdb_release_date'], errors='coerce').fillna(pd.to_datetime(T['estreno_netflix'], errors='coerce'))
T['fecha_estreno'] = fecha
T['anio'] = fecha.dt.year
T['sem_estreno'] = np.where(fecha.dt.month <= 6, fecha.dt.year.astype('Int64').astype(str) + 'H1', fecha.dt.year.astype('Int64').astype(str) + 'H2')
T.loc[fecha.isna(), 'sem_estreno'] = np.nan
T['sinopsis_ok'] = T['sinopsis'].fillna('').str.strip().str.len() > 15
T['es_franquicia'] = T['coleccion'].fillna(False) | T['keywords'].apply(lambda k: isinstance(k, list) and 'sequel' in k)
T['es_original_netflix'] = T['productoras'].apply(lambda l: isinstance(l, list) and any('netflix' in x.lower() for x in l))
T['es_documental'] = T['generos'].apply(lambda g: isinstance(g, list) and 'Documentary' in g)
T['presupuesto'] = pd.to_numeric(T['presupuesto'], errors='coerce')

# ---- EMBUDO COMPLETO (nada se pierde sin decirlo) ----
sin_fecha = T['anio'].isna()
embudo = pd.DataFrame([
    ('Filas leídas (película × semestre)', n0),
    ('− basura, "Other" y notas al pie', -n_basura),
    ('− series (reportes viejos)', -n_series),
    ('− sin duración ni vistas (no se pueden calcular vistas)', -int(sin_vistas.sum())),
    ('Registros de películas', len(df)),
    ('Registros con cruce TMDB alta/media', int(rec.tiene_match.sum())),
    ('Películas únicas (tmdb_id)', len(T)),
    ('− sin sinopsis válida', -int((~T.sinopsis_ok).sum())),
    ('− sin año de estreno (ni TMDB ni Netflix)', -int((sin_fecha & T.sinopsis_ok).sum())),
], columns=['paso', 'n'])
T = T[T.sinopsis_ok & ~sin_fecha].reset_index(drop=True)
embudo.loc[len(embudo)] = ('Películas analizables', len(T))
print(embudo.to_string(index=False))
embudo.to_csv(os.path.join(OUT_DIR, 'embudo.csv'), index=False)

# Cobertura sobre vistas
tot_v = rec['vistas'].sum()
print(f"Cruces alta/media cubren {rec.loc[rec.tiene_match, 'vistas'].sum() / tot_v:.1%} de las vistas (dato del cruce, no de la precisión).")

# ============================================================
# 4. EDA EN CRUDO (para la slide de hallazgos)
# ============================================================
fig, ax = plt.subplots(2, 2, figsize=(14, 10))
vp = rec['vistas'][rec['vistas'] > 0]
ax[0, 0].hist(np.log10(vp), bins=45, color='#b20710', alpha=.85)
ax[0, 0].axvline(np.log10(vp.median()), color='k', ls='--', label=f'Mediana: {vp.median():,.0f}')
ax[0, 0].set(title='Distribución de vistas (log10)', xlabel='log10(vistas)  [5=100k · 6=1M · 7=10M · 8=100M]', ylabel='registros')
ax[0, 0].legend()

tm = rec[rec.tiene_match]
por_idioma = (tm.groupby('idioma').agg(n=('titulo_raw', 'size'), sin_kw=('tiene_keywords', lambda s: (1 - s.mean()) * 100),
                                      sin_sin=('tiene_sinopsis', lambda s: (1 - s.mean()) * 100)).query('n >= 150').sort_values('n', ascending=False).head(10))
x = np.arange(len(por_idioma))
ax[0, 1].bar(x - .2, por_idioma['sin_kw'], .4, label='sin keywords', color='#d97706')
ax[0, 1].bar(x + .2, por_idioma['sin_sin'], .4, label='sin sinopsis', color='#333333')
ax[0, 1].set_xticks(x, por_idioma.index)
ax[0, 1].set(title='Faltantes por idioma original (% de registros)', ylabel='%'); ax[0, 1].legend()

orden = ['alta', 'media', 'baja', 'sin_resultado']
ax[1, 0].bar(orden, [calidad.get(o, 0) / len(reg) * 100 for o in orden], color=['#059669', '#d97706', '#b20710', '#999999'])
ax[1, 0].set(title='Calidad del cruce con TMDB (% de consultas únicas)', ylabel='%')

v_ord = T[[c for c in T.columns if c.startswith('v_')]].sum(axis=1).sort_values(ascending=False)
ax[1, 1].plot(np.arange(1, len(v_ord) + 1) / len(v_ord) * 100, v_ord.cumsum() / v_ord.sum() * 100, color='#b20710')
ax[1, 1].set(title='Concentración de la demanda', xlabel='% de películas (de más a menos vistas)', ylabel='% acumulado de vistas')
plt.tight_layout(); plt.savefig(os.path.join(OUT_DIR, 'fig1_eda.png'), dpi=300)

vt = T[[c for c in T.columns if c.startswith('v_')]].sum(axis=1)
print(f"Top 10 % de las películas concentra {vt.sort_values(ascending=False).head(len(vt)//10).sum() / vt.sum():.0%} de las vistas.")
print('Películas por año de estreno (últimos 6):'); print(T['anio'].value_counts().sort_index().tail(6).to_string())

# ============================================================
# 5. EMBEDDINGS (se calculan una sola vez: es texto, no usa vistas, no hay fuga)
# ============================================================
def armar_texto(r):
    kws = r['keywords'] if isinstance(r['keywords'], list) else []
    s = str(r['sinopsis']).strip()
    return f"{s} Themes and keywords: {', '.join(kws)}." if kws else s

T['texto'] = T.apply(armar_texto, axis=1)

def embed_textos(textos):
    if P['USAR_TFIDF']:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import TruncatedSVD
        from sklearn.preprocessing import normalize
        X = TfidfVectorizer(max_features=6000, stop_words='english').fit_transform(textos)
        return normalize(TruncatedSVD(64, random_state=SEED).fit_transform(X)).astype(np.float32)
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(P['MODELO_EMB'])
    return m.encode(textos, batch_size=64, show_progress_bar=True, normalize_embeddings=True).astype(np.float32)

EMB = embed_textos(T['texto'].tolist())
print('Embeddings:', EMB.shape)

# ============================================================
# 6. FUNCIONES DEL MÉTODO (una sola función corre tanto el backtest como el holdout final)
# ============================================================
from scipy import stats
import umap, hdbscan

def grupo_epoca(anio, sem, corte):
    if anio >= corte - 1: return sem              # semestre de estreno (4 cohortes)
    if anio >= corte - 4: return f'y{int(anio)}'  # año de estreno
    return 'catalogo'

def ajustar_demanda(d, col, gcol, minimo):
    """log(vistas) menos la mediana de su cohorte (cohorte × disponibilidad global; si es chica, se relaja)."""
    med = pd.Series(np.nan, index=d.index)
    for cols in ([gcol, 'disponible_global'], [gcol], ['disponible_global'], []):
        if cols:
            n = d.groupby(cols)[col].transform('size'); m = d.groupby(cols)[col].transform('median')
        else:
            n = pd.Series(len(d), index=d.index); m = pd.Series(d[col].median(), index=d.index)
        usa = med.isna() & (n >= minimo)
        med[usa] = m[usa]
    return d[col] - med

def minmax(s):
    return (s - s.min()) / (s.max() - s.min() + 1e-9)

def contar_vecinos(E_ref, E_q, umbral, mask_ref, mismo_conjunto, chunk=1500):
    dens = np.zeros(len(E_q), dtype=int); rec_ = np.zeros(len(E_q), dtype=int)
    for i in range(0, len(E_q), chunk):
        S = E_q[i:i + chunk] @ E_ref.T
        if mismo_conjunto:
            S[np.arange(S.shape[0]), np.arange(i, i + S.shape[0])] = -1
        nb = S >= umbral
        dens[i:i + chunk] = nb.sum(1); rec_[i:i + chunk] = (nb & mask_ref[None, :]).sum(1)
    return dens, rec_

def boot_mediana(x, n=2000):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) == 0: return (np.nan, np.nan)
    b = np.median(rng.choice(x, size=(n, len(x))), axis=1)
    return tuple(np.percentile(b, [2.5, 97.5]))

def boot_dif_medianas(a, b, n):
    a = np.asarray(a, float); b = np.asarray(b, float)
    a = a[~np.isnan(a)]; b = b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2: return (np.nan, np.nan)
    d = np.median(rng.choice(a, (n, len(a))), 1) - np.median(rng.choice(b, (n, len(b))), 1)
    return tuple(np.percentile(d, [2.5, 97.5]))

def resumen_estrategia(nombre, te, mask):
    g = te[mask]
    if len(g) == 0:
        return dict(estrategia=nombre, n=0)
    aj = g['demanda_aj'].dropna()
    sin_top = g.sort_values('v_test', ascending=False).iloc[1:]
    lo, hi = boot_mediana(g['demanda_aj'])
    return dict(estrategia=nombre, n=len(g), mediana_vistas=g['v_test'].median(),
                mediana_dem_aj=aj.median(), ic95_lo=lo, ic95_hi=hi,
                pct_sobre_cohorte=(aj > 0).mean() * 100,
                mediana_vistas_sin_top1=sin_top['v_test'].median() if len(sin_top) else np.nan,
                mediana_dem_aj_sin_top1=sin_top['demanda_aj'].median() if len(sin_top) else np.nan)

def correr(nombre, corte_estreno, periodo_corte, ventana, test_hasta):
    print(f'\n{"=" * 78}\n  {nombre}: entrena con estrenos ≤{corte_estreno} y reportes ≤{periodo_corte}; '
          f'valida con estrenos de {corte_estreno + 1}' + (f'–{test_hasta}' if test_hasta > corte_estreno + 1 else '') + f' y los {ventana} semestre(s) siguientes\n{"=" * 78}')
    ic = periodo_idx(periodo_corte)
    p_tr = [p for p in PERIODOS if periodo_idx(p) <= ic]
    p_te = [p for p in PERIODOS if ic < periodo_idx(p) <= ic + ventana]
    if periodo_corte not in PERIODOS or not p_te:
        print('⚠️ Faltan reportes para esta corrida; se omite.'); return None
    W = T.copy()
    W['v_train'] = W[['v_' + p for p in p_tr]].fillna(0).sum(axis=1).replace(0, np.nan)
    W['v_test'] = W[['v_' + p for p in p_te]].fillna(0).sum(axis=1).replace(0, np.nan)
    m_tr = (W.anio <= corte_estreno) & W.v_train.notna()
    m_te = (W.anio > corte_estreno) & (W.anio <= test_hasta) & W.v_test.notna()
    tr, te = W[m_tr].copy(), W[m_te].copy()
    Etr, Ete = EMB[tr.index.values], EMB[te.index.values]
    print(f'Train: {len(tr):,} películas | Test: {len(te):,} películas | semestres train {p_tr[0]}–{p_tr[-1]}, test {p_te[0]}–{p_te[-1]}')

    # --- Demanda ajustada (train usa SOLO reportes ≤ corte) ---
    tr['grupo'] = [grupo_epoca(a, s, corte_estreno) for a, s in zip(tr.anio, tr.sem_estreno)]
    tr['log_v'] = np.log10(tr.v_train)
    tr['demanda_aj'] = ajustar_demanda(tr, 'log_v', 'grupo', P['MIN_COHORTE'])
    te['grupo'] = te['sem_estreno']
    te['log_v'] = np.log10(te.v_test)
    te['demanda_aj'] = ajustar_demanda(te, 'log_v', 'grupo', P['MIN_COHORTE'])

    # --- Features de oferta por título: densidad semántica y saturación reciente ---
    reciente = (tr.anio >= corte_estreno - 1).values
    tr['densidad_vecinos'], vr = contar_vecinos(Etr, Etr, P['UMBRAL_VECINOS'], reciente, True)
    tr['saturacion_reciente'] = np.where(tr.densidad_vecinos > 0, vr / tr.densidad_vecinos.clip(lower=1), 0.0)

    # --- Mapa y familias (todo ajustado SOLO con train) ---
    red15 = umap.UMAP(n_neighbors=P['UMAP_N_NEIGHBORS'], n_components=P['UMAP_DIM_CLUSTER'], min_dist=0.0,
                      metric='cosine', random_state=SEED).fit(Etr)
    Z15 = red15.embedding_
    clus = hdbscan.HDBSCAN(min_cluster_size=P['HDB_MIN_CLUSTER'], min_samples=P['HDB_MIN_SAMPLES'], metric='euclidean',
                           cluster_selection_method=P['HDB_METODO'], prediction_data=True).fit(Z15)
    tr['familia'] = clus.labels_
    n_fam = len(set(clus.labels_)) - (1 if -1 in clus.labels_ else 0)
    print(f'Familias: {n_fam} | ruido: {(tr.familia == -1).mean():.1%}')
    red2 = umap.UMAP(n_neighbors=20, n_components=2, min_dist=0.1, metric='cosine', random_state=SEED).fit(Etr)
    tr['umap_x'], tr['umap_y'] = red2.embedding_[:, 0], red2.embedding_[:, 1]

    # --- Tabla de familias ---
    f = tr[tr.familia >= 0]
    def kw_top(s):
        c = Counter(k for l in s if isinstance(l, list) for k in l); return ', '.join(k for k, _ in c.most_common(6))
    fam = f.groupby('familia').agg(
        n_total=('tmdb_id', 'size'),
        n_estrenos_recientes=('anio', lambda s: (s >= corte_estreno - 1).sum()),
        dem_media=('demanda_aj', 'mean'), dem_mediana=('demanda_aj', 'median'),
        mediana_vistas_train=('v_train', 'median'),
        pct_franquicia=('es_franquicia', 'mean'), pct_original_netflix=('es_original_netflix', 'mean'),
        pct_documental=('es_documental', 'mean'),
        cobertura_presupuesto=('presupuesto', lambda s: s.notna().mean()),
        presupuesto_mediano=('presupuesto', 'median'),
        keywords_top=('keywords', kw_top),
        ejemplos=('v_train', lambda s: ' | '.join(f.loc[s.sort_values(ascending=False).index[:3], 'titulo']))).reset_index()
    fam['pct_reciente'] = fam.n_estrenos_recientes / fam.n_total
    k = P['K_SHRINK']
    fam['dem_contraida'] = fam.dem_media * fam.n_total / (fam.n_total + k)     # evita que familias chicas ganen por azar

    cand = fam[(fam.n_total >= P['MIN_N_FAMILIA']) & (fam.dem_contraida > 0)].copy()

    def indice(c, w):
        return (w['demanda'] * minmax(c.dem_contraida) + w['baja_oferta'] * (1 - minmax(np.log1p(c.n_total)))
                + w['baja_saturacion'] * (1 - minmax(c.pct_reciente)))
    cand['indice_hueco'] = indice(cand, P['PESOS'])
    cand = cand.sort_values('indice_hueco', ascending=False).reset_index(drop=True)

    # Estabilidad frente a los pesos (los pesos son una decisión, no un dato)
    cuenta = Counter()
    for _ in range(P['N_SENS']):
        w = dict(zip(['demanda', 'baja_oferta', 'baja_saturacion'], rng.dirichlet([1, 1, 1])))
        top = cand.assign(ix=indice(cand, w)).sort_values('ix', ascending=False).head(P['TOP_K'])['familia']
        cuenta.update(top)
    sens = pd.DataFrame({'familia': list(cuenta), 'pct_en_top': [v / P['N_SENS'] * 100 for v in cuenta.values()]})
    sens = sens.merge(cand[['familia', 'indice_hueco']], on='familia').sort_values('pct_en_top', ascending=False)

    # --- Filtro de viabilidad con reglas explícitas ---
    def viable(r):
        if r.pct_franquicia > P['MAX_PCT_FRANQUICIA']: return False
        if r.cobertura_presupuesto >= P['MIN_COBERTURA_PRESUPUESTO'] and r.presupuesto_mediano > P['MAX_PRESUPUESTO_MEDIANO']: return False
        return True
    cand['viable'] = cand.apply(viable, axis=1)
    K = P['TOP_K']
    top_gap = list(cand.head(K).familia)
    top_viables = list(cand[cand.viable].head(K).familia)
    top_dem = list(cand.sort_values('dem_contraida', ascending=False).head(K).familia)

    # --- Asignación de los estrenos nuevos: misma geometría que el entrenamiento (sin umbral arbitrario) ---
    Z15_te = red15.transform(Ete)
    lab_te, _ = hdbscan.approximate_predict(clus, Z15_te)
    te['familia'] = lab_te

    # --- Baselines ---
    gen = tr.explode('generos').dropna(subset=['generos']).groupby('generos')['demanda_aj'].agg(['count', 'median']).query('count >= 20')
    genero_top = gen['median'].idxmax() if len(gen) else None
    masks = {
        f'Top {K} huecos (índice)': te.familia.isin(top_gap),
        f'Top {K} huecos VIABLES (recomendación)': te.familia.isin(top_viables),
        f'Top {K} por demanda sola (sin oferta)': te.familia.isin(top_dem),
        f'Baseline género más visto ({genero_top})': te.generos.apply(lambda g: isinstance(g, list) and genero_top in g),
        'Baseline franquicias / secuelas': te.es_franquicia,
    }
    masks['Top huecos SIN franquicias'] = masks[f'Top {K} huecos (índice)'] & ~te.es_franquicia
    tabla = [resumen_estrategia(n, te, m) for n, m in masks.items()]
    tabla.append(resumen_estrategia('Resto (fuera del Top huecos)', te, ~masks[f'Top {K} huecos (índice)']))
    tabla.append(resumen_estrategia('Todos los estrenos del test', te, pd.Series(True, index=te.index)))
    tabla = pd.DataFrame(tabla)

    # --- Pruebas estadísticas ---
    elegibles = list(cand.familia)
    lab = te['familia'].values; aj_te = te['demanda_aj'].values

    def stat(m):
        m = np.asarray(m)
        return np.nanmedian(aj_te[m]) - np.nanmedian(aj_te[~m]) if m.sum() >= 1 and (~m).sum() >= 1 else np.nan

    if len(elegibles) < 2 * K:
        print(f'⚠️ Solo {len(elegibles)} familias candidatas: la prueba de permutación no es informativa (con K={K} casi todas las elecciones coinciden).')
    perm_dist = np.array([stat(np.isin(lab, rng.choice(elegibles, K, replace=False))) for _ in range(P['N_PERM'])]) if len(elegibles) >= K else np.array([])
    tests = {}
    for nombre_m in (f'Top {K} huecos (índice)', f'Top {K} huecos VIABLES (recomendación)'):
        m = masks[nombre_m].values
        a, b = te.loc[m, 'demanda_aj'].dropna(), te.loc[~m, 'demanda_aj'].dropna()
        obs = stat(m)
        valid_perm = perm_dist[~np.isnan(perm_dist)]
        tests[nombre_m] = dict(
            n=int(m.sum()), dif_mediana_aj=obs,
            ic95_dif=boot_dif_medianas(a, b, P['N_BOOT']),
            p_mannwhitney=stats.mannwhitneyu(a, b, alternative='greater').pvalue if len(a) >= 2 and len(b) >= 2 else np.nan,
            p_permutacion=(np.sum(valid_perm >= obs) + 1) / (len(valid_perm) + 1) if len(valid_perm) and not np.isnan(obs) else np.nan,
            azar_mediana=np.nanmedian(valid_perm) if len(valid_perm) else np.nan)

    # Spearman por familia: ¿el índice (train) ordena a las familias en el test?
    ft = te[te.familia >= 0].groupby('familia').agg(n_test=('tmdb_id', 'size'), dem_test=('demanda_aj', 'mean')).reset_index()
    ft = ft[ft.n_test >= P['MIN_TEST_FAM']].merge(cand[['familia', 'indice_hueco', 'dem_contraida']], on='familia')
    rho = stats.spearmanr(ft.indice_hueco, ft.dem_test) if len(ft) >= 5 else None

    # Sensibilidad a asignar por centroide con umbral fijo (así lo hacía la v1)
    cent = np.vstack([Etr[(tr.familia == fid).values].mean(0) for fid in elegibles]); cent /= np.linalg.norm(cent, axis=1, keepdims=True)
    S = Ete @ cent.T
    umbrales = []
    for thr in (0.40, 0.48, 0.55):
        asig = np.where(S.max(1) >= thr, np.array(elegibles)[S.argmax(1)], -1)
        m = np.isin(asig, top_gap)
        umbrales.append(dict(umbral=thr, n=int(m.sum()), mediana_dem_aj=np.nanmedian(aj_te[m]) if m.any() else np.nan,
                             mediana_dem_aj_resto=np.nanmedian(aj_te[~m])))
    umbrales = pd.DataFrame(umbrales)

    print('\n--- Familias candidatas (Top 8 por índice; n_total = tamaño de la familia, n_rec = estrenos recientes) ---')
    cols = ['familia', 'n_total', 'n_estrenos_recientes', 'dem_media', 'dem_contraida', 'indice_hueco', 'viable', 'pct_franquicia', 'presupuesto_mediano', 'keywords_top']
    print(cand[cols].head(8).round(3).to_string(index=False))
    print('\n--- Resultado en test ---'); print(tabla.round(3).to_string(index=False))
    print('\n--- Pruebas estadísticas ---')
    for k_, v_ in tests.items():
        print(f'{k_}: n={v_["n"]} | dif. mediana dem. ajustada={v_["dif_mediana_aj"]:.3f} (IC95 % {v_["ic95_dif"][0]:.3f}; {v_["ic95_dif"][1]:.3f}) '
              f'| p Mann-Whitney={v_["p_mannwhitney"]:.3f} | p permutación={v_["p_permutacion"]:.3f} | familias al azar: {v_["azar_mediana"]:.3f}')
    if rho is not None:
        print(f'Spearman índice(train) vs demanda en test por familia (n={len(ft)} familias): ρ={rho.statistic:.2f}, p={rho.pvalue:.3f}')
    print('\n--- Sensibilidad al umbral de asignación por centroide ---'); print(umbrales.round(3).to_string(index=False))
    print('\n--- Estabilidad del Top frente a pesos aleatorios ---'); print(sens.head(6).round(1).to_string(index=False))
    return dict(nombre=nombre, tr=tr, te=te, fam=fam, cand=cand, tabla=tabla, tests=tests, sens=sens, rho=rho, ft=ft,
                umbrales=umbrales, perm=perm_dist, top_gap=top_gap, top_viables=top_viables, top_dem=top_dem, masks=masks)

# ============================================================
# 7. BACKTEST INTERNO (sirve para diseñar y revisar el método; NO es el resultado final)
# ============================================================
RES_A = correr('BACKTEST A', corte_estreno=2023, periodo_corte='2023H2', ventana=2, test_hasta=2024)

# ============================================================
# 8. HOLDOUT FINAL (2025–2026). Se mira UNA vez: si cambiás parámetros después de esto, el resultado deja de ser válido.
# ============================================================
# Corte = último semestre disponible ≤ 2024H2; la ventana de test llega hasta el último reporte cargado.
_cands = [p for p in PERIODOS if periodo_idx(p) <= periodo_idx('2024H2')]
assert _cands, 'No hay reportes ≤ 2024H2 para entrenar.'
CORTE_B = _cands[-1]
VENTANA_B = periodo_idx(PERIODOS[-1]) - periodo_idx(CORTE_B)
if CORTE_B != '2024H2':
    print(f'⚠️ Falta 2024H2: el corte pasa a {CORTE_B}. Los estrenos del segundo semestre de 2024 quedan sin vistas observadas (declaralo como limitación).')
RES_B = correr('HOLDOUT FINAL', corte_estreno=2024, periodo_corte=CORTE_B, ventana=VENTANA_B, test_hasta=2026)
assert RES_B is not None, 'No hay reportes posteriores al corte para validar.'
for nm, r in (('backtest_A', RES_A), ('holdout_B', RES_B)):
    if r is None: continue
    r['tabla'].to_csv(os.path.join(OUT_DIR, f'validacion_{nm}.csv'), index=False)
    r['cand'].to_csv(os.path.join(OUT_DIR, f'familias_candidatas_{nm}.csv'), index=False)
    r['sens'].to_csv(os.path.join(OUT_DIR, f'sensibilidad_pesos_{nm}.csv'), index=False)

# ============================================================
# 9. LOS ESTRENOS QUE "VALIDAN" — revisá que sean cruces correctos y que existan en el período
# ============================================================
te = RES_B['te']
cols = ['titulo', 'titulo_netflix', 'fecha_estreno', 'calidad_cruce', 'familia', 'v_test', 'demanda_aj', 'es_franquicia', 'es_original_netflix', 'generos']
for nm in (f'Top {P["TOP_K"]} huecos (índice)', f'Top {P["TOP_K"]} huecos VIABLES (recomendación)'):
    print(f'\n=== {nm}: estrenos 2025–26 que cayeron ahí ===')
    print(te[RES_B['masks'][nm]].sort_values('v_test', ascending=False)[cols].head(15).to_string(index=False))

# ============================================================
# 10. FIGURAS (300 DPI) PARA LAS SLIDES
# ============================================================
R = RES_B; K = P['TOP_K']
tr = R['tr']; cand = R['cand']

# Mapa de historias
fig, ax = plt.subplots(figsize=(12, 8))
ax.scatter(tr.umap_x, tr.umap_y, s=5, c='#d1d5db', alpha=.5, label='Resto del catálogo')
pal = ['#b20710', '#2563eb', '#059669', '#d97706', '#7c3aed', '#0f766e']
destacar = list(dict.fromkeys(R['top_gap'] + R['top_viables']))
for i, fid in enumerate(destacar):
    s = tr[tr.familia == fid]
    kw = ', '.join(cand.loc[cand.familia == fid, 'keywords_top'].iloc[0].split(', ')[:2])
    tag = ('★ ' if fid in R['top_viables'] else '') + f'F{fid}: {kw} (n={len(s)})'
    ax.scatter(s.umap_x, s.umap_y, s=26, c=pal[i % len(pal)], label=tag, edgecolors='k' if fid in R['top_viables'] else 'none', linewidths=.6)
ax.set(title=f'Mapa de historias — entrenamiento (estrenos ≤2024, reportes ≤2024H2)\n★ = pasa el filtro de viabilidad',
       xlabel='UMAP 1 (solo visualización)', ylabel='UMAP 2')
ax.legend(fontsize=8, loc='best'); plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, 'fig2_mapa.png'), dpi=300)

# Validación con intervalos + prueba de permutación
tabla = R['tabla']; t2 = tabla[tabla.n > 0].reset_index(drop=True)
fig, ax = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={'width_ratios': [1.3, 1]})
y = np.arange(len(t2))
err = np.array([t2.mediana_dem_aj - t2.ic95_lo, t2.ic95_hi - t2.mediana_dem_aj])
ax[0].barh(y, t2.mediana_dem_aj, xerr=err, color=['#b20710' if 'huecos' in e and 'Resto' not in e else '#9ca3af' for e in t2.estrategia], capsize=3)
ax[0].set_yticks(y, [f'{e} (n={n})' for e, n in zip(t2.estrategia, t2.n)], fontsize=8); ax[0].invert_yaxis(); ax[0].axvline(0, color='k', lw=.8)
ax[0].set(title='Demanda ajustada por cohorte (log10) — mediana e IC95 %', xlabel='log10(vistas) sobre la mediana de su cohorte de estreno')
if len(R['perm']):
    perm = R['perm'][~np.isnan(R['perm'])]
    ax[1].hist(perm, bins=40, color='#9ca3af')
    t_obs = R['tests'][f'Top {K} huecos (índice)']
    ax[1].axvline(t_obs['dif_mediana_aj'], color='#b20710', lw=2, label=f"Top {K} huecos: {t_obs['dif_mediana_aj']:.2f} (p perm.={t_obs['p_permutacion']:.3f})")
    ax[1].set(title=f'Si eligiera {K} familias al azar…', xlabel='Diferencia de mediana (familias elegidas − resto)'); ax[1].legend(fontsize=8)
plt.tight_layout(); plt.savefig(os.path.join(OUT_DIR, 'fig3_validacion.png'), dpi=300)

# Estabilidad ante los pesos
s = R['sens'].head(8)
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.bar([f'F{f}' for f in s.familia], s.pct_en_top, color='#b20710'); ax.set(ylabel=f'% de sorteos en que queda en el Top {K}', title='Estabilidad del ranking frente a los pesos del índice')
plt.tight_layout(); plt.savefig(os.path.join(OUT_DIR, 'fig4_sensibilidad.png'), dpi=300)

# ============================================================
# 11. PROPUESTA: la familia viable #1 con comparables REALES (sin documentales ni franquicias externas mezcladas)
# ============================================================
if R['top_viables']:
    fid = R['top_viables'][0]
    fila = cand[cand.familia == fid].iloc[0]
    print(f'FAMILIA {fid} — keywords: {fila.keywords_top}')
    print(f'n_total={int(fila.n_total)} | estrenos recientes={int(fila.n_estrenos_recientes)} ({fila.pct_reciente:.0%}) | demanda ajustada media={fila.dem_media:.2f} '
          f'(= {10 ** fila.dem_media:.1f}x la mediana de su cohorte) | contraída={fila.dem_contraida:.2f}')
    print(f'% documentales: {fila.pct_documental:.0%} | % franquicia: {fila.pct_franquicia:.0%} | % originales Netflix: {fila.pct_original_netflix:.0%} | '
          f'cobertura de presupuesto TMDB: {fila.cobertura_presupuesto:.0%}')
    comp = tr[tr.familia == fid].sort_values('v_train', ascending=False)
    print('\nComparables (ficción primero; los documentales NO son comparables de una ficción):')
    print(comp[~comp.es_documental][['titulo', 'anio', 'v_train', 'es_original_netflix', 'es_franquicia', 'generos']].head(6).to_string(index=False))
    print('\nDocumentales en la familia (excluidos de los comparables):', int(comp.es_documental.sum()))
    t_fam = R['te'][R['te'].familia == fid]
    print(f'\nValidación específica de la familia {fid} en 2025–26: {len(t_fam)} estrenos | mediana dem. ajustada={t_fam.demanda_aj.median():.2f}'
          if len(t_fam) else f'\nLa familia {fid} no recibió estrenos en 2025–26: la recomendación NO tiene validación out-of-time (decilo en la slide).')
else:
    print('Ninguna familia pasó el filtro de viabilidad con los parámetros de P: revisá las reglas (y justificalo), no las ajustes para forzar un resultado.')

# ============================================================
# 12. RESUMEN PARA LAS SLIDES (números reales de esta corrida)
# ============================================================
print('EMBUDO (slide de limpieza):'); print(embudo.to_string(index=False))
print(f'\nSemestres usados: {PERIODOS} | faltantes: {faltan if faltan else "ninguno"}')
print(f"Familias: {len(R['fam'])} | candidatas (n≥{P['MIN_N_FAMILIA']}, demanda>0): {len(R['cand'])}")
for nm, r in (('BACKTEST A (2024)', RES_A), ('HOLDOUT B (2025-26)', RES_B)):
    if r is None: continue
    print(f'\n{nm}')
    for k_, v_ in r['tests'].items():
        print(f'  {k_}: n={v_["n"]} | Δ mediana dem. ajustada={v_["dif_mediana_aj"]:.2f} IC95 % [{v_["ic95_dif"][0]:.2f}; {v_["ic95_dif"][1]:.2f}] '
              f'| p perm={v_["p_permutacion"]:.3f} | p MW={v_["p_mannwhitney"]:.3f}')
    if r['rho'] is not None:
        print(f'  Spearman por familia: ρ={r["rho"].statistic:.2f} (p={r["rho"].pvalue:.3f}, {len(r["ft"])} familias)')
print('\nREGLA DE REDACCIÓN: si el IC95 % incluye 0 o p>0,05, decí "señal positiva pero no concluyente (n chico)", no "el modelo supera al mercado".')

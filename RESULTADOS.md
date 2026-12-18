# Resultados detallados

Documento de referencia con todos los resultados del proyecto *Pasaporte cultural: los bloques del streaming*.
El resumen corto está en `idea.md` y las instrucciones para correrlo en `README.md`. Todas las tablas salen de
`data/processed/` (corrida del 18/12/2026). Si se vuelve a correr el pipeline, los números pueden cambiar levemente.

**Índice**

1. [Bases de datos (EDA)](#1-bases-de-datos-eda)
2. [Bloques de gusto](#2-bloques-de-gusto)
3. [Qué explica la similitud entre países](#3-qué-explica-la-similitud-entre-países)
4. [Pares de países y brecha de licencia](#4-pares-de-países-y-brecha-de-licencia)
5. [Pasaporte: qué títulos cruzan bloques](#5-pasaporte-qué-títulos-cruzan-bloques)
6. [Pasaporte: volumen de vistas](#6-pasaporte-volumen-de-vistas)
7. [Familias de historias](#7-familias-de-historias)
8. [Mapa de historias: huecos de catálogo (resultado negativo)](#8-mapa-de-historias-huecos-de-catálogo-resultado-negativo)
9. [Limitaciones](#9-limitaciones)

**Glosario rápido**

- **Bloque de gusto:** grupo de países a los que les entran las mismas series originales de Netflix al Top 10.
- **AUC:** probabilidad de que el modelo le asigne más puntaje a un título que viaja que a uno que no (0,5 = azar, 1 = perfecto).
- **Lift top 10%:** cuántas veces más títulos que viajan hay en el 10% que el modelo marca, comparado con el promedio.
- **IC95%:** intervalo de confianza del 95%, por bootstrap (1.000 remuestreos del conjunto de prueba).
- **Aporte único:** cuánto R² se pierde al sacar una variable del modelo.
- **p QAP:** p-valor por permutación de países (los pares de países no son independientes entre sí).

---

## 1. Bases de datos (EDA)

### 1.1 Resumen de las fuentes

| Fuente | Origen | Qué tiene | Período | Tamaño | Para qué se usa |
|---|---|---|---|---|---|
| Netflix Top 10 por país | netflix.com/tudum/top10 | Top 10 semanal de películas y series en cada país | 04/07/2021–06/12/2026 | 528.940 filas | Similitud entre países, bloques, pasaporte |
| Netflix Top 10 global | netflix.com/tudum/top10 | Top 10 semanal global con horas y vistas | 04/07/2021–06/12/2026 | 11.360 filas | Métricas por título (match.py) |
| Netflix "What We Watched" | reportes semestrales de Netflix | Horas vistas, duración, vistas y disponibilidad global de cada título con más de 50 mil vistas | 2023H1–2026H1 (7 reportes) | 115.964 filas | Disponibilidad global, vistas, mapa de historias |
| IMDb | datasets.imdbws.com | Títulos (tipo, año, géneros) y notas | foto actual | 13.067.456 títulos / 1.742.993 notas | Géneros, nota, clave tconst |
| TMDB (por tconst) | api.themoviedb.org | País de origen, idioma, si es original de Netflix, keywords, sinopsis | foto actual | 16.563 títulos | Origen, idioma, original, familias de historias |
| TMDB (por título) | api.themoviedb.org | Búsqueda por título de las películas del "What We Watched" | foto actual | 15.979 consultas | Mapa de historias (stories.py) |
| CEPII GeoDist | cepii.fr | Distancia, frontera, idioma común, lazos coloniales entre países | 2004 | 50.176 pares | Variables del modelo de pares |
| CEPII geo | cepii.fr | Coordenadas de cada país | 2004 | 238 países | Mapa, distancias |
| Hofstede | geerthofstede.com | 6 dimensiones culturales por país | 2015 | 111 países (65 completos) | Distancia cultural |
| Regiones ISO/ONU | github lukes/ISO-3166 | Región y subregión ONU, códigos ISO | actual | 249 países | Misma región/subregión |
| Banco Mundial | api.worldbank.org | PBI per cápita PPA | 2023 | 245 países con dato | Diferencia de ingreso |
| ONU migración | un.org (DESA) | Stock de migrantes por origen y destino | 2024 | 28.030 filas | Migración entre países |


### 1.2 Netflix Top 10 por país

Cada semana Netflix publica, para cada país, los 10 títulos más vistos en películas y los 10 en series.
Es la base de todo el análisis de países: dos países se parecen si les entran los mismos títulos.

- **528.940 filas**: 94 países × 284 semanas × 20 puestos (10 películas + 10 series).
- Período: 04/07/2021 a 06/12/2026.
- **12.616 títulos distintos**; contando cada temporada aparte, 14.264 títulos-temporada.
- Se excluye a **Rusia**: Netflix salió en marzo de 2022 y solo tiene 35 semanas. Quedan **93 países**.
- Columnas: país, código ISO, semana, categoría (Films/TV), puesto, título, temporada, semanas acumuladas en el Top 10.

Distribución de los países por región ONU:

| Región | Países |
|---|---:|
| Europe | 32 |
| Americas | 25 |
| Asia | 25 |
| Africa | 7 |
| Oceania | 3 |
| sin región (Taiwán) | 1 |


### 1.3 Netflix Top 10 global

Ranking global semanal con horas vistas, duración y vistas. Lo usa `match.py` para resumir cada título
(semanas en el Top 10 global, horas, mejor puesto).


- 11.360 filas, 3.619 títulos distintos.


### 1.4 IMDb y cruce Netflix ↔ IMDb

IMDb aporta géneros, año, nota y votos, y sobre todo el identificador `tconst`, que permite consultar TMDB sin
ambigüedad. El cruce con Netflix es por nombre normalizado (sin acentos, mayúsculas ni puntuación), eligiendo el
título más votado del tipo correcto.

Títulos de IMDb por tipo:

| Tipo | Títulos |
|---|---:|
| tvEpisode | 10.123.260 |
| short | 1.175.324 |
| movie | 763.682 |
| video | 334.939 |
| tvSeries | 310.356 |
| tvMovie | 157.454 |
| tvMiniSeries | 75.018 |
| tvSpecial | 63.555 |
| videoGame | 52.697 |
| tvShort | 11.170 |
| tvPilot | 1 |


Cruce de los títulos del Top 10 (`netflix_titles.parquet`):


| Tipo | Títulos | % con tconst |
|---|---:|---:|
| Películas | 9.052 | 88,5 |
| Series | 3.723 | 83,2 |


Descriptivos por título (Top 10 e IMDb):


| Variable | n | Media | Desvío | Mín | P25 | Mediana | P75 | Máx |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Países donde entró | 12.775 | 14,2 | 23,4 | 0,0 | 1,0 | 3,0 | 15,0 | 94,0 |
| Semanas-país en el Top 10 | 12.775 | 41,4 | 136,2 | 0,0 | 2,0 | 6,0 | 27,0 | 5.933,0 |
| Semanas en el Top 10 global | 12.775 | 0,9 | 2,4 | 0,0 | 0,0 | 0,0 | 1,0 | 91,0 |
| Nota IMDb | 11.112 | 6,4 | 1,1 | 1,2 | 5,7 | 6,5 | 7,1 | 9,5 |
| Votos IMDb | 11.112 | 57.954,8 | 171.223,0 | 5,0 | 735,8 | 4.326,0 | 34.179,0 | 3.273.350,0 |


Año de IMDb: mediana 2021, P25 2015, mínimo 1916.


Lectura: la mayoría de los títulos son locales (la mediana entra en 3 países y está 6 semanas-país en el Top 10),
pero la cola es larga (hasta 94 países y 5.933 semanas-país).

### 1.5 TMDB

Se consulta TMDB con el `tconst` de IMDb (`tmdb.py`) para obtener país de origen, idioma original, si una serie es
original de Netflix (la cadena es Netflix), keywords y sinopsis.


- 16.563 títulos: 12.663 películas y 3.900 series.
- Con sinopsis: 99,6%; con keywords: 86,5%.
- Series originales de Netflix: 1.502 de 3.900.
  En películas TMDB casi nunca lista a Netflix como productora, por eso "original" solo se usa en series.


Países de origen e idiomas más frecuentes:


| País de origen | Títulos (origen) | Idioma | Títulos (idioma) |
|---|---:|---|---:|
| US | 7.805 | en | 9.880 |
| GB | 1.050 | ja | 849 |
| JP | 863 | ko | 733 |
| IN | 826 | es | 619 |
| KR | 735 | hi | 536 |
| FR | 531 | fr | 511 |
| CA | 361 | zh | 364 |
| ID | 334 | id | 329 |
| ES | 307 | it | 287 |
| IT | 298 | th | 212 |
| DE | 234 | de | 210 |
| CN | 234 | tr | 201 |


### 1.6 Reportes "What We Watched"

Netflix publica cada semestre las horas vistas de cada título con más de 50 mil vistas; el resto se agrupa en
"Other". Desde 2023H2 trae duración y vistas (horas ÷ duración); 2023H1 solo trae horas y mezcla películas y series
en una sola hoja. De acá salen tres cosas: si el título está **disponible en todo el mundo**, las **vistas** (para el
modelo de volumen) y la base del **mapa de historias**.


| Semestre | Filas | Horas (miles de millones) | % con vistas calculables | % disponible global | Hojas |
|---|---:|---:|---:|---:|---|
| 2023H1 | 18.214 | 93,5 | 78,8 | 24,8 | Engagement |
| 2023H2 | 15.994 | 90,0 | 99,3 | 29,9 | TV, Film |
| 2024H1 | 16.161 | 94,0 | 99,4 | 26,5 | TV, Film |
| 2024H2 | 15.563 | 94,1 | 99,3 | 27,5 | TV, Film |
| 2025H1 | 16.182 | 95,2 | 99,4 | 28,6 | Shows, Movies |
| 2025H2 | 16.474 | 96,2 | 99,3 | 30,3 | Shows, Movies |
| 2026H1 | 17.376 | 97,7 | 99,2 | 30,4 | Shows, Movies |


En 2023H1 la duración se toma del mismo título en otro reporte; el 21% que no aparece en otro reporte queda sin vistas.

### 1.7 Fuentes externas para explicar la similitud entre países


- **CEPII GeoDist:** 50.176 pares de países con distancia ponderada por población, frontera común, idioma
  oficial común, idioma hablado común (≥9% de la población) y lazos coloniales. Es de 2004: Serbia y Rumania se
  mapean a los códigos viejos (YUG, ROM).
- **Hofstede:** 111 países, 65 con las 6 dimensiones (distancia al poder, individualismo,
  masculinidad, evitación de la incertidumbre, orientación a largo plazo, indulgencia). Cubre **59 de los
  93 países**; la distancia cultural es la distancia euclídea entre las dimensiones estandarizadas.
- **Banco Mundial:** PBI per cápita PPA 2023. Falta en 6 países (Taiwán y territorios franceses).
- **ONU migración:** stock de migrantes 2024 por origen y destino; se suma en ambos sentidos.
- **Regiones ONU:** región (continente) y subregión.

| Variable | n | Media | Mín | Mediana | Máx |
|---|---:|---:|---:|---:|---:|
| PBI per cápita PPA (US$) | 87 | 45.763 | 6.019 | 42.784 | 152.596 |


### 1.8 Tabla de títulos del pasaporte

`passport.parquet` tiene un título (o temporada) por fila, con en cuántos países y bloques de gusto entró.

| Tipo | Títulos | % con IMDb | % con origen (TMDB) | % con disponibilidad | % con vistas en ventana | Países (mediana) | Bloques (mediana) | % llega a 6+ bloques |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Películas | 9.031 | 88,6 | 88,0 | 79,7 | 42,5 | 3 | 1 | 13,0 |
| Series | 5.233 | 85,7 | 83,9 | 80,9 | 45,8 | 4 | 2 | 14,3 |


A cuántos bloques de gusto llega cada título:


| Bloques alcanzados | Películas | Series |
|---:|---:|---:|
| 1 | 4.818 | 2.420 |
| 2 | 1.317 | 863 |
| 3 | 703 | 473 |
| 4 | 568 | 357 |
| 5 | 454 | 374 |
| 6 | 336 | 282 |
| 7 | 323 | 309 |
| 8 | 512 | 155 |


La mayoría de los títulos se queda en un solo bloque (53% de las películas, 46% de las series). Solo el 13–14%
llega a 6 o más de los 8 bloques: ese es el umbral por defecto de "viaja".

---

## 2. Bloques de gusto

Dos países se parecen si les entran los mismos títulos al Top 10 (correlación de presencia). Para medir **gusto** y
no catálogo se usan solo las **series originales de Netflix**, que están en todos los países a la vez. Los países se
agrupan con k-means sobre coordenadas MDS de esa similitud.

### 2.1 Elección de K

| K | Silhouette k-means | Silhouette jerárquico | Acuerdo k-means vs jerárquico (ARI) | Mín. países por bloque |
|---:|---:|---:|---:|---:|
| 4 | 0,270 | 0,211 | 0,191 | 10 |
| 5 | 0,273 | 0,180 | 0,252 | 10 |
| 6 | 0,299 | 0,176 | 0,308 | 10 |
| 7 | 0,297 | 0,219 | 0,518 | 3 |
| 8 | 0,294 | 0,275 | 0,749 | 3 |
| 9 | 0,289 | 0,271 | 0,755 | 3 |
| 10 | 0,267 | 0,283 | 0,800 | 3 |
| 11 | 0,262 | 0,284 | 0,703 | 3 |
| 12 | 0,256 | 0,273 | 0,736 | 3 |


Se elige **K = 8**: el silhouette de k-means es casi el máximo (0,294 contra 0,299 con K = 6) y es donde k-means y el
clustering jerárquico pasan a coincidir (ARI 0,75; con K ≤ 6 no llega a 0,31). Con K = 8 los métodos encuentran los
mismos bloques.

### 2.2 Los 8 bloques de gusto (series originales de Netflix)

La estabilidad es la fracción de 100 submuestras (80% de los títulos) en que el país queda con los mismos
compañeros de bloque.


| Bloque | Países | Estabilidad media | Integrantes |
|---:|---:|---:|---|
| 1 | 3 | 1,000 | Japan, South Korea, Taiwan |
| 2 | 18 | 0,976 | Argentina, Bolivia, Brazil, Chile, Colombia, Costa Rica, Dominican Republic, Ecuador, El Salvador, Guatemala, Honduras, Mexico, Nicaragua, Panama, Paraguay, Peru, Uruguay, Venezuela |
| 3 | 24 | 0,956 | Austria, Belgium, Bulgaria, Croatia, Cyprus, Czech Republic, France, Germany, Greece, Hungary, Israel, Italy, Luxembourg, Malta, Netherlands, Poland, Portugal, Romania, Serbia, Slovakia, Slovenia, Spain, Switzerland, Ukraine |
| 4 | 7 | 1,000 | Hong Kong, Indonesia, Malaysia, Philippines, Singapore, Thailand, Vietnam |
| 5 | 10 | 0,910 | Bahamas, Guadeloupe, Jamaica, Kenya, Martinique, Mauritius, New Caledonia, Nigeria, Réunion, Trinidad and Tobago |
| 6 | 15 | 0,984 | Australia, Canada, Denmark, Estonia, Finland, Iceland, Ireland, Latvia, Lithuania, New Zealand, Norway, South Africa, Sweden, United Kingdom, United States |
| 7 | 3 | 1,000 | Bangladesh, India, Pakistan |
| 8 | 13 | 0,821 | Bahrain, Egypt, Jordan, Kuwait, Lebanon, Maldives, Morocco, Oman, Qatar, Saudi Arabia, Sri Lanka, Turkey, United Arab Emirates |


Estabilidad media: **0,95**. Países menos estables (bisagra entre bloques):


| País | Bloque | Estabilidad |
|---|---:|---:|
| Maldives | 8 | 0,552 |
| Sri Lanka | 8 | 0,669 |
| Turkey | 8 | 0,762 |
| Lebanon | 8 | 0,763 |
| Morocco | 8 | 0,793 |
| France | 3 | 0,839 |
| New Caledonia | 5 | 0,851 |
| Brazil | 2 | 0,876 |
| Réunion | 5 | 0,877 |
| United Arab Emirates | 8 | 0,887 |


Lectura:

- **Japón, Corea y Taiwán** forman un bloque propio, separado del sudeste asiático.
- La **anglosfera** se une a nórdicos, bálticos y Sudáfrica.
- Un bloque anglófono/francófono de **África, el Caribe y los territorios franceses**, unido por el contenido africano.
- América Latina es un único bloque (incluido Brasil, aunque es de los menos estables).
- El bloque de Medio Oriente, Norte de África, Turquía y Asia del Sur insular es el menos estable (0,82).

### 2.3 Bloques de mercado (todos los títulos, incluido el licenciado)


| Bloque | Países | Integrantes |
|---:|---:|---|
| 1 | 6 | Bangladesh, India, Maldives, Mauritius, Pakistan, Sri Lanka |
| 2 | 26 | Austria, Belgium, Bulgaria, Croatia, Cyprus, Czech Republic, Germany, Greece, Hungary, Israel, Italy, Latvia, Lithuania, Luxembourg, Malta, Netherlands, Poland, Portugal, Romania, Serbia, Slovakia, Slovenia, Spain, Switzerland, Turkey, Ukraine |
| 3 | 18 | Argentina, Bolivia, Brazil, Chile, Colombia, Costa Rica, Dominican Republic, Ecuador, El Salvador, Guatemala, Honduras, Mexico, Nicaragua, Panama, Paraguay, Peru, Uruguay, Venezuela |
| 4 | 10 | Hong Kong, Indonesia, Japan, Malaysia, Philippines, Singapore, South Korea, Taiwan, Thailand, Vietnam |
| 5 | 10 | Bahrain, Egypt, Jordan, Kuwait, Lebanon, Morocco, Oman, Qatar, Saudi Arabia, United Arab Emirates |
| 6 | 12 | Australia, Canada, Denmark, Estonia, Finland, Iceland, Ireland, New Zealand, Norway, Sweden, United Kingdom, United States |
| 7 | 5 | France, Guadeloupe, Martinique, New Caledonia, Réunion |
| 8 | 6 | Bahamas, Jamaica, Kenya, Nigeria, South Africa, Trinidad and Tobago |


Diferencias con los bloques de gusto (efecto del licenciamiento por territorio):

- Japón y Corea se funden con el sudeste asiático.
- Turquía pasa a Europa.
- Francia se va con sus territorios de ultramar.
- Letonia y Lituania dejan la anglosfera y pasan a Europa.
- Sudáfrica se va con Kenia, Nigeria y el Caribe anglófono.

---

## 3. Qué explica la similitud entre países

Regresión sobre los pares de países: similitud ~ geografía, idioma, colonia, ingreso, migración (modelo **base**,
3.741 pares con todos los datos) y lo mismo más la **distancia cultural de Hofstede** (1.596 pares, solo los 57
países con Hofstede e ingreso). Variables estandarizadas; p-valores por QAP con 200 permutaciones.

### 3.1 R² de cada modelo

| Títulos usados | Modelo | R² | p QAP | Pares |
|---|---|---:|---:|---:|
| licenciadas | base | 0,416 | 0,000 | 3.741 |
| licenciadas | con_hofstede | 0,525 | 0,000 | 1.596 |
| originales | base | 0,349 | 0,000 | 3.741 |
| originales | con_hofstede | 0,464 | 0,000 | 1.596 |
| todos | base | 0,477 | 0,000 | 3.741 |
| todos | con_hofstede | 0,522 | 0,000 | 1.596 |


### 3.2 Series originales de Netflix (gusto)


| Variable | Beta (base) | Aporte único (base) | p (base) | R² sola (base) | Beta (con_hofstede) | Aporte único (con_hofstede) | p (con_hofstede) | R² sola (con_hofstede) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dist_cultural |  |  |  |  | -0,0382 | 0,0334 | 0,0100 | 0,1345 |
| log_distancia | -0,0731 | 0,0860 | 0,0000 | 0,2769 | -0,0576 | 0,0227 | 0,0150 | 0,3517 |
| idioma_oficial | 0,0388 | 0,0158 | 0,0000 | 0,0697 | 0,0475 | 0,0143 | 0,0100 | 0,0228 |
| mismo_continente | -0,0056 | 0,0005 | 0,4850 | 0,1607 | 0,0399 | 0,0118 | 0,0100 | 0,3274 |
| dif_ingreso | -0,0204 | 0,0142 | 0,0100 | 0,0490 | -0,0226 | 0,0118 | 0,1100 | 0,0947 |
| idioma_hablado | -0,0160 | 0,0028 | 0,1700 | 0,0383 | -0,0373 | 0,0088 | 0,0400 | 0,0064 |
| misma_subregion | 0,0244 | 0,0124 | 0,0000 | 0,1716 | 0,0134 | 0,0032 | 0,0750 | 0,1581 |
| log_migracion | -0,0039 | 0,0004 | 0,6900 | 0,0422 | 0,0101 | 0,0022 | 0,4950 | 0,0727 |
| lazo_colonial | 0,0058 | 0,0011 | 0,4550 | 0,0096 | 0,0014 | 0,0000 | 0,8650 | 0,0061 |
| frontera | -0,0014 | 0,0001 | 0,7050 | 0,0584 | -0,0012 | 0,0000 | 0,8600 | 0,0747 |


### 3.3 Todos los títulos


| Variable | Beta (base) | Aporte único (base) | p (base) | R² sola (base) | Beta (con_hofstede) | Aporte único (con_hofstede) | p (con_hofstede) | R² sola (con_hofstede) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| log_distancia | -0,0699 | 0,1076 | 0,0000 | 0,3638 | -0,0632 | 0,0417 | 0,0000 | 0,4235 |
| dist_cultural |  |  |  |  | -0,0244 | 0,0207 | 0,0450 | 0,1210 |
| dif_ingreso | -0,0122 | 0,0070 | 0,0750 | 0,0450 | -0,0198 | 0,0138 | 0,1400 | 0,1089 |
| idioma_oficial | 0,0355 | 0,0182 | 0,0000 | 0,0971 | 0,0378 | 0,0137 | 0,0050 | 0,0194 |
| misma_subregion | 0,0365 | 0,0378 | 0,0000 | 0,2855 | 0,0176 | 0,0083 | 0,0100 | 0,1997 |
| idioma_hablado | -0,0138 | 0,0029 | 0,1850 | 0,0547 | -0,0285 | 0,0078 | 0,0600 | 0,0047 |
| mismo_continente | -0,0057 | 0,0007 | 0,4100 | 0,2226 | 0,0238 | 0,0064 | 0,0700 | 0,3679 |
| lazo_colonial | -0,0002 | 0,0000 | 0,9800 | 0,0058 | -0,0030 | 0,0003 | 0,7450 | 0,0028 |
| log_migracion | -0,0068 | 0,0019 | 0,4350 | 0,0480 | 0,0011 | 0,0000 | 0,9250 | 0,0624 |
| frontera | -0,0033 | 0,0004 | 0,3150 | 0,0754 | 0,0004 | 0,0000 | 0,9650 | 0,0934 |


### 3.4 Series licenciadas (catálogo)


| Variable | Beta (base) | Aporte único (base) | p (base) | R² sola (base) | Beta (con_hofstede) | Aporte único (con_hofstede) | p (con_hofstede) | R² sola (con_hofstede) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dist_cultural |  |  |  |  | -0,0353 | 0,0294 | 0,0100 | 0,1329 |
| mismo_continente | 0,0114 | 0,0019 | 0,1350 | 0,2337 | 0,0557 | 0,0238 | 0,0000 | 0,4096 |
| log_distancia | -0,0714 | 0,0751 | 0,0000 | 0,3190 | -0,0551 | 0,0215 | 0,0300 | 0,4228 |
| idioma_oficial | 0,0398 | 0,0153 | 0,0000 | 0,0893 | 0,0314 | 0,0064 | 0,0450 | 0,0139 |
| misma_subregion | 0,0344 | 0,0224 | 0,0000 | 0,2449 | 0,0186 | 0,0063 | 0,0250 | 0,1993 |
| idioma_hablado | -0,0133 | 0,0018 | 0,2350 | 0,0550 | -0,0279 | 0,0051 | 0,0650 | 0,0042 |
| dif_ingreso | -0,0094 | 0,0028 | 0,2050 | 0,0314 | -0,0094 | 0,0021 | 0,4950 | 0,0769 |
| frontera | 0,0008 | 0,0000 | 0,8500 | 0,0726 | 0,0076 | 0,0011 | 0,2550 | 0,1022 |
| log_migracion | -0,0120 | 0,0039 | 0,1800 | 0,0384 | 0,0027 | 0,0002 | 0,8350 | 0,0666 |
| lazo_colonial | 0,0029 | 0,0003 | 0,6500 | 0,0097 | -0,0004 | 0,0000 | 0,9700 | 0,0040 |


Lectura:

- Con los datos de Hofstede, la **distancia cultural** es la variable con más aporte único en las series originales
  (0,033, p = 0,01), por encima de la distancia geográfica (0,023). En el modelo base, sin Hofstede, la distancia
  geográfica es lo que más pesa.
- Después vienen el **idioma oficial común** y la región (continente o subregión).
- **Migración, frontera común y lazo colonial no aportan** (p > 0,25 en casi todos los casos).
- El modelo explica cerca de la mitad de la variación de la similitud (R² 0,35–0,53).

---

## 4. Pares de países y brecha de licencia

`pairs.parquet` tiene los 4.278 pares de los 93 países. **Brecha de licencia** = similitud con originales − similitud
con licenciadas: si es alta, los dos países tienen gusto parecido pero catálogos distintos. **Residuo** = similitud
observada − esperada por geografía e idioma: si es alto, la afinidad es inesperada.


| Medida | n | Media | Desvío | Mín | P25 | Mediana | P75 | Máx |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| sim_todos | 4.278 | 0,473 | 0,140 | 0,054 | 0,386 | 0,475 | 0,549 | 0,953 |
| sim_originales | 4.278 | 0,496 | 0,168 | -0,081 | 0,402 | 0,513 | 0,603 | 0,953 |
| sim_licenciadas | 4.278 | 0,312 | 0,174 | -0,174 | 0,205 | 0,310 | 0,417 | 0,930 |
| brecha_licencia | 4.278 | 0,184 | 0,090 | -0,119 | 0,121 | 0,187 | 0,245 | 0,580 |
| residuo | 3.741 | -0,000 | 0,133 | -0,546 | -0,073 | 0,020 | 0,093 | 0,328 |


La similitud con licenciadas (mediana 0,31) es mucho menor que con originales (0,51): el catálogo separa a países que tienen gusto parecido.

**Pares con mayor brecha de licencia** (oportunidad de licenciar en bloque):


| Par | Sim. originales | Sim. licenciadas | Brecha |
|---|---:|---:|---:|
| Ireland – United States | 0,706 | 0,126 | 0,580 |
| Canada – Ireland | 0,736 | 0,196 | 0,539 |
| Iceland – United States | 0,709 | 0,186 | 0,523 |
| United Kingdom – New Zealand | 0,770 | 0,279 | 0,491 |
| Canada – Iceland | 0,782 | 0,291 | 0,490 |
| Australia – United Kingdom | 0,776 | 0,288 | 0,488 |
| Australia – Ireland | 0,780 | 0,297 | 0,482 |
| United States – South Africa | 0,660 | 0,184 | 0,476 |
| Denmark – United Kingdom | 0,731 | 0,261 | 0,470 |
| New Zealand – United States | 0,698 | 0,232 | 0,466 |
| Estonia – United States | 0,651 | 0,191 | 0,460 |
| Australia – United States | 0,713 | 0,253 | 0,459 |
| Canada – Estonia | 0,717 | 0,264 | 0,453 |
| United Kingdom – Sweden | 0,705 | 0,252 | 0,453 |
| United Kingdom – Norway | 0,718 | 0,268 | 0,449 |


**Afinidades inesperadas** (más parecidos de lo que predicen geografía e idioma):


| Par | Sim. originales | Esperada | Residuo |
|---|---:|---:|---:|
| Australia – Iceland | 0,751 | 0,424 | 0,328 |
| Denmark – New Zealand | 0,733 | 0,410 | 0,322 |
| Iceland – New Zealand | 0,733 | 0,414 | 0,319 |
| Norway – New Zealand | 0,709 | 0,402 | 0,307 |
| Australia – Estonia | 0,725 | 0,422 | 0,303 |
| Australia – Denmark | 0,727 | 0,426 | 0,301 |
| Australia – Ireland | 0,780 | 0,480 | 0,300 |
| Australia – Canada | 0,796 | 0,503 | 0,293 |
| Ireland – New Zealand | 0,758 | 0,467 | 0,291 |
| New Zealand – Sweden | 0,713 | 0,422 | 0,291 |


**Pares menos parecidos de lo esperado:**


| Par | Sim. originales | Esperada | Residuo |
|---|---:|---:|---:|
| Iceland – Japan | -0,081 | 0,466 | -0,546 |
| Japan – Sweden | -0,065 | 0,474 | -0,539 |
| Denmark – Japan | -0,072 | 0,466 | -0,538 |
| Croatia – Japan | -0,055 | 0,473 | -0,528 |
| Finland – Japan | -0,042 | 0,482 | -0,525 |
| Japan – Norway | -0,062 | 0,459 | -0,521 |
| Japan – Malta | -0,059 | 0,460 | -0,519 |
| Ireland – Japan | -0,073 | 0,442 | -0,515 |
| Japan – Slovenia | -0,042 | 0,473 | -0,515 |
| Japan – Latvia | -0,032 | 0,482 | -0,514 |


**Pares más parecidos (series originales):**


| Par | Sim. originales |
|---|---:|
| Guadeloupe – Martinique | 0,953 |
| Honduras – El Salvador | 0,915 |
| Guatemala – El Salvador | 0,912 |
| Norway – Sweden | 0,912 |
| Austria – Germany | 0,909 |
| Honduras – Nicaragua | 0,905 |
| Estonia – Latvia | 0,902 |
| Nicaragua – El Salvador | 0,897 |
| Lithuania – Latvia | 0,896 |
| Ecuador – El Salvador | 0,895 |


---

## 5. Pasaporte: qué títulos cruzan bloques

### 5.1 Descriptivos

Por país de origen (15 orígenes más frecuentes, películas y series juntas):


| Origen | Títulos | % llega a 6+ bloques | Bloques (media) |
|---|---:|---:|---:|
| US | 4.600 | 22,8 | 3,416 |
| GB | 722 | 20,4 | 2,946 |
| CA | 228 | 18,4 | 3,110 |
| KR | 768 | 17,2 | 2,530 |
| ES | 305 | 16,7 | 2,767 |
| DE | 194 | 16,5 | 2,397 |
| FR | 392 | 12,5 | 2,645 |
| TR | 177 | 8,5 | 2,147 |
| IT | 261 | 8,0 | 1,920 |
| IN | 552 | 7,2 | 3,130 |
| JP | 840 | 6,5 | 1,819 |
| CN | 221 | 5,0 | 1,719 |
| TH | 211 | 3,3 | 1,408 |
| ID | 334 | 1,8 | 1,234 |
| PH | 168 | 1,2 | 1,417 |


Según disponibilidad global (reportes "What We Watched"):


| Disponible en todo el mundo | Títulos | % llega a 6+ bloques |
|---|---:|---:|
| No | 7.872 | 7,1 |
| No figura en los reportes | 2.836 | 11,2 |
| Sí | 3.556 | 29,2 |


Un título disponible en todo el mundo llega a 6+ bloques 4 veces más seguido que uno que no lo está (29% contra 7%).

### 5.2 Diseño del modelo

- **Objetivo:** ¿el título llega a N o más de los 8 bloques? Por defecto N = 6; se reporta de 2 a 8.
- **Validación temporal:** entrena con títulos que entran al Top 10 antes de 2025 y prueba con 2025–26. Se descartan
  los títulos presentes la primera semana del dataset y los de las últimas 8 semanas (todavía no tuvieron tiempo de viajar).
- **Modelo:** gradient boosting (`HistGradientBoostingClassifier`), películas y series por separado.
- **Escenarios** (qué variables se usan):

| Escenario | Variables |
|---|---|
| solo_origen_idioma | país de origen, bloque de origen, idioma |
| titulo_nuevo | lo anterior + disponibilidad global + original de Netflix + géneros |
| sin_disponibilidad | titulo_nuevo sin disponibilidad global ni original |
| titulo_nuevo_con_nota | titulo_nuevo + nota de IMDb (se conoce después del estreno) |
| titulo_nuevo_con_historia | titulo_nuevo + familia de historias (sección 7) |
| continuacion | titulo_nuevo + nota + bloques de la temporada anterior (solo series con temporada previa) |

### 5.3 Resultado con el umbral de 6+ bloques, con IC95%

La diferencia es pareada: los dos modelos se evalúan sobre los mismos títulos remuestreados.


| Tipo | Escenario | AUC | IC95 inf | IC95 sup | Dif. vs titulo_nuevo | Dif. IC inf | Dif. IC sup | Precisión top 10% | Tasa base | Lift top 10% | n train | n test |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Películas | titulo_nuevo_con_historia | 0,848 | 0,819 | 0,876 | 0,006 | -0,000 | 0,011 | 46,9 | 0,090 | 5,223 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 0,846 | 0,820 | 0,872 | 0,004 | -0,007 | 0,014 | 44,0 | 0,090 | 4,902 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 0,842 | 0,814 | 0,871 |  |  |  | 43,6 | 0,090 | 4,856 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 0,725 | 0,687 | 0,757 | -0,117 | -0,143 | -0,094 | 23,9 | 0,090 | 2,657 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 0,680 | 0,646 | 0,715 | -0,162 | -0,194 | -0,132 | 16,9 | 0,090 | 1,878 | 6.164 | 2.438 |
| Series | titulo_nuevo_con_nota | 0,800 | 0,766 | 0,833 | 0,010 | 0,000 | 0,018 | 60,7 | 0,139 | 4,362 | 3.080 | 1.834 |
| Series | titulo_nuevo | 0,790 | 0,757 | 0,822 |  |  |  | 58,5 | 0,139 | 4,205 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 0,785 | 0,750 | 0,816 | -0,004 | -0,012 | 0,002 | 55,7 | 0,139 | 4,009 | 3.080 | 1.834 |
| Series | continuacion | 0,785 | 0,721 | 0,845 |  |  |  | 59,7 | 0,117 | 5,093 | 791 | 623 |
| Series | sin_disponibilidad | 0,729 | 0,693 | 0,764 | -0,060 | -0,080 | -0,039 | 41,5 | 0,139 | 2,987 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 0,648 | 0,612 | 0,683 | -0,142 | -0,171 | -0,112 | 23,5 | 0,139 | 1,690 | 3.080 | 1.834 |


Lectura:

- **titulo_nuevo**: AUC 0,84 en películas (IC 0,81–0,87) y 0,79 en series (0,76–0,82). Del 10% que marca el
  modelo, viajan 4–5 veces más títulos que el promedio.
- **Sin disponibilidad global** sigue sirviendo: AUC 0,73 en los dos casos, lift ~3. Pierde 0,12 en películas y
  0,06 en series, con intervalos lejos del 0.
- **La nota de IMDb** no suma en películas (+0,004, el IC cruza el 0) y en series suma apenas (+0,010, IC 0,000–0,018).
  Además se conoce después del estreno.
- **La familia de historias** no suma: +0,006 en películas (IC −0,000–0,011) y −0,004 en series.
- **Continuación**: para series con temporada anterior, cómo viajó esa temporada es casi todo (ver importancia).

### 5.4 Todos los umbrales (2 a 8 bloques)


| Tipo | Escenario | Umbral (bloques) | AUC | Precisión top 10% | Tasa base | Lift top 10% | n train | n test |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Películas | sin_disponibilidad | 2 | 0,748 | 71,6 | 0,365 | 1,959 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 3 | 0,756 | 53,5 | 0,211 | 2,533 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 4 | 0,730 | 35,0 | 0,161 | 2,170 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 5 | 0,731 | 26,3 | 0,122 | 2,162 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 6 | 0,725 | 23,9 | 0,090 | 2,657 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 7 | 0,737 | 17,3 | 0,067 | 2,585 | 6.164 | 2.438 |
| Películas | sin_disponibilidad | 8 | 0,733 | 11,5 | 0,041 | 2,809 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 2 | 0,740 | 73,3 | 0,365 | 2,004 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 3 | 0,730 | 47,3 | 0,211 | 2,240 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 4 | 0,707 | 27,2 | 0,161 | 1,685 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 5 | 0,690 | 19,8 | 0,122 | 1,621 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 6 | 0,680 | 16,9 | 0,090 | 1,878 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 7 | 0,697 | 11,1 | 0,067 | 1,662 | 6.164 | 2.438 |
| Películas | solo_origen_idioma | 8 | 0,671 | 7,8 | 0,041 | 1,906 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 2 | 0,824 | 82,3 | 0,365 | 2,252 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 3 | 0,840 | 69,1 | 0,211 | 3,273 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 4 | 0,822 | 59,3 | 0,161 | 3,676 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 5 | 0,832 | 49,8 | 0,122 | 4,087 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 6 | 0,842 | 43,6 | 0,090 | 4,856 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 7 | 0,859 | 36,2 | 0,067 | 5,417 | 6.164 | 2.438 |
| Películas | titulo_nuevo | 8 | 0,880 | 26,3 | 0,041 | 6,421 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 2 | 0,823 | 82,3 | 0,365 | 2,252 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 3 | 0,846 | 71,6 | 0,211 | 3,390 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 4 | 0,825 | 60,5 | 0,161 | 3,753 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 5 | 0,836 | 53,5 | 0,122 | 4,392 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 6 | 0,848 | 46,9 | 0,090 | 5,223 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 7 | 0,874 | 37,4 | 0,067 | 5,601 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_historia | 8 | 0,892 | 27,6 | 0,041 | 6,722 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 2 | 0,827 | 85,2 | 0,365 | 2,331 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 3 | 0,847 | 69,1 | 0,211 | 3,273 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 4 | 0,829 | 58,8 | 0,161 | 3,651 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 5 | 0,835 | 49,4 | 0,122 | 4,054 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 6 | 0,846 | 44,0 | 0,090 | 4,902 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 7 | 0,859 | 34,6 | 0,067 | 5,170 | 6.164 | 2.438 |
| Películas | titulo_nuevo_con_nota | 8 | 0,875 | 26,7 | 0,041 | 6,521 | 6.164 | 2.438 |
| Series | continuacion | 2 | 0,839 | 95,2 | 0,660 | 1,442 | 791 | 623 |
| Series | continuacion | 3 | 0,844 | 91,9 | 0,470 | 1,955 | 791 | 623 |
| Series | continuacion | 4 | 0,821 | 75,8 | 0,326 | 2,326 | 791 | 623 |
| Series | continuacion | 5 | 0,714 | 69,4 | 0,223 | 3,108 | 791 | 623 |
| Series | continuacion | 6 | 0,785 | 59,7 | 0,117 | 5,093 | 791 | 623 |
| Series | continuacion | 7 | 0,866 | 45,2 | 0,059 | 7,604 | 791 | 623 |
| Series | continuacion | 8 | 0,964 | 21,0 | 0,024 | 8,709 | 791 | 623 |
| Series | sin_disponibilidad | 2 | 0,735 | 74,3 | 0,544 | 1,366 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 3 | 0,750 | 59,6 | 0,388 | 1,536 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 4 | 0,728 | 55,7 | 0,292 | 1,907 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 5 | 0,689 | 48,1 | 0,220 | 2,183 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 6 | 0,729 | 41,5 | 0,139 | 2,987 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 7 | 0,778 | 27,3 | 0,082 | 3,341 | 3.080 | 1.834 |
| Series | sin_disponibilidad | 8 | 0,829 | 11,5 | 0,026 | 4,478 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 2 | 0,725 | 75,4 | 0,544 | 1,386 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 3 | 0,697 | 59,0 | 0,388 | 1,522 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 4 | 0,670 | 43,7 | 0,292 | 1,496 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 5 | 0,604 | 29,0 | 0,220 | 1,315 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 6 | 0,648 | 23,5 | 0,139 | 1,690 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 7 | 0,658 | 10,9 | 0,082 | 1,336 | 3.080 | 1.834 |
| Series | solo_origen_idioma | 8 | 0,733 | 9,3 | 0,026 | 3,625 | 3.080 | 1.834 |
| Series | titulo_nuevo | 2 | 0,755 | 96,2 | 0,544 | 1,767 | 3.080 | 1.834 |
| Series | titulo_nuevo | 3 | 0,773 | 92,3 | 0,388 | 2,382 | 3.080 | 1.834 |
| Series | titulo_nuevo | 4 | 0,746 | 80,9 | 0,292 | 2,767 | 3.080 | 1.834 |
| Series | titulo_nuevo | 5 | 0,749 | 69,9 | 0,220 | 3,175 | 3.080 | 1.834 |
| Series | titulo_nuevo | 6 | 0,790 | 58,5 | 0,139 | 4,205 | 3.080 | 1.834 |
| Series | titulo_nuevo | 7 | 0,854 | 47,5 | 0,082 | 5,813 | 3.080 | 1.834 |
| Series | titulo_nuevo | 8 | 0,921 | 17,5 | 0,026 | 6,823 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 2 | 0,752 | 95,6 | 0,544 | 1,757 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 3 | 0,807 | 90,2 | 0,388 | 2,326 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 4 | 0,777 | 77,6 | 0,292 | 2,655 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 5 | 0,748 | 70,5 | 0,220 | 3,200 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 6 | 0,785 | 55,7 | 0,139 | 4,009 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 7 | 0,854 | 47,0 | 0,082 | 5,746 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_historia | 8 | 0,930 | 18,0 | 0,026 | 7,037 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 2 | 0,744 | 96,2 | 0,544 | 1,767 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 3 | 0,790 | 90,2 | 0,388 | 2,326 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 4 | 0,751 | 80,9 | 0,292 | 2,767 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 5 | 0,748 | 74,3 | 0,220 | 3,374 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 6 | 0,800 | 60,7 | 0,139 | 4,362 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 7 | 0,856 | 47,0 | 0,082 | 5,746 | 3.080 | 1.834 |
| Series | titulo_nuevo_con_nota | 8 | 0,925 | 18,0 | 0,026 | 7,037 | 3.080 | 1.834 |


El resultado se sostiene con cualquier umbral: titulo_nuevo va de 0,82 a 0,88 en películas y de 0,75 a 0,92 en series.
Cuanto más exigente el umbral, más alto el lift (los títulos que llegan a los 8 bloques son pocos y muy predecibles).

### 5.5 Qué pesa en la predicción (umbral 6+)

Importancia por permutación: cuánto AUC se pierde al mezclar todas las columnas de un grupo de variables a la vez.


| Escenario | Grupo de variables | Películas | Series |
|---|---|---:|---:|
| continuacion | bloque_origen |  | -0,004 |
| continuacion | disponibilidad |  | 0,013 |
| continuacion | generos |  | -0,003 |
| continuacion | idioma |  | 0,000 |
| continuacion | nota_imdb |  | 0,001 |
| continuacion | origen |  | -0,033 |
| continuacion | temporada_anterior |  | 0,207 |
| sin_disponibilidad | bloque_origen | 0,072 | 0,038 |
| sin_disponibilidad | generos | 0,086 | 0,118 |
| sin_disponibilidad | idioma | 0,021 | 0,040 |
| sin_disponibilidad | origen | -0,000 | 0,053 |
| solo_origen_idioma | bloque_origen | 0,043 | 0,031 |
| solo_origen_idioma | idioma | 0,059 | 0,062 |
| solo_origen_idioma | origen | 0,003 | 0,067 |
| titulo_nuevo | bloque_origen | 0,043 | 0,019 |
| titulo_nuevo | disponibilidad | 0,198 | 0,173 |
| titulo_nuevo | generos | 0,031 | 0,060 |
| titulo_nuevo | idioma | 0,033 | 0,018 |
| titulo_nuevo | origen | 0,008 | 0,032 |
| titulo_nuevo_con_historia | bloque_origen | 0,038 | 0,014 |
| titulo_nuevo_con_historia | disponibilidad | 0,192 | 0,162 |
| titulo_nuevo_con_historia | generos | 0,025 | 0,061 |
| titulo_nuevo_con_historia | historia | 0,012 | -0,004 |
| titulo_nuevo_con_historia | idioma | 0,031 | 0,012 |
| titulo_nuevo_con_historia | origen | 0,002 | 0,015 |
| titulo_nuevo_con_nota | bloque_origen | 0,036 | 0,009 |
| titulo_nuevo_con_nota | disponibilidad | 0,194 | 0,172 |
| titulo_nuevo_con_nota | generos | 0,035 | 0,063 |
| titulo_nuevo_con_nota | idioma | 0,030 | 0,009 |
| titulo_nuevo_con_nota | nota_imdb | 0,010 | 0,012 |
| titulo_nuevo_con_nota | origen | 0,008 | 0,026 |


Lectura: **estar disponible en todo el mundo es por lejos lo que más pesa** (−0,19 de AUC en películas y −0,17 en
series al mezclarlo). Sin esa variable toman su lugar los géneros y el bloque de origen. En las continuaciones,
los bloques de la temporada anterior dominan (0,21) y el resto casi no aporta.

---

## 6. Pasaporte: volumen de vistas

### 6.1 Cómo se miden las vistas

Vistas = horas ÷ duración, de los reportes "What We Watched". Para comparar títulos de distintos años se usa una
**ventana fija**: el semestre en que el título entra al Top 10 más el siguiente. Solo tienen ventana completa los
títulos que entran entre 2023H1 y 2025H2. Se cruzan por título normalizado: 87% de las películas y 86% de las series
con ventana completa.

### 6.2 Alcance y volumen van juntos


| Bloques alcanzados | Títulos con vistas | Vistas (mediana) | Vistas (media) |
|---:|---:|---:|---:|
| 1 | 3.397 | 862.500 | 1.621.469 |
| 2 | 938 | 2.950.283 | 4.220.481 |
| 3 | 435 | 5.350.515 | 6.574.459 |
| 4 | 351 | 8.414.634 | 9.401.264 |
| 5 | 302 | 11.572.253 | 13.148.801 |
| 6 | 253 | 14.492.308 | 17.409.868 |
| 7 | 268 | 23.842.567 | 27.428.201 |
| 8 | 294 | 41.400.888 | 54.255.782 |


Spearman entre bloques alcanzados y vistas: **0,70 en películas** y **0,78 en series**
(6.238 títulos). La mediana de vistas se multiplica por 48 entre 1 y 8 bloques.

Títulos más vistos en su ventana:


| Título | Tipo | Bloques | Países | Vistas |
|---|---|---:|---:|---:|
| KPop Demon Hunters | Películas | 8 | 93 | 518.220.000 |
| Squid Game: Season 2 | Series | 8 | 93 | 203.748.837 |
| Back in Action | Películas | 8 | 93 | 190.315.789 |
| Carry-On | Películas | 8 | 93 | 184.950.000 |
| Damsel | Películas | 8 | 93 | 174.163.636 |
| Adolescence: Limited Series | Series | 8 | 93 | 164.869.565 |
| Leave the World Behind | Películas | 8 | 93 | 161.492.958 |
| Rebel Ridge | Películas | 8 | 93 | 160.090.909 |
| The Union | Películas | 8 | 93 | 159.522.936 |
| Lift | Películas | 8 | 93 | 158.859.813 |
| The Mother | Películas | 8 | 93 | 153.692.308 |
| Happy Gilmore 2 | Películas | 8 | 93 | 153.610.169 |
| Extraction 2 | Películas | 8 | 93 | 151.790.323 |
| Squid Game: Season 3 | Series | 8 | 93 | 150.472.826 |
| Leo | Películas | 8 | 93 | 149.943.925 |


### 6.3 Modelo de vistas

Mismas variables y mismo corte temporal que el pasaporte; objetivo: log10(vistas en la ventana); modelo
`HistGradientBoostingRegressor`. Entrena con 2023–24 y prueba con 2025. El lift es cuántas veces más títulos del 10%
más visto hay en el 10% que marca el modelo, comparado con el azar.


| Tipo | Escenario | Spearman | IC95 inf | IC95 sup | Dif. vs titulo_nuevo | Dif. IC inf | Dif. IC sup | R² | Lift top 10% | n train | n test |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Películas | titulo_nuevo | 0,697 | 0,660 | 0,731 |  |  |  | 0,517 | 5,398 | 2.703 | 1.139 |
| Películas | titulo_nuevo_con_nota | 0,697 | 0,662 | 0,730 | -0,000 | -0,011 | 0,012 | 0,519 | 6,195 | 2.703 | 1.139 |
| Películas | titulo_nuevo_con_historia | 0,687 | 0,650 | 0,720 | -0,011 | -0,021 | -0,000 | 0,510 | 5,664 | 2.703 | 1.139 |
| Películas | sin_disponibilidad | 0,492 | 0,447 | 0,536 | -0,205 | -0,237 | -0,172 | 0,242 | 2,478 | 2.703 | 1.139 |
| Películas | solo_origen_idioma | 0,470 | 0,420 | 0,513 | -0,227 | -0,267 | -0,188 | 0,212 | 1,416 | 2.703 | 1.139 |
| Series | titulo_nuevo_con_nota | 0,725 | 0,692 | 0,758 | 0,015 | 0,003 | 0,027 | 0,516 | 5,556 | 1.492 | 904 |
| Series | titulo_nuevo_con_historia | 0,713 | 0,676 | 0,746 | 0,002 | -0,006 | 0,011 | 0,489 | 5,667 | 1.492 | 904 |
| Series | titulo_nuevo | 0,711 | 0,676 | 0,743 |  |  |  | 0,486 | 5,222 | 1.492 | 904 |
| Series | sin_disponibilidad | 0,491 | 0,430 | 0,547 | -0,219 | -0,268 | -0,171 | 0,227 | 2,333 | 1.492 | 904 |
| Series | solo_origen_idioma | 0,483 | 0,426 | 0,535 | -0,228 | -0,282 | -0,180 | 0,254 | 1,889 | 1.492 | 904 |


Importancia (R² que se pierde al mezclar el grupo), escenario titulo_nuevo_con_historia:


| Grupo de variables | Películas | Series |
|---|---:|---:|
| disponibilidad | 0,544 | 0,628 |
| bloque_origen | 0,088 | 0,114 |
| origen | 0,083 | 0,092 |
| generos | 0,067 | 0,121 |
| idioma | 0,058 | 0,028 |
| historia | 0,026 | 0,027 |


Lectura: el modelo ordena las vistas de 2025 con Spearman 0,70 (R² 0,5). Sin disponibilidad global baja a 0,49.
Pesan las mismas variables que en el alcance: la disponibilidad global explica mucho más que el resto (−0,54 y −0,63
de R²), y después origen, bloque de origen y género. La nota de IMDb mejora apenas las series (+0,015, IC 0,003–0,027).
La historia no aporta. Como alcance y volumen se mueven juntos, el alcance en bloques (disponible desde 2021) sirve
como indicador del volumen (disponible solo desde 2023).

---

## 7. Familias de historias

La sinopsis y las keywords de TMDB de cada título se convierten en un vector (modelo `all-MiniLM-L6-v2`) y se
agrupan en **30 familias con k-means, ajustado solo con los títulos de entrenamiento**. La tabla muestra las keywords
más comunes de cada familia, cuántos títulos de entrenamiento tiene, qué porcentaje llega a 6+ bloques y ejemplos
de los títulos que más viajaron.


| Familia | Keywords más comunes | Títulos (train) | % llega a 6+ bloques | Ejemplos |
|---:|---|---:|---:|---|
| 18 | superhero, based on comic, dystopia, sequel, artificial intelligence (a.i.), duringcreditsstinger | 216 | 33,8 | JUNG_E · Sonic the Hedgehog 2 · Sonic the Hedgehog |
| 6 | based on novel or book, murder, survival, horror, dystopia, gore | 264 | 30,3 | Smile · Slumberland · Infinite |
| 17 | survival, based on novel or book, based on true story, space, ship, alien | 284 | 26,8 | Journey 2: The Mysterious Island · Jurassic World · Society of the Snow |
| 4 | magic, anime, based on novel or book, adventure, 3d animation, fantasy world | 283 | 24,4 | Noah · Kingsman: The Golden Circle · Testament: The Story of Moses |
| 12 | spy, central intelligence agency (cia), terrorism, assassin, based on novel or book, fbi | 284 | 23,9 | Jason Bourne · Skyscraper · Sniper: Rogue Mission |
| 26 | based on novel or book, romance, woman director, period drama, new york city, love | 462 | 19,9 | You · You · Hypnotic |
| 28 | heist, robbery, bank robbery, based on true story, thief, duringcreditsstinger | 257 | 19,5 | Silverton Siege · I Came By · Lift |
| 24 | 3d animation, villain, sequel, animals, duringcreditsstinger, aftercreditsstinger | 296 | 19,3 | Young Sheldon · The Magician's Elephant · Despicable Me |
| 29 | based on true story, based on novel or book, soldier, 19th century, revenge, murder | 194 | 18,6 | Soulcatcher · Interceptor · Hunger |
| 14 | prison, revenge, based on novel or book, murder, lawyer, based on true story | 239 | 18,4 | Spiderhead · Sweet Girl · The Equalizer |
| 1 | murder, detective, based on novel or book, investigation, serial killer, true crime | 390 | 17,2 | Jack Reacher · Jack Reacher: Never Go Back · The Big 4 |
| 0 | competition, reality competition, prize, cooking, cooking competition, food | 104 | 16,3 | Squid Game · Squid Game · Squid Game: The Challenge |
| 2 | based on true story, world war ii, based on novel or book, nazi, 1940s, biography | 203 | 16,3 | Guillermo del Toro’s Pinocchio · The Forgotten Battle · The Great Wall |
| 23 | supernatural, ghost, halloween, demon, based on novel or book, supernatural horror | 285 | 16,1 | Seventh Son · Tarot · Hellbound |
| 5 | christmas, holiday, santa claus, based on novel or book, christmas party, romance | 134 | 15,7 | A Boy Called Christmas · That Christmas · Last Christmas |
| 25 | gangster, organized crime, drugs, drug dealer, based on novel or book, mafia | 261 | 15,3 | Nobody · 365 Days · The Brothers Sun |
| 20 | sports, based on true story, sports documentary, football (soccer), american football, biography | 184 | 14,7 | Hustle · Home Team · Schumacher |
| 27 | police, detective, los angeles, california, murder, police officer, buddy cop | 259 | 14,7 | Justice · Heat · The Fast and the Furious |
| 13 | woman director, based on novel or book, single mother, family, mother, mother son relationship | 306 | 14,4 | Sixty Minutes · Jaane Jaan · Strong Girl Nam-soon |
| 9 | high school, school, lgbt, coming of age, based on novel or book, teen drama | 229 | 13,5 | Sister Death · Sex Education · Sex Education |
| 10 | romance, dating show, love, based on novel or book, wedding, romcom | 426 | 12,4 | Single’s Inferno · Irish Wish · Intrusion |
| 21 | family, sibling relationship, family relationships, sitcom, sequel, brother | 224 | 12,1 | The Boss Baby: Family Business · GTMAX · F9: The Fast Saga |
| 22 | friendship, high school, based on novel or book, romance, coming of age, love | 296 | 11,8 | Your Place or Mine · You Are So Not Invited to My Bat Mitzvah · Happiness for Beginners |
| 16 | anime, based on manga, shounen, japan, supernatural, romance | 249 | 11,2 | Yu Yu Hakusho · Snake Eyes: G.I. Joe Origins · Godzilla Minus One |
| 7 | biography, singer, music documentary, based on true story, celebrity, music | 291 | 10,0 | Inventing Anna · Supacell · Find Me Falling |
| 19 | hospital, doctor, medical drama, medical, based on novel or book, nurse | 172 | 8,7 | Spellbound · Locked In · Blackout |
| 3 | woman director, based on novel or book, romcom, romance, love, sequel | 378 | 7,9 | Just Like Heaven · 365 Days: This Day · The Empress |
| 8 | romance, martial arts, based on novel or book, joseon dynasty (1392–1910), wuxia, costume drama | 247 | 7,7 | Young Lady and Gentleman · Kung Fu Panda 4 · Gyeongseong Creature |
| 15 | sitcom, workplace comedy, workplace, real estate, based on novel or book, chef | 275 | 6,5 | King the Land · A Family Affair · The Gentlemen |
| 11 | based on novel or book, based on true story, remake, based on manga, time travel, romance | 328 | 3,4 | Shehzada · Knights of the Zodiac · Leo |


Lectura:

- **Viajan más** (24–34%): superhéroes y ciencia ficción, terror y supervivencia, aventura y espías.
- **Viajan menos** (3–9%): comedia romántica, sitcom de oficina, drama médico, drama histórico coreano y remakes.
- Las familias son gruesas: hay títulos mal ubicados (Godzilla Minus One en anime, Kung Fu Panda 4 en drama de época).
- Como variable del modelo no suma sobre el género (secciones 5.3 y 6.3): la historia ya está casi toda en el género.

---

## 8. Mapa de historias: huecos de catálogo (resultado negativo)

`stories.py` (portado de un notebook) busca familias de historias con **alta demanda y poca oferta** en el catálogo
de películas, con las vistas de los reportes "What We Watched", y valida el índice en el tiempo: un backtest interno
(entrena con estrenos hasta 2023, valida con 2024) y un holdout final (entrena hasta 2024, valida con 2025–26).

### 8.1 Datos

Embudo de limpieza:


| Paso | Registros |
|---|---:|
| Filas leídas (película × semestre) | 72.229 |
| − basura, "Other" y notas al pie | -6 |
| − series (reportes viejos) | -6.133 |
| − sin duración ni vistas (no se pueden calcular vistas) | -3.413 |
| Registros de películas | 62.677 |
| Registros con cruce TMDB alta/media | 58.595 |
| Películas únicas (tmdb_id) | 14.560 |
| − sin sinopsis válida | -74 |
| − sin año de estreno (ni TMDB ni Netflix) | -10 |
| Películas analizables | 14.476 |


Calidad del cruce con TMDB por título (15.979 consultas únicas):


| Calidad | % de consultas |
|---|---:|
| media | 79,3 |
| alta | 13,4 |
| baja | 5,4 |
| sin_resultado | 1,9 |


- "Alta": título exacto y año ±1. "Media": título exacto, año de cine anterior al de Netflix (típico del catálogo
  viejo) o sin año para verificar. Solo se usan alta y media.
- Los cruces alta/media cubren el 96,6% de las vistas.
- Hay 582 tmdb_id con más de un título de Netflix en el mismo semestre: posibles cruces falsos.
- Falta la auditoría manual (`data/processed/stories/auditoria_cruce.csv`).
- El 10% de las películas más vistas concentra el 67% de las vistas.

Método: embeddings de sinopsis + keywords → UMAP de 15 dimensiones → HDBSCAN. Salen 84 familias en el backtest y 95
en el holdout, con 47–51% de las películas como ruido. Demanda = log10(vistas) menos la mediana de su cohorte de
estreno. Índice = 0,5 × demanda + 0,3 × baja oferta + 0,2 × baja saturación reciente.

### 8.2 Familias candidatas



**Backtest (entrena hasta 2023)**, Top 10 por índice:


| Familia | Títulos | Estrenos recientes | Demanda media | Demanda contraída | Índice | Viable | % franquicia | Presupuesto mediano (US$) | Keywords |
|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| 82 | 19 | 0 | 0,950 | 0,752 | 0,975 | no | 63,2 | 40.000.000 | buddy cop, miami, florida, action hero, los angeles, california, police officer, male friendship |
| 66 | 26 | 0 | 0,543 | 0,456 | 0,737 | sí | 3,8 | 32.000.000 | romcom, dating, falling in love, duringcreditsstinger, san francisco, california, wedding |
| 24 | 81 | 12 | 0,764 | 0,719 | 0,695 | no | 58,0 | 105.000.000 | superhero, based on comic, duringcreditsstinger, aftercreditsstinger, super power, sequel |
| 21 | 26 | 3 | 0,497 | 0,417 | 0,635 | sí | 42,3 | 71.000.000 | roman empire, ancient rome, antiquity, ancient greece, ancient world, mythology |
| 70 | 44 | 4 | 0,424 | 0,380 | 0,568 | sí | 20,5 | 22.500.000 | based on novel or book, london, england, period drama, woman director, england, 18th century |
| 30 | 25 | 1 | 0,271 | 0,226 | 0,557 | sí | 16,0 | 14.000.000 | based on novel or book, love, woman director, teenage crush, toxic relationship, based on fanfiction |
| 45 | 121 | 14 | 0,560 | 0,538 | 0,547 | sí | 32,2 | 52.000.000 | central intelligence agency (cia), spy, sequel, espionage, secret agent, assassin |
| 39 | 35 | 0 | 0,249 | 0,218 | 0,542 | sí | 48,6 | 26.000.000 | martial arts, kung fu, sequel, china, wuxia, wing chun |
| 1 | 44 | 4 | 0,378 | 0,339 | 0,540 | sí | 34,1 | 20.000.000 | sports, boxing, boxer, training, transporter, biography |
| 77 | 54 | 3 | 0,364 | 0,333 | 0,536 | sí | 27,8 | 22.000.000 | drugs, drug trafficking, marijuana, drug dealer, drug smuggling, cocaine |


**Holdout final (entrena hasta 2024)**, Top 10 por índice:


| Familia | Títulos | Estrenos recientes | Demanda media | Demanda contraída | Índice | Viable | % franquicia | Presupuesto mediano (US$) | Keywords |
|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| 90 | 16 | 0 | 0,705 | 0,537 | 0,831 | sí | 43,8 | 45.000.000 | buddy cop, action hero, miami, florida, undercover, drug smuggling, los angeles, california |
| 14 | 18 | 2 | 0,762 | 0,597 | 0,782 | no | 66,7 | 90.000.000 | dinosaur, tyrannosaurus rex, sequel, scientist, island, dna |
| 18 | 17 | 0 | 0,576 | 0,445 | 0,766 | no | 76,5 | 102.000.000 | artificial intelligence (a.i.), dystopia, cyborg, sequel, cyberpunk, man vs machine |
| 48 | 31 | 6 | 0,711 | 0,613 | 0,678 | sí | 12,9 | 107.500.000 | female protagonist, 3d animation, based on toy, princess, magic, mermaid |
| 13 | 110 | 19 | 0,829 | 0,793 | 0,668 | no | 57,3 | 90.000.000 | superhero, based on comic, duringcreditsstinger, super power, villain, aftercreditsstinger |
| 29 | 39 | 6 | 0,642 | 0,569 | 0,652 | sí | 43,6 | 75.000.000 | roman empire, antiquity, ancient rome, ancient greece, ancient world, sword fight |
| 45 | 54 | 4 | 0,566 | 0,518 | 0,639 | sí | 42,6 | 70.000.000 | dragon, magic, 3d animation, based on novel or book, sword and sorcery, sequel |
| 65 | 28 | 1 | 0,404 | 0,343 | 0,625 | sí | 7,1 | 30.000.000 | terrorism, based on true story, based on novel or book, bomb, nuclear submarine, submarine |
| 22 | 31 | 5 | 0,545 | 0,469 | 0,609 | no | 51,6 | 35.000.000 | zombie, dystopia, zombie apocalypse, based on video game, post-apocalyptic future, sequel |
| 59 | 49 | 6 | 0,549 | 0,498 | 0,604 | no | 57,1 | 40.000.000 | vampire, werewolf, based on novel or book, halloween, urban gothic, sequel |


### 8.3 Validación fuera de muestra

Demanda ajustada = log10(vistas) sobre la mediana de su cohorte (0 = típico, 1 = 10 veces la mediana).



**Backtest: estrenos 2024**


| Estrategia | n | Vistas (mediana) | Demanda ajustada (mediana) | IC95 inf | IC95 sup | % sobre su cohorte | Vistas sin el top 1 | Demanda sin el top 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Top 3 huecos (índice) | 5 | 847.826 | 0,009 | -1,119 | 1,722 | 60,0 | 488.429 | -0,399 |
| Top 3 huecos VIABLES (recomendación) | 1 | 4.550.000 | -0,312 | -0,312 | -0,312 | 0,0 |  |  |
| Top 3 por demanda sola (sin oferta) | 7 | 3.707.865 | 0,787 | -0,808 | 1,148 | 71,4 | 2.277.846 | 0,398 |
| Baseline género más visto (Adventure) | 44 | 8.456.293 | 0,472 | -0,054 | 0,667 | 63,6 | 8.147.368 | 0,470 |
| Baseline franquicias / secuelas | 85 | 2.878.049 | 0,178 | -0,030 | 0,333 | 60,0 | 2.858.667 | 0,161 |
| Top huecos SIN franquicias | 2 | 22.303.223 | 0,866 | 0,009 | 1,722 | 100,0 | 847.826 | 0,009 |
| Resto (fuera del Top huecos) | 595 | 1.955.556 | 0,000 | -0,045 | 0,081 | 49,6 | 1.942.063 | -0,001 |
| Todos los estrenos del test | 600 | 1.942.063 | 0,000 | -0,044 | 0,078 | 49,7 | 1.928.571 | 0,000 |


**Holdout final: estrenos 2025–26**


| Estrategia | n | Vistas (mediana) | Demanda ajustada (mediana) | IC95 inf | IC95 sup | % sobre su cohorte | Vistas sin el top 1 | Demanda sin el top 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Top 3 huecos (índice) | 1 | 25.835.821 | 1,360 | 1,360 | 1,360 | 100,0 |  |  |
| Top 3 huecos VIABLES (recomendación) | 2 | 4.925.560 | 0,160 | -0,297 | 0,616 | 50,0 | 4.524.590 | -0,297 |
| Top 3 por demanda sola (sin oferta) | 12 | 4.925.560 | 0,457 | -0,041 | 0,905 | 75,0 | 4.524.590 | 0,405 |
| Baseline género más visto (Adventure) | 63 | 1.375.000 | 0,022 | -0,153 | 0,147 | 52,4 | 1.357.143 | 0,019 |
| Baseline franquicias / secuelas | 146 | 3.342.922 | 0,156 | 0,030 | 0,277 | 61,6 | 3.307.692 | 0,147 |
| Top huecos SIN franquicias | 0 |  |  |  |  |  |  |  |
| Resto (fuera del Top huecos) | 989 | 2.241.758 | 0,000 | -0,038 | 0,033 | 49,8 | 2.238.526 | -0,000 |
| Todos los estrenos del test | 990 | 2.245.879 | 0,000 | -0,039 | 0,035 | 49,9 | 2.241.758 | 0,000 |


Pruebas estadísticas:

| Corrida | Estrategia | n | Dif. de mediana vs resto | IC95% | p permutación | p Mann-Whitney | Spearman por familia |
|---|---|---:|---:|---|---:|---:|---|
| Backtest 2024 | Top 3 huecos | 5 | 0,009 | −1,12; 1,73 | 0,602 | 0,446 | ρ = −0,19 (p = 0,57; 11 familias) |
| Backtest 2024 | Top 3 viables | 1 | −0,312 | — | 0,901 | — | |
| Holdout 2025–26 | Top 3 huecos | 1 | 1,360 | — | 0,006 | — | ρ = 0,44 (p = 0,10; 15 familias) |
| Holdout 2025–26 | Top 3 viables | 2 | 0,160 | −0,32; 0,64 | 0,349 | 0,339 | |

### 8.4 Estabilidad del ranking frente a los pesos del índice

% de 500 sorteos de pesos aleatorios en que cada familia queda en el Top 3:


| Familia (backtest) | % en Top 3 (backtest) | Índice (backtest) | Familia (holdout) | % en Top 3 (holdout) | Índice (holdout) |
|---:|---:|---:|---:|---:|---:|
| 82 | 99,4 | 0,975 | 90 | 96,0 | 0,831 |
| 66 | 89,8 | 0,737 | 18 | 80,0 | 0,766 |
| 24 | 33,2 | 0,695 | 14 | 55,8 | 0,782 |
| 39 | 30,2 | 0,542 | 51 | 33,6 | 0,543 |
| 50 | 29,0 | 0,533 | 13 | 19,6 | 0,668 |
| 21 | 7,4 | 0,635 | 48 | 4,8 | 0,678 |
| 45 | 4,0 | 0,547 | 87 | 3,4 | 0,570 |
| 15 | 2,8 | 0,389 | 58 | 2,2 | 0,554 |


### 8.5 Conclusión

El índice **no valida**:

- En el backtest el Top 3 rinde igual que el resto (p = 0,60) y el ranking de familias no anticipa la demanda futura
  (Spearman −0,19).
- En el holdout cae **un solo estreno** en el Top 3 (*Jurassic World Rebirth*, una franquicia). El p = 0,006 sale de
  ese único título y no prueba nada.
- **La demanda sola rinde igual o mejor que el índice** en las dos corridas: la parte de "poca oferta" no suma.
- Los "huecos" son **franquicias**: la familia #1 del holdout es Bad Boys, Beverly Hills Cop y 21 Jump Street. Tiene
  pocos títulos porque es una marca, no porque falte oferta, y no recibió estrenos en 2025–26.
- **Sesgo de supervivencia:** los títulos con menos de 50 mil vistas quedan ocultos en "Other". Las familias con
  muchos fracasos parecen tener poca oferta y mucha demanda.

---

## 9. Limitaciones

- **Una sola división temporal** (train hasta 2024, test 2025–26): el bootstrap mide la incertidumbre de la muestra
  de prueba, no la de elegir otro corte.
- **Disponibilidad global**: sale de los mismos reportes que las vistas y se asume que Netflix la decide antes del
  estreno. Si algún reporte marca el título como global, se toma como global. Sin esa variable el modelo baja a AUC 0,73.
- **Rusia** queda afuera (Netflix salió en marzo de 2022).
- **"Original de Netflix"** solo se detecta en series.
- **Cruces por nombre:** Netflix ↔ IMDb (87%), reportes ↔ pasaporte (86–87%), y en `stories.py` el cruce con TMDB es
  por título (79% de calidad "media", 582 tmdb_id repetidos, sin auditoría manual).
- **Hofstede** cubre 59 de los 93 países; el PBI falta en 6 (Taiwán y territorios franceses).
- **CEPII** es de 2004.
- **2023H1** no trae duración: se toma la de otros reportes y el 21% de sus filas queda sin vistas.
- **"Other"** oculta los títulos con menos de 50 mil vistas: la oferta del mapa de historias está subestimada.
- **Datos de IMDb:** uso personal / no comercial.

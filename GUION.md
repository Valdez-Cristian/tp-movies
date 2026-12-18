# Guion de presentación: Pasaporte cultural

Duración sugerida: unos 12–15 minutos. Entre corchetes, lo que hay que mostrar en pantalla.
Los números salen de la corrida del 18/12/2026 (`RESULTADOS.md`).

---

## 1. Apertura (30 s) — [Página "Preguntas e hipótesis"]

> "Cada semana Netflix publica los 10 títulos más vistos en cada país. Juntamos cinco años y medio de esos rankings,
> en 93 países, y nos hicimos tres preguntas: ¿qué países tienen el mismo gusto?, ¿por qué? y ¿qué contenido cruza
> fronteras? La última, además, la convertimos en un modelo que predice antes del estreno si un título va a viajar."

## 2. La idea clave: gusto vs. catálogo (1 min) — [sección "La idea"]

> "El Top 10 mezcla dos cosas: lo que la gente elige y lo que hay disponible. Una película licenciada puede estar en
> Argentina y no en México, así que si no entra al Top 10 de México no sabemos si es porque no gusta o porque no está.
> Las **series originales de Netflix** se estrenan en todo el mundo a la vez: mismo catálogo para todos. Si dos
> países coinciden en los originales, es gusto. Por eso medimos el **gusto** con los originales y el **mercado** con
> todos los títulos. La diferencia entre los dos es el efecto del licenciamiento."

Esta idea es la base de todo: si te preguntan "¿por qué solo originales?", la respuesta es esta.

## 3. Las 7 hipótesis (3–4 min) — [recorrer las tarjetas H1…H7]

Para cada una: qué afirma, cómo se prueba y qué dio. Lo que dio no figura en la tarjeta: decilo vos.

| | Hipótesis | Cómo se prueba | Qué dio |
|---|---|---|---|
| **H1** | Los países forman bloques de gusto estables que no son solo continentes o idiomas. | k-means sobre la similitud de presencia en originales; K elegido con silhouette; estabilidad en 100 submuestras. | **Se confirma.** 8 bloques, estabilidad media 0,95. Hay sorpresas: Japón, Corea y Taiwán aparte del sudeste asiático; la anglosfera junto con nórdicos, bálticos y Sudáfrica. |
| **H2** | La cercanía cultural explica el gusto mejor que la geografía, y la migración, la frontera y la colonia también acercan. | Regresión sobre todos los pares de países, con aporte único de cada variable y p-valores por permutación (QAP). | **Se confirma a medias.** La distancia cultural (Hofstede) pesa más que la geográfica; después idioma y región. Migración, frontera y pasado colonial **no** aportan. |
| **H3** | El licenciamiento por territorio separa países de gusto parecido. | Bloques de gusto (originales) vs. de mercado (todos los títulos). | **Se confirma.** Con todo el catálogo, Japón y Corea se funden con el sudeste asiático, Turquía pasa a Europa, Francia se va con sus territorios. Oportunidad: licenciar en bloque. |
| **H4** | Algunos orígenes cruzan bloques mucho más que otros. | % de títulos que llega a 6+ de 8 bloques, según país de origen. | **Se confirma.** EE.UU. 23 %, Reino Unido 20 %, Corea 17 % (primer origen no anglófono), España y Alemania ~17 %. Japón, India ~7 %; sudeste asiático 1–3 %. |
| **H5** | Se puede anticipar antes del estreno si un título va a viajar. | Modelo entrenado hasta 2024, probado en 2025–26. | **Se confirma.** AUC 0,84 en películas y 0,79 en series. (Lo detallo en "¿Va a viajar?") |
| **H6** | Lo que cruza más bloques también se ve más. | Spearman entre bloques alcanzados y vistas de los reportes "What We Watched". | **Se confirma.** Spearman 0,70 (películas) y 0,78 (series). La mediana pasa de 0,9 M de vistas (1 bloque) a 41 M (8 bloques). |
| **H7** | El tipo de historia define si un título viaja, más allá del género. | Sinopsis agrupadas en 30 familias (embeddings) y su aporte al modelo. | **Se rechaza.** Hay historias que viajan más (ciencia ficción, terror, espías) pero como variable no suma sobre el género: la historia ya está casi toda en el género. |

Frase de cierre de la sección:

> "No todas se confirmaron, y eso también es un resultado: la migración y el pasado colonial no explican el gusto, y
> la trama no agrega nada sobre el género."

---

## 4. EDA del Netflix Top 10 (3 min) — [Página "Netflix Top 10"]

### La ficha
> "La base es el Top 10 semanal por país: 10 películas y 10 series por semana, desde julio de 2021 hasta diciembre de
> 2026. Son 284 semanas, 93 países y 528.940 filas. Sacamos a Rusia porque Netflix se fue en marzo de 2022 y solo
> tenía 35 semanas. Contando cada temporada aparte, son 14.264 títulos."

Unidad de análisis: **país × semana × puesto**. Para el pasaporte la unidad es el **título-temporada**
(Squid Game T1 y T2 son títulos distintos).

### Gráfico 1: Cuántos títulos distintos entran por semana
> "Si cada país tuviera un Top 10 propio, habría 930 títulos distintos por semana (93 × 10). Hay entre 70 y 235: en
> películas, alrededor de 150 por semana, y en series alrededor de 100. Muchos títulos se repiten entre países, y
> justamente eso permite medir parecidos."

Las series varían menos que las películas: los originales en serie se estrenan globalmente y ocupan muchos Top 10 a la vez.

### Gráfico 2: Mapa, qué tan local es cada país
> "Esto es el porcentaje de los títulos de un país que no entraron al Top 10 de ningún otro. Los más locales son Japón
> (38 %), Corea (28 %), Tailandia (16 %), Taiwán (13 %) e Indonesia (11 %): mercados con mucha producción propia.
> En el otro extremo, Costa Rica, Honduras o Bahréin tienen 0 %: todo lo que ven también entra en otros países."

Esto ya anticipa H1 y H4: Asia oriental es un mundo aparte y lo asiático viaja poco.

### Gráfico 3: A cuántos países llega un título
> "La distribución es muy desigual, por eso la escala es logarítmica. La mediana es 3 países; el 36 % de los títulos
> entra en un solo país y solo 137 llegan a los 93. La mayoría del contenido es local; viajar es la excepción."

### Gráfico 4: Cuántas semanas se queda
> "El 36 % de las veces un título dura una sola semana en el Top 10 de un país. Las series duran más que las
> películas: en promedio, 3,1 semanas contra 2,2 (el 32 % de las series dura una sola semana, contra el 39 % de las
> películas)."

### Top 10 global
> "Netflix publica además un ranking global con horas vistas. No lo usamos para los bloques (no dice en qué país se
> vio), solo para describir cada título. Los más vistos: Squid Game T1 (2.700 M de horas), Stranger Things 4 y
> Wednesday."

Cierre del EDA:
> "Lo que nos llevamos de los datos: el contenido es mayormente local, hay países muy cerrados (Asia oriental) y otros
> muy abiertos, y que un título entre en muchos países es raro. Eso es lo que queremos predecir."

---

## 5. "¿Va a viajar?" (5–6 min)

### 5.0 Conceptos que tenés que manejar

**Bloque alcanzado.** Un título "llega" a un bloque si entró al Top 10 de **al menos un país** de ese bloque.
Hay 8 bloques, así que cada título alcanza de 1 a 8.

**Viajar = llegar a 6 o más de los 8 bloques.** Es una **clasificación binaria** (sí/no). El 6 es un corte
exigente: en el conjunto de prueba viaja el 9 % de las películas y el 14 % de las series. El gráfico "Con cualquier
umbral" muestra que el resultado no depende de haber elegido 6.

**Datos previos al estreno.** Solo variables que se conocen antes de que el título salga:
- **País de origen** (los 20 más frecuentes; el resto, "otro") y **bloque de origen** (el bloque de gusto de ese país).
- **Idioma original** (los 15 más frecuentes, más una marca de "inglés").
- **Géneros** de IMDb (drama, acción, comedia…; puede tener varios).
- **Disponibilidad:** si está **disponible en todo el mundo** (según los reportes de Netflix) y, en series, si es
  **original de Netflix** (según TMDB).

**Validación temporal (train/test por fecha).** Entrena con títulos que entraron al Top 10 **antes de 2025** y se
evalúa con los de **2025–26**. Es más honesto que un split al azar: simula usar el modelo en el futuro con lo
aprendido en el pasado. Se descartan los títulos que ya estaban la primera semana (no sabemos cuándo empezaron) y
los de las últimas 8 semanas (todavía no tuvieron tiempo de viajar): esto se llama **censura**.

**Gradient boosting** (`HistGradientBoostingClassifier` de scikit-learn). Muchos árboles de decisión chicos en
secuencia, donde cada uno corrige los errores de los anteriores. Es el estándar para datos tabulares y capta
interacciones (por ejemplo, "coreano + thriller" se comporta distinto de "coreano + romance"). Películas y series
tienen un modelo cada una porque viajan con tasas y señales distintas.

**AUC (área bajo la curva ROC).** Si tomás al azar un título que viajó y uno que no, el AUC es la probabilidad de que
el modelo le dé más puntaje al que viajó. 0,5 = tirar una moneda; 1 = perfecto. **No depende del umbral de
probabilidad** y sirve cuando las clases están desbalanceadas (solo el 9–14 % viaja; un modelo que diga siempre
"no viaja" acertaría el 90 %, pero tendría AUC 0,5).

**IC95 % por bootstrap.** Se remuestrea el conjunto de prueba 1.000 veces con reposición y se recalcula el AUC; el
intervalo va del percentil 2,5 al 97,5. Dice cuánto podría variar el resultado con otros títulos. La comparación
entre modelos es **pareada**: los dos se evalúan sobre los mismos títulos remuestreados.

**Precisión en el top 10 % y lift.** Ordenás los títulos de prueba por la probabilidad que da el modelo y te quedás
con el 10 % más alto. **Precisión** = qué parte de esos viajó de verdad. **Lift** = precisión ÷ tasa base. Lift 4,9
significa que en el 10 % marcado hay 4,9 veces más títulos que viajan que eligiendo al azar. Es la métrica de
negocio: "si solo puedo doblar o promocionar el 10 % de los estrenos, ¿cuántos aciertos gano?".

**Importancia por permutación.** Se mezclan al azar los valores de un grupo de variables (por ejemplo, todos los
géneros) en el conjunto de prueba y se mide cuánto AUC se pierde. Si se pierde mucho, el modelo dependía de eso.
Se hace por **grupo** y no por columna suelta, porque cada grupo tiene muchas columnas.

**Spearman.** Correlación de **rangos**: mide si dos cosas se ordenan igual, sin suponer una relación lineal. Va de
−1 a 1. Se usa en las vistas porque importa ordenar bien los títulos y las vistas son muy asimétricas.

**R².** Proporción de la variación de las vistas (en log) que explica el modelo. 0,5 = explica la mitad.

**Embeddings + k-means (familias de historias).** Cada sinopsis de TMDB se convierte en un vector de números con un
modelo de lenguaje (`all-MiniLM-L6-v2`): sinopsis con significado parecido quedan cerca. Después k-means agrupa esos
vectores en 30 familias. Se ajusta **solo con títulos de entrenamiento** para no filtrar información del test.

### 5.1 La página, de arriba abajo — [Página "¿Va a viajar?"]

**Selector "Qué sabe el modelo"** (3 escenarios):
- *Todo lo que se sabe antes del estreno* (el modelo principal).
- *Sin saber si sale en todo el mundo*: saca disponibilidad y original. Existe por si se objeta que eso no se
  conoce antes.
- *Solo origen e idioma*: el piso, lo mínimo que sabés de cualquier título.

> "Cambiando el escenario se ve cuánto aporta cada tipo de información."

**Tarjetas de Películas y Series** (escenario completo):
> "En películas, el modelo ordena bien un par viaja/no viaja el 84 % de las veces (AUC 0,84, IC95 % 0,81–0,87). Del
> 10 % que marca como más probable, viaja el 44 %, casi 5 veces el promedio del 9 %. En series, AUC 0,79 (0,76–0,82);
> del 10 % marcado viaja el 58 %, 4,2 veces el promedio del 14 %."

Al cambiar el escenario:

| Escenario | AUC películas | AUC series | Lift top 10 % |
|---|---:|---:|---:|
| Todo lo previo al estreno | 0,84 | 0,79 | 4,9 / 4,2 |
| Sin disponibilidad global | 0,73 | 0,73 | 2,7 / 3,0 |
| Solo origen e idioma | 0,68 | 0,65 | 1,9 / 1,7 |

> "Aun sin saber si sale en todo el mundo, el modelo sirve: AUC 0,73 y el triple de aciertos que el azar."

**Gráfico "Con cualquier umbral":**
> "Eje X: cuántos bloques hacen falta para decir que viaja, de 2 a 8. El AUC queda entre 0,82 y 0,88 en películas y
> entre 0,75 y 0,92 en series, siempre lejos de la línea del azar (0,5). La conclusión no depende de haber elegido 6.
> Cuanto más exigente el umbral, mejor predice: los que llegan a los 8 bloques son pocos y muy reconocibles."

**Gráfico "Qué pesa en la predicción":**
> "Cada barra es cuánto AUC se pierde si mezclamos esa variable. Estar disponible en todo el mundo es por lejos lo que
> más pesa: se pierden 0,20 en películas y 0,17 en series. Después vienen géneros, idioma, bloque de origen y origen,
> con 0,01 a 0,06. Sin disponibilidad, los géneros y el bloque de origen toman su lugar. La nota de IMDb no suma en
> películas y en series apenas 0,01, y además se conoce después del estreno, así que no la usamos."

Interpretación de negocio: lo que más decide si un título viaja es una **decisión de Netflix** (lanzarlo en todo el
mundo), no una característica del contenido.

**"También predice cuánto se va a ver":**
> "Con las mismas variables pero prediciendo el log de las vistas, el modelo ordena los títulos de 2025 con Spearman
> 0,70 en películas y 0,71 en series (R² ≈ 0,5). Su 10 % marcado tiene 5 veces más títulos del 10 % más visto que el
> azar. Como alcance y volumen van juntos, predecir uno sirve para el otro."

Por qué en log: las vistas van de 50 mil a 500 millones; sin log, unos pocos éxitos dominarían el error.

**"Qué historias viajan":**
> "Agrupamos las sinopsis en 30 familias. Ciencia ficción y superhéroes, terror y supervivencia, y espías llegan a 6+
> bloques en 24–34 % de los casos. Comedia romántica, sitcom de oficina, drama médico y drama histórico coreano, en
> 3–9 %. Pero si agregamos la familia al modelo, no mejora: +0,006 de AUC en películas, con un intervalo que toca el
> 0, y −0,004 en series. La historia ya está contenida en el género."

### 5.2 Cierre

> "Con datos que se conocen antes del estreno podemos decir qué títulos tienen pasaporte: el 10 % que marca el modelo
> tiene 4 a 5 veces más títulos que viajan que el promedio. Sirve para priorizar doblaje, subtítulos y promoción
> antes de saber cómo le va. Y en resumen: un título viaja sobre todo si sale en todo el mundo, si es de EE.UU.,
> Reino Unido o Corea, y si es de ciencia ficción, terror o acción; casi no viaja si es una comedia romántica del
> sudeste asiático."

---

## 6. Preguntas probables y respuestas

**1. ¿No es trampa usar "disponible en todo el mundo"? Eso se sabe después.**
Netflix decide antes del estreno en qué países lo lanza, así que en la práctica se conoce de antemano. Igual, por
esa objeción hay un escenario sin esa variable: el AUC baja a 0,73 pero el modelo sigue sirviendo (lift ~3). Una
limitación honesta: el dato sale de los reportes semestrales, que empiezan en 2023 y cubren ~83 % de los títulos, y
si algún reporte lo marca como global se toma como global aunque la disponibilidad haya cambiado.

**2. ¿Por qué AUC y no accuracy?**
Porque las clases están desbalanceadas: viaja solo el 9–14 %. Un modelo que diga siempre "no viaja" tendría 90 % de
accuracy y no serviría para nada. El AUC mide si el modelo **ordena** bien y no depende del umbral de probabilidad;
y para negocio sumamos el lift en el top 10 %.

**3. ¿Por qué validación temporal y no un split aleatorio o cross-validation?**
Porque el uso real es predecir estrenos futuros. Con un split al azar, el modelo aprendería de títulos de 2025 para
predecir otros de 2025 (mismas tendencias, mismas temporadas de una serie) y daría un resultado optimista. Entrenar
hasta 2024 y probar en 2025–26 simula usarlo de verdad.

**4. ¿Por qué 6 bloques y no otro número?**
Es un corte exigente que separa "éxito internacional" (tres cuartos de los bloques) de "éxito regional". Pero no depende de eso: probamos todos los umbrales de 2 a 8 y el AUC va de 0,75 a 0,92.

**5. ¿Por qué gradient boosting y no una regresión logística?**
Es el estándar para datos tabulares con muchas variables categóricas y capta interacciones (origen × género,
idioma × disponibilidad) sin tener que armarlas a mano. Está regularizado (hojas con al menos 40 títulos,
penalización L2) para no sobreajustar, y la prueba fuera de muestra (2025–26) es la garantía de que generaliza.

**6. ¿Cómo se definieron los 8 bloques y qué tan confiables son?**
k-means sobre la similitud entre países (correlación de qué series originales entraron a su Top 10). K = 8 porque
ahí el silhouette es casi el máximo (0,294 vs. 0,299 con K = 6) y es donde k-means y el clustering jerárquico
coinciden (ARI 0,75). En 100 submuestras de títulos, cada país cae en su mismo bloque el 95 % de las veces en
promedio. Los países bisagra (menos estables) son Maldivas, Sri Lanka, Turquía, Líbano, Marruecos y Francia.

**7. ¿Por qué la nota de IMDb no ayuda? Uno pensaría que lo bueno viaja.**
Primero, la nota se conoce después del estreno, así que no sirve para anticipar. Segundo, aun incluyéndola, en
películas no suma (+0,004, el intervalo cruza el 0) y en series apenas (+0,01). Lo que viaja depende más de la
distribución y del tipo de contenido que de la calidad percibida: hay títulos muy bien puntuados que no salen de su
país porque no están disponibles afuera o están en un idioma poco exportado.

**8. ¿Hay alguna fuga de información (data leakage)?**
Lo cuidamos en lo principal: corte temporal estricto, y las familias de historias se ajustan solo con
entrenamiento. Hay dos puntos a reconocer: (a) los bloques de gusto se calcularon con todo el período, incluido
2025–26, y se usan como variable "bloque de origen"; es una variable de peso bajo (≈0,02–0,04 de AUC) y los bloques
son muy estables, así que el efecto es menor; (b) la disponibilidad global sale de reportes que se publican después
(ver pregunta 1).

**Extra: ¿cómo cuentan las vistas si Netflix solo da horas?**
Vistas = horas vistas ÷ duración del título, de los reportes "What We Watched". Se suma el semestre en que el título
entra al Top 10 y el siguiente, para comparar títulos de distintos años con la misma ventana. Los títulos con menos
de 50 mil vistas no aparecen (Netflix los agrupa en "Other").

**Extra: ¿qué valor de negocio tiene?**
Tres usos: dónde producir local (un contenido pensado para un país puede pensarse para todo su bloque), qué
licenciar en bloque (pares de países con gusto parecido pero catálogo distinto) y qué producciones priorizar para
doblaje y promoción internacional antes del estreno.

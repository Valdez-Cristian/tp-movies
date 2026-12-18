# Idea

**Pasaporte cultural: los bloques del streaming y qué contenido cruza fronteras.**

1. **Bloques de gusto.** Agrupando 93 países (k-means, 8 bloques) por qué originales de Netflix entran a su
   Top 10 aparecen bloques que no son obvios: Japón, Corea y Taiwán aparte del sudeste asiático; la anglosfera
   unida a nórdicos, bálticos y Sudáfrica; un bloque anglófono/francófono de África, el Caribe y los territorios
   franceses, unido por el contenido africano (Sudáfrica y Nigeria): Sudáfrica es el estudio de un bloque al que
   no pertenece (su audiencia va con la anglosfera). Estabilidad media 0,95 en submuestras; los países bisagra son Maldivas, Sri Lanka, Turquía,
   Líbano, Marruecos y Francia.
2. **Qué los explica.** Con el mismo catálogo para todos, la distancia cultural (Hofstede) pesa más que la
   geográfica; luego idioma y región. Migración, frontera y pasado colonial no aportan.
3. **Brecha de licencia.** Con todos los títulos (catálogo real) los bloques cambian: Japón y Corea se funden con
   el sudeste asiático, Turquía pasa a Europa, Francia se va con sus territorios y los bálticos dejan la
   anglosfera. El licenciamiento por territorio separa audiencias de gusto parecido → oportunidad de licenciar en bloque.
4. **Pasaporte.** Qué títulos cruzan bloques: EE.UU. y Reino Unido lideran (20–23% llega a 6+ de 8 bloques);
   Corea es el primer origen no anglófono (17%), seguido de España y Alemania; lo japonés, brasileño e indio
   casi no cruza (~7%) y el sudeste asiático menos (0–3%).
   Predicción antes del estreno (probada en 2025–26, umbral 6+ bloques): AUC 0,84 en películas (IC95 % 0,81–0,87)
   y 0,79 en series (0,76–0,82); del 10% que el modelo marca viajan 4–5 veces más títulos que el promedio. Lo que
   más pesa es estar disponible en todo el mundo (reportes de Netflix), luego género, idioma y bloque de origen.
   Sin esa variable (por si se objeta que no se conoce antes del estreno) el modelo sigue sirviendo: AUC 0,73 en
   películas y series (IC95 % 0,69–0,76), lift ~3. La nota de IMDb no aporta en películas y en series suma apenas
   +0,01 (IC95 % 0,00–0,02), y además se conoce después del estreno.
   El resultado se sostiene con cualquier umbral de 2 a 8 bloques (AUC 0,75–0,92).
   **Qué historias viajan:** agrupando las sinopsis de TMDB en 30 familias (embeddings + k-means, solo con train),
   ciencia ficción/superhéroes, terror/supervivencia y espías llegan a 6+ bloques en 24–34% de los casos; comedia
   romántica, sitcom, drama médico y drama histórico coreano en 3–9%. Como variable del modelo no suma sobre el
   género: películas +0,006 de AUC (IC95 % pareado 0,000–0,011), series −0,004 (−0,012–0,002), y en vistas nada.
   La historia ya está casi toda en el género.
   **Volumen además de alcance:** con las vistas de los reportes "What We Watched" (semestre de entrada al Top 10 y
   el siguiente; 6.238 títulos, 86% de cobertura), viajar y ser visto van juntos: Spearman 0,70 en películas y
   0,78 en series, y la mediana de vistas pasa de 0,9 M (1 bloque) a 41 M (8 bloques). El mismo modelo previo al
   estreno ordena las vistas de 2025 con Spearman 0,70 (IC95 % 0,66–0,74; R² 0,5; sin disponibilidad global 0,49)
   y su 10% marcado tiene 5 veces más títulos del
   10% más visto que el azar. Pesa lo mismo que en el alcance: estar disponible en todo el mundo, muy por encima
   de origen, bloque de origen y género.
5. **Huecos de catálogo (resultado negativo).** Se probó un índice "alta demanda + baja oferta" por familia de
   historias con las vistas de los reportes "What We Watched" (14.476 películas, 2023–2026H1). No valida fuera de
   muestra: en el backtest 2024 el Top 3 rinde igual que el resto (p=0,60, Spearman −0,19) y en el holdout 2025–26
   solo cae 1 estreno (Jurassic World Rebirth). La demanda sola rinde igual o mejor que el índice. Los "huecos" que
   encuentra son franquicias (Bad Boys, Jurassic, superhéroes): tienen pocos títulos porque son una marca, no por
   falta de oferta, y los títulos con menos de 50 mil vistas quedan ocultos en "Other" (sesgo de supervivencia).

Valor de negocio: dónde producir local, qué licenciar en bloque y qué producciones pueden viajar.

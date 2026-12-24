# Distribución Mundial de Aeropuertos y Rutas Aéreas: Análisis Geoespacial en QGIS con Énfasis en América Latina

**Actividad:** Exploración, visualización cartográfica y análisis de patrones geográficos con QGIS  
**Alcance espacial:** Global (177 países/territorios en capa base, 247 códigos ISO en inventario) con acercamiento regional a América Latina y el Caribe y detalle satelital del Corredor Andino  
**Herramienta principal:** QGIS 4.4.0 (PyQGIS + GeoPackage + Print Layouts)  
**Fuentes abiertas:** OurAirports, OpenFlights y Natural Earth (1:110m)  
**Mapas base reales:** ESRI World Dark Gray Canvas, OpenStreetMap y ESRI World Imagery (satelital)  

---

## Resumen Ejecutivo

Este proyecto demuestra cómo los Sistemas de Información Geográfica (SIG) permiten transformar grandes volúmenes de registros tabulares en conocimiento espacial comprensible. A partir de **86 585 registros crudos de infraestructura aeroportuaria** (OurAirports) y **67 663 registros de rutas comerciales** (OpenFlights), se construyó un GeoPackage unificado (`datos/procesados/aeropuertos_vuelos.gpkg`) con **72 796 instalaciones activas**, **3 419 aeropuertos comerciales con rutas** y **19 239 arcos geodésicos únicos** (calculados sobre el elipsoide WGS84 y divididos correctamente en el antimeridiano ±180°).

Los mapas y estadísticas revelan **cuatro patrones geográficos fundamentales**:

1. **Asimetría hemisférica de la infraestructura:** América del Norte (incluyendo Centroamérica y el Caribe) concentra el **42.13 %** de las instalaciones activas del mundo (**30 669**), seguida de América del Sur (**16.46 %**), Asia (**15.70 %**) y Europa (**14.84 %**), mientras que África (**5.37 %**) y Oceanía (**5.44 %**) muestran una cobertura mucho más dispersa.
2. **Arquitectura *hub-and-spoke* altamente concentrada (efecto Pareto):** Apenas el **10 % de los aeropuertos comerciales** (**342 nodos**) concentra el **62.07 %** de todas las conexiones globales. La mediana mundial es de solo **3 destinos únicos**, frente a mega-hubs como Ámsterdam (`AMS`, **248**), Fráncfort (`FRA`, **244**), París (`CDG`, **240**), Estambul (`IST`, **236**) y Atlanta (`ATL`, **217**).
3. **Dualidad de distancias en la red aérea:** El **61.75 %** de las rutas únicas del planeta son de corta distancia (< 1 500 km), con una mediana global de **1 134.2 km**. En América Latina, el **60.42 %** de las rutas son intra-regionales (mediana **562.9 km**), mientras que el **39.58 %** corresponden a puentes intercontinentales (mediana **2 641.8 km**, media **3 759.5 km**).
4. **Condicionamiento físico en América Latina (Cordillera de los Andes):** En la región existen **477 aeropuertos comerciales con rutas**, de los cuales **20 operan por encima de los 2 500 m s.n.m.**, encabezados por El Alto/La Paz (`LPB`, **4 070.6 m**), Potosí (`POI`, **3 938.6 m**), Juliaca (`JUL`, **3 825.8 m**), Oruro (`ORU`, **3 703.9 m**) y Cusco (`CUZ`, **3 310.1 m**). Paradójicamente, la correlación entre altitud y destinos es prácticamente nula (`r = 0.059`), porque grandes capitales emplazadas en altiplanos y valles elevados —como Ciudad de México (`MEX`, **2 229.9 m**, **95 destinos**), Bogotá (`BOG`, **2 548.4 m**, **74 destinos**) y Quito (`UIO`, **2 389.9 m**, **26 destinos**)— compensan la restricción topográfica con centralidad demográfica y económica.

---

## 1. Introducción y Objetivo

La red de transporte aéreo constituye una de las infraestructuras más expresivas de la geografía humana moderna: refleja simultáneamente dónde se concentra la población, cómo se distribuye la actividad económica, qué barreras físicas dificultan el transporte terrestre y cuáles ciudades actúan como nodos articuladores entre continentes.

El objetivo de esta actividad no es únicamente elaborar un mapa visualmente atractivo, sino **seleccionar, explorar, limpiar, integrar y analizar datasets geográficos reales en QGIS** sobre mapas base e imágenes satelitales para responder preguntas espaciales concretas:

- ¿Cómo se distribuyen los aeropuertos en el mundo y qué diferencias existen entre tipos de instalación y continentes?
- ¿Qué tan concentradas están las rutas aéreas en torno a grandes *hubs* y cómo se ve esa estructura sobre un mapa global?
- ¿Qué diferencias existen entre las rutas de corto alcance y los corredores intercontinentales?
- ¿Cómo influye el relieve de América Latina —en especial la Cordillera de los Andes— en la ubicación, altitud y conectividad de los aeropuertos?

---

## 2. Selección, Exploración y Calidad de los Datasets

Para lograr un análisis riguroso que combine **infraestructura aeroportuaria actualizada**, **conectividad comercial** y **contexto territorial**, se integraron tres fuentes abiertas ampliamente utilizadas en SIG:

| Dataset | Archivo local | Fuente y licencia | Función en el proyecto |
| :--- | :--- | :--- | :--- |
| OurAirports — Aeropuertos | `datos/raw/ourairports_airports.csv` | OurAirports (CC0 / Dominio público) | Inventario global actualizado de instalaciones, tipo, elevación y coordenadas. |
| OurAirports — Países | `datos/raw/ourairports_countries.csv` | OurAirports (CC0 / Dominio público) | Catálogo ISO-2 de nombres oficiales de países y continentes. |
| OpenFlights — Rutas | `datos/raw/openflights_routes.dat` | OpenFlights (ODbL v1.0) | Pares origen–destino comerciales, aerolíneas y registros de vuelos. |
| OpenFlights — Aeropuertos | `datos/raw/openflights_airports.dat` | OpenFlights (ODbL v1.0) | Respaldo de coordenadas y metadatos para códigos IATA faltantes. |
| OpenFlights — Aerolíneas | `datos/raw/openflights_airlines.dat` | OpenFlights (ODbL v1.0) | Catálogo de aerolíneas asociadas a las rutas. |
| Natural Earth 1:110m | `datos/raw/ne_110m_admin_0_countries.geojson` | Natural Earth (Dominio público) | Límites nacionales para indicadores de densidad por población y superficie. |

### 2.1 Auditoría de limpieza y control de calidad

El script reproducible `scripts/01_descargar_y_procesar.py` documentó cada paso de depuración:

| Etapa / Indicador | Cantidad |
| :--- | ---: |
| Registros crudos en OurAirports | 86 585 |
| Instalaciones cerradas excluidas (`type = 'closed'`) | 13 789 |
| Registros sin coordenadas o fuera de rango | 0 |
| **Instalaciones activas válidas en `aeropuertos_todos`** | **72 796** |
| Instalaciones con código IATA válido (3 letras) | 9 052 |
| Instalaciones activas sin dato de elevación | 12 092 |
| Registros crudos de rutas en OpenFlights | 67 663 |
| Registros válidos cruzados con coordenadas | 67 629 |
| Aeropuertos de respaldo añadidos desde OpenFlights | 175 |
| **Pares únicos de rutas no dirigidas (arcos geodésicos)** | **19 239** |
| **Aeropuertos comerciales con ≥ 1 ruta (`aeropuertos_comerciales`)** | **3 419** |
| Aeropuertos activos en América Latina y el Caribe | 14 898 |
| **Aeropuertos comerciales con rutas en LATAM (`aeropuertos_latam`)** | **477** |
| **Rutas que conectan América Latina (`rutas_latam`)** | **1 996** |
| Países/territorios en `paises_conectividad` (Natural Earth) | 177 |

> **Nota técnica y temporalidad:** OpenFlights (`routes.dat`) representa un *snapshot* histórico de rutas comerciales (corte principal hacia 2014), estándar abierto de referencia para estudiar la topología estructural de la red aérea mundial. Al cruzar los códigos IATA con OurAirports (continuamente actualizado), un caso notable es el código `IST`: OurAirports lo asigna al actual Aeropuerto de Estambul, por lo que en este análisis las 236 conexiones históricas de Estambul Atatürk quedan vinculadas al nodo `IST`. Asimismo, en Natural Earth se corrigió el código `ISO_A2 = '-99'` (por ejemplo, Francia y Noruega) utilizando `ISO_A2_EH` para evitar pérdidas en el cruce espacial por país.

### 2.2 Estructura de capas del GeoPackage (`aeropuertos_vuelos.gpkg`)

Todas las capas vectoriales se almacenaron en un único archivo **OGC GeoPackage** en sistema de referencia geográfico **WGS84 (`EPSG:4326`)**:

1. `aeropuertos_todos` (puntos, 72 796): inventario completo de aeropuertos, helipuertos, bases de hidroaviones y puertos de globos activos.
2. `aeropuertos_comerciales` (puntos, 3 419): nodos comerciales enriquecidos con `unique_destinations`, `intl_destinations`, `num_airlines`, `avg_route_km`, `max_route_km` y `hub_tier`.
3. `rutas_aereas_globales` (líneas/multilíneas, 19 239): arcos geodésicos reales entre pares únicos de aeropuertos con `distance_km`, `distance_class`, `num_airlines` y `is_international`.
4. `aeropuertos_latam` (puntos, 477): subconjunto comercial de América Latina y el Caribe clasificado además por banda de altitud (`altitud_cat`).
5. `rutas_latam` (líneas/multilíneas, 1 996): rutas diferenciadas entre `Intra-LATAM` y `Intercontinental (conecta LATAM)`.
6. `paises_conectividad` (polígonos, 177): métricas agregadas de aeropuertos, rutas, superficie geodésica (`area_km2`), aeropuertos por millón de habitantes y densidad por 10 000 km².

---

## 3. Metodología SIG en QGIS

El proyecto `qgis/aeropuertos_y_vuelos_global.qgz` se construyó íntegramente mediante **PyQGIS en QGIS 4.4.0** (`scripts/03_construir_proyecto_qgis.py`) con rutas relativas, de modo que toda la carpeta puede moverse o compartirse sin perder enlaces.

### 3.1 Decisiones cartográficas clave

- **Sistema de coordenadas del proyecto (`EPSG:3857`):** Aunque los datos se almacenan en `EPSG:4326`, el proyecto y los diseños de mapa usan Web Mercator (`EPSG:3857`) para alinear con exactitud los mapas base teselados (XYZ Tiles) de ESRI World Dark Gray Canvas, OpenStreetMap y ESRI World Imagery, evitando deformaciones de imagen. Las cuadrículas de coordenadas de los mapas se proyectan de vuelta a latitud/longitud (`EPSG:4326`) para una lectura geográfica directa.
- **Arcos geodésicos (*Great Circle*) y manejo del antimeridiano:** Las rutas aéreas se trazaron con 24 vértices intermedios a lo largo de la distancia más corta sobre el elipsoide WGS84 (`pyproj.Geod`). Cuando una ruta cruza el meridiano ±180° (vuelos transpacíficos), el algoritmo interpola la latitud exacta del cruce y divide la geometría en un `MultiLineString`, eliminando por completo las falsas líneas horizontales que atraviesan el mapamundi.
- **Agregación de pares no dirigidos:** Para evitar la doble superposición de arcos idénticos (`A→B` y `B→A`), las rutas se consolidaron por par único preservando el número de registros originales, la bidireccionalidad y el conteo de aerolíneas.
- **Capas base y satelitales:** Se integraron tres mapas base XYZ dentro del grupo `Mapas Base y Satélite`: *ESRI World Dark Gray Canvas* (fondo oscuro de alto contraste para redes de rutas), *OpenStreetMap* (contexto urbano y vial) y *ESRI World Imagery* (imágenes satelitales reales de alta resolución para el análisis físico del relieve andino).
- **Simbología reutilizable (`.qml`):** Se exportaron cuatro estilos QML en `qgis/estilos/` (`aeropuertos_comerciales.qml`, `rutas_aereas_globales.qml`, `aeropuertos_latam_altitud.qml` y `paises_conectividad.qml`), combinando simbología graduada (tamaño proporcional a destinos), categorizada (bandas de altitud y tipo de ruta) y etiquetado con halo (*buffer*) para evitar pérdida de legibilidad sobre fondos oscuros o satelitales.

### 3.2 Composiciones cartográficas generadas (300 DPI)

1. **Mapa 1 (`01_mapa_mundial_aeropuertos_rutas`):** Panorama global sobre ESRI World Dark Gray Canvas mostrando la densidad de aerolíneas en las rutas, jerarquía de *hubs* comerciales y etiquetado de los principales mega-hubs.
2. **Mapa 2 (`02_mapa_latam_hubs_altitud`):** Zoom regional a América Latina y el Caribe diferenciando rutas intra-LATAM vs intercontinentales y coloreando los aeropuertos por banda de altitud para hacer visible el corredor andino.
3. **Mapa 3 (`03_mapa_satelital_andes_latam`):** Composición sobre **imagen satelital real (`ESRI World Imagery`)** del Corredor Andino Central (Colombia, Ecuador, Perú y Bolivia), acompañada de un **mapa de acercamiento (*inset*)** de alta resolución sobre el **Aeropuerto Internacional El Alto (La Paz, Bolivia — 4 070.6 m s.n.m.)**, evidenciando el contraste directo entre la meseta altiplánica, los valles andinos, las pistas de aterrizaje y el tejido urbano.

---

## 4. Resultados y Análisis de Patrones Geográficos

### 4.1 Panorama mundial: dónde se concentra la red aérea

![Mapa mundial de aeropuertos y rutas aéreas](../mapas/01_mapa_mundial_aeropuertos_rutas.png)
*Figura 1. Distribución global de 3 419 aeropuertos comerciales y 19 239 arcos geodésicos únicos sobre ESRI World Dark Gray Canvas (exportado desde QGIS a 300 DPI).*

La lectura espacial del mapa mundial muestra tres grandes corredores de máxima densidad interconectados entre sí: **América del Norte** (especialmente el este y medio oeste de Estados Unidos), **Europa Occidental** y **Asia Oriental** (China, Japón y Corea del Sur), unidos por intensos haces transatlánticos y euroasiáticos. En contraste, el hemisferio sur presenta una red más fragmentada, articulada en torno a unos pocos nodos costeros o capitales nacionales.

![Distribución de aeropuertos por tipo y continente](../mapas/graficos/01_distribucion_tipos_y_continentes.png)
*Figura 2. Composición por tipo de instalación (A) y distribución por continente (B) de las 72 796 instalaciones activas de OurAirports.*

El gráfico anterior cuantifica dos hechos clave:

- **La inmensa mayoría de la infraestructura no es de grandes terminales:** Los aeropuertos pequeños (**42 778; 58.76 %**) y los helipuertos (**23 390; 32.13 %**) suman **90.89 %** del total mundial. Los aeropuertos grandes (`large_airport`) representan apenas el **1.61 %** (**1 169 instalaciones**), y los medianos el **5.65 %** (**4 116**).
- **Fuerte asimetría continental:** América del Norte (incluyendo Centroamérica y el Caribe) reúne **30 669 instalaciones (42.13 %)**, impulsada principalmente por Estados Unidos (**25 077**). América del Sur ocupa el segundo lugar en conteo total (**11 981; 16.46 %**), pero posee solo **85 aeropuertos grandes** y **310 comerciales con rutas**, frente a **421 grandes / 899 comerciales** en Asia y **259 grandes / 522 comerciales** en Europa.

| País | Aeropuertos activos | Grandes | Comerciales con rutas | Rutas únicas | Aeropuertos / 1M hab. |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Estados Unidos | 25 077 | 95 | 614 | 3 978 | 76.40 |
| Brasil | 7 823 | 27 | 127 | 495 | 37.07 |
| Japón | 3 329 | 29 | 63 | 453 | 26.37 |
| Australia | 2 684 | 16 | 114 | 360 | 105.82 |
| Canadá | 2 558 | 17 | 208 | 779 | 68.05 |
| México | 2 087 | 29 | 57 | 389 | 16.36 |
| Francia | 1 675 | 18 | 54 | 1 047 | 24.98 |
| Rusia | 1 519 | 44 | 115 | 951 | 10.52 |
| Corea del Sur | 1 384 | 8 | 15 | 221 | 26.77 |
| Alemania | 1 317 | 22 | 32 | 1 350 | 15.84 |
| Reino Unido | 1 227 | 17 | 52 | 1 439 | 18.36 |
| Italia | 1 028 | 25 | 36 | 1 043 | 17.05 |

La tabla revela además una distinción crucial entre **cantidad de pistas** y **conectividad comercial**: Brasil es el segundo país del mundo en instalaciones totales (**7 823**, reflejo de miles de pistas rurales, agrícolas y amazónicas), pero ocupa el puesto 11 en rutas únicas (**495**). Por el contrario, **China** (solo 720 instalaciones activas en OurAirports), **Reino Unido** (1 227), **Alemania** (1 317) y **España** (553) operan entre **1 241 y 2 008 rutas únicas** cada uno gracias a una red comercial muy densa y altamente concentrada.

---

### 4.2 Arquitectura *hub-and-spoke* y concentración extrema

La red aérea comercial mundial no funciona como una malla uniforme donde cada ciudad se conecta con todas las demás, sino como una red jerárquica (*scale-free / hub-and-spoke*) dominada por pocos supernodos:

| Nivel de aeropuerto | Aeropuertos | % del total | Conexiones (suma) | % de conexiones |
| :--- | ---: | ---: | ---: | ---: |
| Mega-Hub (≥ 100 destinos) | 64 | 1.87 % | 9 365 | 24.34 % |
| Hub Principal (50–99 destinos) | 126 | 3.69 % | 8 800 | 22.87 % |
| Hub Regional (15–49 destinos) | 382 | 11.17 % | 10 410 | 27.05 % |
| Aeropuerto Comercial (1–14 destinos) | 2 847 | 83.27 % | 9 903 | 25.74 % |

En conjunto:
- Los **64 mega-hubs** (**1.87 %** de los aeropuertos) gestionan casi una cuarta parte (**24.34 %**) de todas las conexiones.
- El **10 % superior** (**342 aeropuertos**) concentra el **62.07 %** de las conexiones globales.
- Mientras la media global es **11.25 destinos**, la **mediana es apenas 3.0**, lo que confirma una distribución fuertemente sesgada hacia la cola derecha.

![Comparación de Top 12 hubs mundiales vs América Latina](../mapas/graficos/02_top_hubs_mundiales_y_latam.png)
*Figura 3. Comparación entre los 12 principales mega-hubs mundiales (A) y los 12 mayores hubs de América Latina y el Caribe (B), distinguiendo destinos totales e internacionales.*

El contraste entre los modelos de operación regional también es evidente:
- En **Europa**, los mega-hubs son mayoritariamente internacionales: `AMS` (**248** destinos, **248** internacionales), `FRA` (**244**, **230** intl.), `CDG` (**240**, **224** intl.) y `LHR` (**172**, **165** intl.).
- En **Estados Unidos**, debido al tamaño continental del país, los mega-hubs combinan una enorme red doméstica con un subconjunto internacional: `ATL` (**217**, **64** intl.), `ORD` (**206**, **57** intl.), `DFW` (**188**, **50** intl.) y `DEN` (**170**, **20** intl.).
- En **Oriente Medio**, `DXB` destaca como puente intercontinental puro (**188** destinos, **186** internacionales, distancia media de ruta **4 096.1 km**).
- En **América Latina**, ningún aeropuerto alcanza el umbral de 100 destinos en este corte de datos: lideran **Ciudad de México (`MEX`, 95)**, **São Paulo Guarulhos (`GRU`, 92)**, **Cancún (`CUN`, 81)**, **Bogotá (`BOG`, 74)**, **Ciudad de Panamá (`PTY`, 72 — 100 % internacionales)** y **Lima (`LIM`, 57)**.

---

### 4.3 Distancias geodésicas y estructura de corredores

![Distribución de distancias geodésicas de rutas](../mapas/graficos/04_distancias_rutas_distribucion.png)
*Figura 4. Distribución de densidad de distancias geodésicas (A) y proporción por rango de distancia (B) comparando la red global con rutas intra-LATAM e intercontinentales.*

A escala mundial:
- **Rutas cortas (< 1 500 km):** **11 880** (**61.75 %**).
- **Rutas medias (1 500–4 000 km):** **5 639** (**29.31 %**).
- **Rutas largas (> 4 000 km):** **1 720** (**8.94 %**).
- Distancia mediana global: **1 134.2 km** (media: **1 738.2 km**; percentil 90: **3 718.6 km**).
- El **51.84 %** de las rutas únicas globales (**9 974**) son internacionales.

En el extremo superior del espectro aparecen los vuelos transoceánicos y ultralong-haul, encabezados por **Dallas–Fort Worth (`DFW`) ↔ Sídney (`SYD`)** con **13 804.4 km**, **Atlanta (`ATL`) ↔ Johannesburgo (`JNB`)** (**13 581.9 km**) y **Dubái (`DXB`) ↔ Los Ángeles (`LAX`)** (**13 420.3 km**). En el otro extremo, los corredores con mayor competencia (más aerolíneas distintas registradas en el mismo par de ciudades) son casi todos enlaces regionales cortos de altísima demanda, como **Atlanta ↔ Chicago (`ATL–ORD`, 20 aerolíneas, 975 km)** y **Bangkok ↔ Phuket (`BKK–HKT`, 14 aerolíneas, 671 km)**, junto al corredor transatlántico emblemático **Nueva York ↔ Londres (`JFK–LHR`, 12 aerolíneas, 5 555 km)**.

En **América Latina**, la distribución de distancias muestra una clara **bifurcación funcional**: las **1 206 rutas intra-LATAM (60.42 %)** tienen una mediana de solo **562.9 km** (media **916.7 km**), cumpliendo el papel de enlazar regiones aisladas dentro de cada país y países vecinos; mientras que las **790 rutas intercontinentales (39.58 %)** alcanzan una mediana de **2 641.8 km** (media **3 759.5 km**), conectando la región principalmente con Norteamérica y Europa.

---

### 4.4 Zoom regional: América Latina, corredores estratégicos y relieve andino

![Mapa de América Latina: hubs y altitud](../mapas/02_mapa_latam_hubs_altitud.png)
*Figura 5. Red aérea comercial de América Latina y el Caribe (477 aeropuertos y 1 996 rutas) simbolizada por banda de altitud y ámbito de ruta (QGIS, 300 DPI).*

El acercamiento regional revela cuatro rasgos geográficos sobresalientes:

1. **Corredor de conexión interamericana (`CUN`, `MEX`, `PTY`, `BOG`, `LIM`):** Ciudad de Panamá (`PTY`) actúa como un auténtico «canal aéreo», con el **100 % de sus 72 destinos internacionales**, articulando América del Norte, el Caribe y Sudamérica. Bogotá (`BOG`, 74) y Lima (`LIM`, 57) destacan como nodos redistribuidores estratégicos del eje andino-pacífico.
2. **Eje atlántico y vacío amazónico:** En Sudamérica, las rutas se concentran intensamente a lo largo de la franja costera atlántica y el Cono Sur (`GRU`, `VCP`, `GIG`, `BSB`, `AEP`, `EZE`, `SCL`), contrastando con la baja densidad relativa sobre la cuenca amazónica y la Patagonia.
3. **Topografía de extremos en la Cordillera de los Andes:** El mapa colorea en rojo los aeropuertos ubicados por encima de **2 500 m s.n.m.**, trazando visualmente la columna vertebral de los Andes desde Colombia hasta el Altiplano boliviano y peruano.
4. **Vocación turística del Caribe:** Destinos como Cancún (`CUN`, 81 destinos, 60 intl.), San Juan (`SJU`, 49 destinos, 46 intl.) y Punta Cana (`PUJ`, 48 destinos, 46 intl., distancia media de **4 039.1 km**) registran niveles de conectividad internacional desproporcionadamente altos respecto al tamaño de sus poblaciones locales.

| País (LATAM y Caribe) | Aeropuertos activos | Grandes | Comerciales | Rutas únicas | Aeropuertos / 1M hab. |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Brasil | 7 823 | 27 | 127 | 495 | 37.07 |
| México | 2 087 | 29 | 57 | 389 | 16.36 |
| Colombia | 722 | 6 | 51 | 140 | 14.34 |
| Argentina | 968 | 13 | 36 | 120 | 21.54 |
| República Dominicana | 41 | 4 | 7 | 114 | 3.82 |
| Panamá | 76 | 1 | 16 | 94 | 17.90 |
| Venezuela | 840 | 7 | 24 | 79 | 29.46 |
| Bahamas | 65 | 3 | 19 | 71 | 166.89 |
| Cuba | 124 | 6 | 9 | 71 | 10.94 |
| Perú | 183 | 9 | 20 | 68 | 5.63 |
| Chile | 523 | 8 | 16 | 64 | 27.60 |
| Costa Rica | 140 | 2 | 13 | 56 | 27.74 |

![Altitud vs conectividad en América Latina](../mapas/graficos/03_altitud_vs_conectividad_latam.png)
*Figura 6. Relación entre altitud (m s.n.m.) y número de destinos únicos para los 477 aeropuertos comerciales de América Latina y el Caribe.*

El análisis cuantitativo por bandas de altitud en América Latina desmonta una hipótesis intuitiva frecuente:

| Banda de altitud | Aeropuertos comerciales | Destinos acumulados | Promedio de destinos |
| :--- | ---: | ---: | ---: |
| Nivel del mar (< 500 m) | 363 | 2 215 | 6.1 |
| Altitud baja (500–1 500 m) | 71 | 565 | 8.0 |
| Altitud media-alta (1 500–2 500 m) | 23 | 281 | **12.2** |
| Gran altitud andina (> 2 500 m) | 20 | 141 | 7.0 |

Aunque la mayoría de los aeropuertos se sitúan cerca del nivel del mar (**363 de 477**), el promedio de destinos **es más alto en la banda de 1 500–2 500 m (12.2 destinos)** gracias a grandes urbes de meseta y valle interandino (`MEX`, `UIO`, `MDE`, `SJO`), y la correlación lineal global es muy baja (`r = 0.059`). Entre los **20 aeropuertos de gran altitud (> 2 500 m)**, destacan:

| IATA | Aeropuerto | Ciudad (País) | Altitud (m s.n.m.) | Destinos únicos | Aerolíneas |
| :--- | :--- | :--- | ---: | ---: | ---: |
| `LPB` | El Alto International Airport | La Paz / El Alto (Bolivia) | 4 070.6 | 17 | 9 |
| `POI` | Capitán Nicolás Rojas | Potosí (Bolivia) | 3 938.6 | 1 | 2 |
| `JUL` | Inca Manco Cápac | Juliaca (Perú) | 3 825.8 | 3 | 5 |
| `ORU` | Juan Mendoza | Oruro (Bolivia) | 3 703.9 | 2 | 2 |
| `ANS` | Andahuaylas Airport | Andahuaylas (Perú) | 3 444.2 | 1 | 1 |
| `UYU` | Joya Andina | Uyuni / Quijarro (Bolivia) | 3 394.3 | 1 | 1 |
| `JAU` | Francisco Carle | Jauja (Perú) | 3 363.2 | 1 | 1 |
| `CUZ` | Alejandro Velasco Astete | Cusco (Perú) | 3 310.1 | 5 | 7 |
| `SRE` | Alcantarí | Sucre (Bolivia) | 3 104.1 | 4 | 2 |
| `IPI` | San Luis | Ipiales (Colombia) | 2 976.4 | 1 | 1 |

---

### 4.5 Validación sobre imagen satelital: Corredor Andino y El Alto (`LPB`)

![Mapa satelital del Corredor Andino y detalle de El Alto](../mapas/03_mapa_satelital_andes_latam.png)
*Figura 7. Visualización de aeropuertos y rutas del Corredor Andino Central sobre imágenes satelitales reales ESRI World Imagery, con recuadro de acercamiento al Aeropuerto Internacional El Alto (`LPB`, La Paz, Bolivia).*

Superponer los datos vectoriales sobre **imágenes satelitales reales** añade una capa explicativa imposible de percibir en un mapa temático plano:

- En la **vista regional andina**, se aprecia con nitidez la triple franja física de Sudamérica occidental: el desierto costero del Pacífico (donde se ubica **Lima `LIM`**, a solo **34.4 m**), la barrera escarpada y nevada de la Cordillera de los Andes (donde operan **Bogotá `BOG`**, **Quito `UIO`**, **Cusco `CUZ`**, **Arequipa `AQP`** y **La Paz `LPB`**) y la extensa cobertura verde de la cuenca amazónica, donde el avión suple la ausencia de carreteras continuas.
- En el **acercamiento satelital (*inset*) al Aeropuerto Internacional El Alto (`LPB`)**, a **4 070.6 m s.n.m.**, se distingue la pista pavimentada de gran longitud (necesaria en operaciones de gran altitud debido a la menor densidad del aire) rodeada por la trama urbana densa de El Alto y justo al borde del cañón topográfico donde desciende la ciudad de La Paz.

---

## 5. Conclusiones y Valor del Análisis Geoespacial

El desarrollo de este proyecto en QGIS demuestra que los datos geográficos permiten pasar de simples listados numéricos a una **comprensión espacial profunda** de cómo funciona el planeta:

1. **Los datos revelan estructura oculta:** Al cruzar aeropuertos (OurAirports) y rutas (OpenFlights) con arcos geodésicos reales, emerge con claridad la estructura *hub-and-spoke* altamente concentrada (10 % de los aeropuertos absorben el 62.07 % de las conexiones) y las asimetrías entre regiones.
2. **El contexto geográfico explica los números:** Comparar cantidades crudas lleva a conclusiones erróneas (como creer que Brasil supera en conectividad comercial a Reino Unido o Alemania por tener más pistas). Integrar polígonos de países, población, superficie y conectividad comercial permite distinguir infraestructura rural dispersa de verdaderos centros globales.
3. **Las imágenes satelitales son herramientas analíticas, no decorativas:** Observar los aeropuertos andinos y el entorno urbano de El Alto (`LPB`) sobre ESRI World Imagery explica visualmente por qué la aviación es esencial en zonas montañosas y amazónicas, y qué desafíos físicos condiciona cada ubicación.
4. **Reproducibilidad y buenas prácticas SIG:** Todo el flujo de trabajo —descarga, limpieza, cálculo geodésico sin errores en el antimeridiano, empaquetado en GeoPackage, estilos QML, composiciones QGIS a 300 DPI y generación del informe— quedó automatizado y documentado para ser abierto, inspeccionado o ampliado con nuevos datasets (por ejemplo, tráfico de pasajeros, emisiones de CO₂ o series temporales recientes).

---

## 6. Referencias y Fuentes de Datos

- **OurAirports** — David Megginson. *Open airport data (`airports.csv`, `countries.csv`)*. Dominio público / CC0. https://davidmegginson.github.io/ourairports-data/
- **OpenFlights** — Jani Patokallio et al. *Airport, airline and route data (`routes.dat`, `airports.dat`, `airlines.dat`)*. Licencia ODbL v1.0. https://github.com/jpatokal/openflights
- **Natural Earth** — *Admin 0 Countries 1:110m (`ne_110m_admin_0_countries.geojson`)*. Dominio público. https://www.naturalearthdata.com/
- **Mapas base y satelitales:** © OpenStreetMap contributors; © Esri World Dark Gray Canvas; Esri World Imagery (Esri, Maxar, Earthstar Geographics y comunidad GIS).
- **Software:** QGIS 4.4.0, PyQGIS, Python (`geopandas`, `shapely`, `pyproj`, `pandas`, `matplotlib`).

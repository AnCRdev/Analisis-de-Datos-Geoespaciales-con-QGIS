# Proyecto Final GIS (QGIS): Distribución Mundial de Aeropuertos y Rutas Aéreas

Análisis geoespacial reproducible de la red aérea mundial —con acercamiento regional a **América Latina y el Caribe** y detalle satelital del **Corredor Andino**— construido con **QGIS 4.4.0**, **GeoPackage**, **PyQGIS** y datasets abiertos reales.

## Entregables principales

- **Dashboard web interactivo (autocontenido):** [`dashboard/index.html`](dashboard/index.html)
- **Proyecto QGIS listo para abrir:** [`qgis/aeropuertos_y_vuelos_global.qgz`](qgis/aeropuertos_y_vuelos_global.qgz)
- **Base de datos espacial (6 capas, EPSG:4326):** [`datos/procesados/aeropuertos_vuelos.gpkg`](datos/procesados/aeropuertos_vuelos.gpkg)
- **Estilos reutilizables (`.qml`):** [`qgis/estilos/`](qgis/estilos/)
- **Mapas finales exportados desde QGIS (300 DPI, PNG y PDF):**
  - [`mapas/01_mapa_mundial_aeropuertos_rutas.png`](mapas/01_mapa_mundial_aeropuertos_rutas.png) | [`.pdf`](mapas/01_mapa_mundial_aeropuertos_rutas.pdf)
  - [`mapas/02_mapa_latam_hubs_altitud.png`](mapas/02_mapa_latam_hubs_altitud.png) | [`.pdf`](mapas/02_mapa_latam_hubs_altitud.pdf)
  - [`mapas/03_mapa_satelital_andes_latam.png`](mapas/03_mapa_satelital_andes_latam.png) | [`.pdf`](mapas/03_mapa_satelital_andes_latam.pdf)
- **Gráficos analíticos:** [`mapas/graficos/`](mapas/graficos/)
- **Informe completo:** [`docs/informe_analisis_geografico.md`](docs/informe_analisis_geografico.md) | [`docs/informe_analisis_geografico.pdf`](docs/informe_analisis_geografico.pdf)
- **Guía paso a paso para QGIS:** [`docs/guia_qgis_paso_a_paso.md`](docs/guia_qgis_paso_a_paso.md)

## Estructura del repositorio

```text
ProyectoFinal/
├── dashboard/                # Dashboard interactivo (Leaflet + Chart.js + datos locales)
│   ├── index.html            # Abrir con doble clic o servidor HTTP local
│   ├── styles.css
│   ├── app.js
│   ├── data/dashboard_data.js
│   └── vendor/               # leaflet.js/css y chart.umd.min.js locales
├── datos/
│   ├── raw/                  # CSV/DAT/GeoJSON originales + FUENTES.md
│   └── procesados/           # aeropuertos_vuelos.gpkg + resumen_estadistico.json
├── qgis/
│   ├── aeropuertos_y_vuelos_global.qgz
│   └── estilos/              # Archivos .qml exportados
├── mapas/
│   ├── 01_*.png / .pdf       # 3 composiciones cartográficas desde QGIS
│   └── graficos/             # 4 visualizaciones estadísticas
├── scripts/
│   ├── 01_descargar_y_procesar.py
│   ├── 02_generar_graficos.py
│   ├── 03_construir_proyecto_qgis.py
│   ├── 04_generar_informe_pdf.py
│   └── 05_preparar_dashboard.py
└── docs/
    ├── informe_analisis_geografico.md
    ├── informe_analisis_geografico.pdf
    └── guia_qgis_paso_a_paso.md
```

## Cómo abrir el dashboard interactivo

El dashboard funciona **sin instalar nada adicional**:
- **Opción 1 (doble clic):** abre directamente [`dashboard/index.html`](dashboard/index.html) en tu navegador (los datos y librerías son locales).
- **Opción 2 (servidor local recomendado):**
  ```bash
  python3 -m http.server 8765 --directory dashboard
  ```
  Luego visita `http://localhost:8765`.

Incluye filtros por región/continente, nivel de hub, banda de altitud y destinos mínimos; buscador instantáneo; selector de mapa base (**ESRI Dark Gray Canvas**, **ESRI World Imagery satelital** y **OpenStreetMap**); toggle de coropleta de países; inspector lateral con trazado de arcos geodésicos y botón **«Zoom satelital a pista»**; 4 gráficos Chart.js enlazados al mapa; y tabla ordenable/paginada exportable a CSV.

## Cómo reproducir todo el pipeline

```bash
# 1. Descargar datasets, limpiar y crear GeoPackage + estadísticas
uv run --with pandas --with geopandas --with shapely --with pyproj --with requests \
  python3 scripts/01_descargar_y_procesar.py

# 2. Generar los 4 gráficos analíticos
uv run --with matplotlib --with geopandas --with pandas --with numpy \
  python3 scripts/02_generar_graficos.py

# 3. Construir el proyecto QGIS (.qgz), estilos (.qml) y exportar 3 mapas 300 DPI
PROJ_DATA=/Applications/QGIS-final-4_4_0.app/Contents/Resources/qgis/proj \
GDAL_DATA=/Applications/QGIS-final-4_4_0.app/Contents/Resources/qgis/gdal \
QT_QPA_PLATFORM=offscreen \
  /Applications/QGIS-final-4_4_0.app/Contents/MacOS/python scripts/03_construir_proyecto_qgis.py

# 4. Compilar el informe Markdown a PDF
uv run --with markdown python3 scripts/04_generar_informe_pdf.py

# 5. Regenerar los datos y librerías locales del dashboard interactivo
uv run --with geopandas --with pandas --with shapely --with requests \
  python3 scripts/05_preparar_dashboard.py
```

## Fuentes
- **OurAirports** (`airports.csv`, `countries.csv`) — Dominio público / CC0.
- **OpenFlights** (`routes.dat`, `airports.dat`, `airlines.dat`) — ODbL v1.0.
- **Natural Earth 1:110m** (`ne_110m_admin_0_countries.geojson`) — Dominio público.
- **Mapas base XYZ:** Esri World Dark Gray Canvas, OpenStreetMap y Esri World Imagery.

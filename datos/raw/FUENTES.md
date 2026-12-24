# Fuentes de Datos Originales (`datos/raw/`)

Fecha de descarga y procesamiento: `2026-12-21 17:43 UTC`

| Archivo | Fuente y licencia | Tamaño | URL oficial | Descripción |
| :--- | :--- | ---: | :--- | :--- |
| `ourairports_airports.csv` | OurAirports (Dominio público / CC0) | 12,791,109 bytes | https://davidmegginson.github.io/ourairports-data/airports.csv | Base global de aeropuertos, aeródromos, helipuertos y bases de hidroaviones con coordenadas, elevación, país y códigos ICAO/IATA. |
| `ourairports_countries.csv` | OurAirports (Dominio público / CC0) | 24,583 bytes | https://davidmegginson.github.io/ourairports-data/countries.csv | Catálogo de países y territorios con códigos ISO-2, continente y nombre oficial. |
| `openflights_routes.dat` | OpenFlights (ODbL v1.0) | 2,377,148 bytes | https://raw.githubusercontent.com/jpatokal/openflights/master/data/routes.dat | Rutas aéreas comerciales globales (origen, destino, aerolínea, escalas, equipos). Nota: snapshot histórico ampliamente usado para análisis estructural de red (actualizado hasta 2014). |
| `openflights_airports.dat` | OpenFlights (ODbL v1.0) | 1,127,225 bytes | https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat | Catálogo de aeropuertos de OpenFlights con Airport ID, código IATA/ICAO, coordenadas y huso horario. |
| `openflights_airlines.dat` | OpenFlights (ODbL v1.0) | 396,896 bytes | https://raw.githubusercontent.com/jpatokal/openflights/master/data/airlines.dat | Catálogo de aerolíneas con Airline ID, nombre, alias, códigos IATA/ICAO y país. |
| `ne_110m_admin_0_countries.geojson` | Natural Earth 1:110m (Dominio público) | 838,726 bytes | https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson | Polígonos de límites nacionales mundiales con población estimada, continente y subregión. |

## Nota metodológica sobre la temporalidad
- **OurAirports** se mantiene continuamente por la comunidad y refleja infraestructura aeroportuaria actualizada (activos vs cerrados).
- **OpenFlights** (`routes.dat`) corresponde a un snapshot histórico global de rutas comerciales (corte principal ~2014). Es el estándar abierto de referencia para estudiar la topología estructural de la red aérea mundial (concentración *hub-and-spoke*, distancias geodésicas y brechas regionales), y sus limitaciones temporales se documentan explícitamente en el informe final.
- **Natural Earth 1:110m** provee polígonos de países simplificados para análisis contextual y cálculo de densidad por población y área.
